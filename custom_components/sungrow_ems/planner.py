"""Optional battery & overnight load planner (purely local, read-only).

Enabled via the options flow (off by default). Learns an hourly household load
profile (00-23, optionally split into weekdays vs weekends) while excluding EV
charger power, optionally reads external Home Assistant solar forecast entities
(e.g. Solcast PV Forecast) with optional local self-calibration, and exposes
five read-only planning sensors:

  * Predicted overnight load    (kWh, expected house load until next refill)
  * Required overnight SoC      (%, backup reserve + safety buffer + load SoC)
  * Exportable battery surplus  (kWh, usable energy above Required overnight SoC)
  * Exportable surplus SoC      (%, SoC above Required overnight SoC)
  * Estimated sunrise SoC       (%, projected SoC at the next refill time)

Learned hourly load buckets and forecast calibration state are persisted in
Home Assistant's ``Store`` (``.storage/sungrow_ems.planner.<entry_id>``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time as dt_time, timedelta
import logging
import math
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_FREE_ENERGY_ENABLED,
    CONF_FREE_ENERGY_START,
    CONF_PLANNER_CALIBRATION_ENABLED,
    CONF_PLANNER_FALLBACK_LOAD_KW,
    CONF_PLANNER_FORECAST_REMAINING_TODAY,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PLANNER_LEARNING_DAYS,
    CONF_PLANNER_LOW_SOLAR_KWH,
    CONF_PLANNER_SAFETY_BUFFER_SOC,
    CONF_PLANNER_SOLAR_START,
    CONF_PLANNER_WEEKEND_SPLIT,
    CONF_PRICING_ENABLED,
    CONF_PRICING_SPECIAL_END,
    CONF_PRICING_SPECIAL_START,
    DEFAULT_FREE_ENERGY_START,
    DEFAULT_PLANNER_CALIBRATION_ENABLED,
    DEFAULT_PLANNER_FALLBACK_LOAD_KW,
    DEFAULT_PLANNER_LEARNING_DAYS,
    DEFAULT_PLANNER_LOW_SOLAR_KWH,
    DEFAULT_PLANNER_SAFETY_BUFFER_SOC,
    DEFAULT_PLANNER_SOLAR_START,
    DEFAULT_PLANNER_WEEKEND_SPLIT,
    DEFAULT_PRICING_SPECIAL_END,
    DEFAULT_PRICING_SPECIAL_START,
    DOMAIN,
    INTEGRATION_MAX_GAP_SECONDS,
    MAX_PLANNER_FALLBACK_LOAD_KW,
    MAX_PLANNER_LEARNING_DAYS,
    MAX_PLANNER_LOW_SOLAR_KWH,
    MAX_PLANNER_SAFETY_BUFFER_SOC,
    MIDNIGHT_CLOCK_SKEW_MINUTES,
    MIN_PLANNER_FALLBACK_LOAD_KW,
    MIN_PLANNER_LEARNING_DAYS,
    MIN_PLANNER_SAFETY_BUFFER_SOC,
)
from .coordinator import SungrowEmsConfigEntry, SungrowEmsRuntimeData
from .derived import battery_energy
from .free_energy import parse_local_time

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1

PLANNER_PREDICTED_OVERNIGHT_LOAD_KEY = "predicted_overnight_load"
PLANNER_REQUIRED_OVERNIGHT_SOC_KEY = "required_overnight_soc"
PLANNER_EXPORTABLE_SURPLUS_KWH_KEY = "exportable_battery_surplus"
PLANNER_EXPORTABLE_SURPLUS_SOC_KEY = "exportable_surplus_soc"
PLANNER_ESTIMATED_SUNRISE_SOC_KEY = "estimated_sunrise_soc"

PLANNER_SENSOR_KEYS: tuple[str, ...] = (
    PLANNER_PREDICTED_OVERNIGHT_LOAD_KEY,
    PLANNER_REQUIRED_OVERNIGHT_SOC_KEY,
    PLANNER_EXPORTABLE_SURPLUS_KWH_KEY,
    PLANNER_EXPORTABLE_SURPLUS_SOC_KEY,
    PLANNER_ESTIMATED_SUNRISE_SOC_KEY,
)

REFILL_SOURCE_SOLAR = "solar_start"
REFILL_SOURCE_FREE_ENERGY = "free_energy_window"
REFILL_SOURCE_PRICING_SPECIAL = "pricing_special_window"

#: Minimum completed samples in an hourly bucket before replacing the fallback.
MIN_BUCKET_SAMPLES = 2
#: Minimum observed seconds in a clock hour before recording it into the EMA.
MIN_OBSERVED_SECONDS_PER_HOUR = 1800.0
#: Bounds on the local PV forecast self-calibration ratio.
MIN_CALIBRATION_RATIO = 0.5
MAX_CALIBRATION_RATIO = 1.5
#: Ignore near-zero forecast days when updating the calibration ratio.
MIN_CALIBRATION_FORECAST_KWH = 1.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _clean_entity_id(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


@dataclass(frozen=True, slots=True)
class PlannerSettings:
    """Configured options for the battery & overnight load planner."""

    solar_start: dt_time
    safety_buffer_soc: float
    fallback_load_kw: float
    learning_days: int
    weekend_split: bool
    forecast_today_entity: str | None
    forecast_tomorrow_entity: str | None
    low_solar_kwh: float
    calibration_enabled: bool
    forecast_remaining_today_entity: str | None = None

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> PlannerSettings:
        return cls(
            solar_start=parse_local_time(
                options.get(CONF_PLANNER_SOLAR_START), DEFAULT_PLANNER_SOLAR_START
            ),
            safety_buffer_soc=_clamp(
                float(
                    options.get(
                        CONF_PLANNER_SAFETY_BUFFER_SOC,
                        DEFAULT_PLANNER_SAFETY_BUFFER_SOC,
                    )
                ),
                MIN_PLANNER_SAFETY_BUFFER_SOC,
                MAX_PLANNER_SAFETY_BUFFER_SOC,
            ),
            fallback_load_kw=_clamp(
                float(
                    options.get(
                        CONF_PLANNER_FALLBACK_LOAD_KW,
                        DEFAULT_PLANNER_FALLBACK_LOAD_KW,
                    )
                ),
                MIN_PLANNER_FALLBACK_LOAD_KW,
                MAX_PLANNER_FALLBACK_LOAD_KW,
            ),
            learning_days=int(
                _clamp(
                    float(
                        options.get(
                            CONF_PLANNER_LEARNING_DAYS,
                            DEFAULT_PLANNER_LEARNING_DAYS,
                        )
                    ),
                    MIN_PLANNER_LEARNING_DAYS,
                    MAX_PLANNER_LEARNING_DAYS,
                )
            ),
            weekend_split=bool(
                options.get(CONF_PLANNER_WEEKEND_SPLIT, DEFAULT_PLANNER_WEEKEND_SPLIT)
            ),
            forecast_today_entity=_clean_entity_id(
                options.get(CONF_PLANNER_FORECAST_TODAY)
            ),
            forecast_tomorrow_entity=_clean_entity_id(
                options.get(CONF_PLANNER_FORECAST_TOMORROW)
            ),
            forecast_remaining_today_entity=_clean_entity_id(
                options.get(CONF_PLANNER_FORECAST_REMAINING_TODAY)
            ),
            low_solar_kwh=_clamp(
                float(
                    options.get(
                        CONF_PLANNER_LOW_SOLAR_KWH,
                        DEFAULT_PLANNER_LOW_SOLAR_KWH,
                    )
                ),
                0.0,
                MAX_PLANNER_LOW_SOLAR_KWH,
            ),
            calibration_enabled=bool(
                options.get(
                    CONF_PLANNER_CALIBRATION_ENABLED,
                    DEFAULT_PLANNER_CALIBRATION_ENABLED,
                )
            ),
        )


def _blank_hours() -> list[float | None]:
    return [None] * 24


def _blank_counts() -> list[int]:
    return [0] * 24


@dataclass(slots=True)
class HourlyLoadProfile:
    """Rolling EMA hourly house consumption (kWh/h) for hours 00-23.

    Tracks separate weekday (Mon-Fri) and weekend (Sat-Sun) buckets so turning
    ``weekend_split`` on or off never discards previously learned history.
    """

    weekday: list[float | None] = field(default_factory=_blank_hours)
    weekend: list[float | None] = field(default_factory=_blank_hours)
    weekday_counts: list[int] = field(default_factory=_blank_counts)
    weekend_counts: list[int] = field(default_factory=_blank_counts)

    def record(
        self, hour: int, kwh: float, *, is_weekend: bool, learning_days: int
    ) -> None:
        """Update the rolling EMA for ``hour`` (0-23)."""
        if not (0 <= hour <= 23) or kwh < 0:
            return
        values = self.weekend if is_weekend else self.weekday
        counts = self.weekend_counts if is_weekend else self.weekday_counts
        alpha = 2.0 / (max(1, learning_days) + 1.0)
        prev = values[hour]
        if prev is None or counts[hour] == 0:
            values[hour] = round(kwh, 4)
        else:
            values[hour] = round(alpha * kwh + (1.0 - alpha) * prev, 4)
        counts[hour] += 1

    def expected_kwh(
        self,
        hour: int,
        *,
        is_weekend: bool,
        fallback_kw: float,
        weekend_split: bool,
        min_samples: int = MIN_BUCKET_SAMPLES,
    ) -> float:
        """Expected house consumption (kWh) for one clock hour."""
        h = hour % 24
        if weekend_split:
            primary_val = self.weekend[h] if is_weekend else self.weekday[h]
            primary_cnt = (
                self.weekend_counts[h] if is_weekend else self.weekday_counts[h]
            )
            if primary_val is not None and primary_cnt >= min_samples:
                return primary_val
            # Fall back to the other day-type bucket if it has enough samples
            # (useful on the first weekend while weekday buckets are learned).
            other_val = self.weekday[h] if is_weekend else self.weekend[h]
            other_cnt = self.weekday_counts[h] if is_weekend else self.weekend_counts[h]
            if other_val is not None and other_cnt >= min_samples:
                return other_val
            return fallback_kw

        wd_val, wd_cnt = self.weekday[h], self.weekday_counts[h]
        we_val, we_cnt = self.weekend[h], self.weekend_counts[h]
        total_cnt = wd_cnt + we_cnt
        if total_cnt < min_samples:
            return fallback_kw
        weighted = 0.0
        if wd_val is not None and wd_cnt > 0:
            weighted += wd_val * wd_cnt
        if we_val is not None and we_cnt > 0:
            weighted += we_val * we_cnt
        return weighted / total_cnt

    def predict_load_kwh(
        self,
        start: datetime,
        end: datetime,
        *,
        fallback_kw: float,
        weekend_split: bool,
    ) -> float:
        """Integrate expected house load (kWh) from ``start`` to ``end``."""
        if end <= start:
            return 0.0
        total = 0.0
        cursor = start
        # Guard against pathological spans (> 48 h).
        limit = start + timedelta(hours=48)
        target = min(end, limit)
        while cursor < target:
            next_hour = (cursor + timedelta(hours=1)).replace(
                minute=0, second=0, microsecond=0
            )
            if next_hour <= cursor:
                next_hour = cursor + timedelta(hours=1)
            seg_end = min(next_hour, target)
            fraction = (seg_end - cursor).total_seconds() / 3600.0
            if fraction > 0:
                rate = self.expected_kwh(
                    cursor.hour,
                    is_weekend=cursor.weekday() >= 5,
                    fallback_kw=fallback_kw,
                    weekend_split=weekend_split,
                )
                total += rate * fraction
            cursor = seg_end
        return total

    @property
    def total_samples(self) -> int:
        return sum(self.weekday_counts) + sum(self.weekend_counts)

    @property
    def learned_days(self) -> float:
        return round(self.total_samples / 24.0, 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "weekday": list(self.weekday),
            "weekend": list(self.weekend),
            "weekday_counts": list(self.weekday_counts),
            "weekend_counts": list(self.weekend_counts),
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> HourlyLoadProfile:
        if not isinstance(raw, Mapping):
            return cls()

        def _parse_floats(items: Any) -> list[float | None]:
            if not isinstance(items, list) or len(items) != 24:
                return _blank_hours()
            out: list[float | None] = []
            for item in items:
                if item is None or isinstance(item, bool):
                    out.append(None)
                else:
                    try:
                        val = float(item)
                        out.append(val if val >= 0 else None)
                    except (TypeError, ValueError):
                        out.append(None)
            return out

        def _parse_ints(items: Any) -> list[int]:
            if not isinstance(items, list) or len(items) != 24:
                return _blank_counts()
            out: list[int] = []
            for item in items:
                try:
                    out.append(max(0, int(item)))
                except (TypeError, ValueError):
                    out.append(0)
            return out

        return cls(
            weekday=_parse_floats(raw.get("weekday")),
            weekend=_parse_floats(raw.get("weekend")),
            weekday_counts=_parse_ints(raw.get("weekday_counts")),
            weekend_counts=_parse_ints(raw.get("weekend_counts")),
        )


@dataclass(slots=True)
class SolarCalibrator:
    """Rolling EMA ratio of actual daily PV generation vs morning forecast."""

    ratio: float = 1.0
    samples: int = 0
    today_date: str | None = None
    today_forecast_kwh: float | None = None
    today_actual_pv_kwh: float | None = None

    def observe(
        self,
        local_now: datetime,
        *,
        forecast_today_kwh: float | None,
        actual_pv_kwh: float | None,
        learning_days: int,
    ) -> bool:
        """Record today's forecast/PV; finalise calibration on local day roll.

        Returns True when persistent state changed and should be saved.
        """
        today_str = local_now.date().isoformat()
        changed = False

        if self.today_date is not None and self.today_date != today_str:
            # Local day rolled over: score yesterday if we had both readings.
            if (
                self.today_forecast_kwh is not None
                and self.today_forecast_kwh >= MIN_CALIBRATION_FORECAST_KWH
                and self.today_actual_pv_kwh is not None
                and self.today_actual_pv_kwh >= 0.0
            ):
                daily_ratio = _clamp(
                    self.today_actual_pv_kwh / self.today_forecast_kwh,
                    MIN_CALIBRATION_RATIO,
                    MAX_CALIBRATION_RATIO,
                )
                alpha = 2.0 / (max(1, learning_days) + 1.0)
                if self.samples == 0:
                    self.ratio = round(daily_ratio, 4)
                else:
                    self.ratio = round(
                        alpha * daily_ratio + (1.0 - alpha) * self.ratio, 4
                    )
                self.samples += 1
            self.today_date = today_str
            self.today_forecast_kwh = None
            self.today_actual_pv_kwh = None
            changed = True
        elif self.today_date is None:
            self.today_date = today_str
            changed = True

        # Capture the morning forecast (before 09:00 or first valid reading of
        # the day) so midday forecast updates do not skew calibration.
        if (
            forecast_today_kwh is not None
            and forecast_today_kwh >= 0.0
            and (self.today_forecast_kwh is None or local_now.hour < 9)
            and self.today_forecast_kwh != forecast_today_kwh
        ):
            self.today_forecast_kwh = round(forecast_today_kwh, 3)
            changed = True

        # Allow up to ±5 min clock skew between the inverter and HA:
        # skip the first 5 min of a new local day (slow inverter may still
        # report yesterday's daily PV before resetting), keep the daily
        # high-water mark so a fast inverter resetting before 00:00 never
        # overwrites today's PV total with 0.0, and handle a late early-morning
        # reset (e.g. 1 h DST offset where the inverter resets at 01:00 local).
        if (
            actual_pv_kwh is not None
            and actual_pv_kwh >= 0.0
            and not (
                local_now.hour == 0 and local_now.minute < MIDNIGHT_CLOCK_SKEW_MINUTES
            )
        ):
            rounded = round(actual_pv_kwh, 3)
            if (
                self.today_actual_pv_kwh is not None
                and local_now.hour < 4
                and self.today_actual_pv_kwh - rounded > 1.0
            ):
                self.today_actual_pv_kwh = rounded
                changed = True
            elif self.today_actual_pv_kwh is None or rounded > self.today_actual_pv_kwh:
                self.today_actual_pv_kwh = rounded

        return changed

    def apply(self, forecast_kwh: float | None, *, enabled: bool) -> float | None:
        if forecast_kwh is None:
            return None
        if not enabled or self.samples == 0:
            return round(forecast_kwh, 2)
        return round(forecast_kwh * self.ratio, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ratio": self.ratio,
            "samples": self.samples,
            "today_date": self.today_date,
            "today_forecast_kwh": self.today_forecast_kwh,
            "today_actual_pv_kwh": self.today_actual_pv_kwh,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> SolarCalibrator:
        if not isinstance(raw, Mapping):
            return cls()
        try:
            ratio = _clamp(
                float(raw.get("ratio", 1.0)),
                MIN_CALIBRATION_RATIO,
                MAX_CALIBRATION_RATIO,
            )
        except (TypeError, ValueError):
            ratio = 1.0
        try:
            samples = max(0, int(raw.get("samples", 0)))
        except (TypeError, ValueError):
            samples = 0
        today_date = raw.get("today_date")
        if not isinstance(today_date, str):
            today_date = None

        def _opt_float(val: Any) -> float | None:
            if val is None or isinstance(val, bool):
                return None
            try:
                num = float(val)
                return num if num >= 0 else None
            except (TypeError, ValueError):
                return None

        return cls(
            ratio=ratio,
            samples=samples,
            today_date=today_date,
            today_forecast_kwh=_opt_float(raw.get("today_forecast_kwh")),
            today_actual_pv_kwh=_opt_float(raw.get("today_actual_pv_kwh")),
        )


def resolve_free_window_start(
    options: Mapping[str, Any],
) -> tuple[dt_time | None, str | None]:
    """Return ``(start_time, source)`` for an enabled free/special window."""
    if options.get(CONF_FREE_ENERGY_ENABLED):
        return (
            parse_local_time(
                options.get(CONF_FREE_ENERGY_START), DEFAULT_FREE_ENERGY_START
            ),
            REFILL_SOURCE_FREE_ENERGY,
        )
    if options.get(CONF_PRICING_ENABLED):
        start = parse_local_time(
            options.get(CONF_PRICING_SPECIAL_START), DEFAULT_PRICING_SPECIAL_START
        )
        end = parse_local_time(
            options.get(CONF_PRICING_SPECIAL_END), DEFAULT_PRICING_SPECIAL_END
        )
        if start != end:
            return start, REFILL_SOURCE_PRICING_SPECIAL
    return None, None


@dataclass(frozen=True, slots=True)
class RefillTarget:
    """Resolved next reliable battery refill timestamp and reason."""

    when: datetime
    source: str
    low_solar_active: bool


def resolve_next_refill(
    now: datetime,
    *,
    solar_start: dt_time,
    free_start: dt_time | None,
    free_source: str | None,
    forecast_today_kwh: float | None,
    forecast_tomorrow_kwh: float | None,
    low_solar_kwh: float,
) -> RefillTarget:
    """Determine the next reliable battery refill time after ``now``.

    - Before today's ``solar_start``: evaluates today's forecast (falling back
      to tomorrow's if only that is configured) to decide between today's
      ``solar_start`` and today's free-energy window.
    - Between ``solar_start`` and ``free_start`` on a low-solar day: targets
      today's free-energy window if it is still ahead.
    - Otherwise: evaluates tomorrow's forecast to decide between tomorrow's
      ``solar_start`` and tomorrow's free-energy window.
    """
    now_time = now.time()

    def _at_day(day_offset: int, t: dt_time) -> datetime:
        base = now + timedelta(days=day_offset)
        return base.replace(
            hour=t.hour, minute=t.minute, second=t.second, microsecond=0
        )

    def _is_low(forecast: float | None) -> bool:
        return forecast is not None and low_solar_kwh > 0 and forecast < low_solar_kwh

    today_forecast = (
        forecast_today_kwh if forecast_today_kwh is not None else forecast_tomorrow_kwh
    )

    if now_time < solar_start:
        if (
            free_start is not None
            and free_source is not None
            and _is_low(today_forecast)
        ):
            candidate = _at_day(0, free_start)
            if candidate <= now:
                candidate = _at_day(1, free_start)
            return RefillTarget(
                when=candidate, source=free_source, low_solar_active=True
            )
        return RefillTarget(
            when=_at_day(0, solar_start),
            source=REFILL_SOURCE_SOLAR,
            low_solar_active=False,
        )

    # After today's solar start: if today is a low-solar day and today's
    # free-energy window is still ahead, target today's free-energy window.
    if (
        free_start is not None
        and free_source is not None
        and now_time < free_start
        and _is_low(forecast_today_kwh)
    ):
        return RefillTarget(
            when=_at_day(0, free_start),
            source=free_source,
            low_solar_active=True,
        )

    # Look ahead to tomorrow's refill.
    if (
        free_start is not None
        and free_source is not None
        and _is_low(forecast_tomorrow_kwh)
    ):
        return RefillTarget(
            when=_at_day(1, free_start),
            source=free_source,
            low_solar_active=True,
        )
    return RefillTarget(
        when=_at_day(1, solar_start),
        source=REFILL_SOURCE_SOLAR,
        low_solar_active=False,
    )


@dataclass(frozen=True, slots=True)
class PlannerMetrics:
    """Computed read-only overnight planning outputs."""

    predicted_overnight_load_kwh: float
    required_overnight_soc: float | None
    exportable_battery_surplus_kwh: float | None
    exportable_surplus_soc: float | None
    estimated_sunrise_soc: float | None
    usable_capacity_kwh: float | None
    backup_reserve_soc: float | None
    max_soc: float | None
    battery_soh: float | None = None


def compute_planner_metrics(
    *,
    predicted_load_kwh: float,
    soc: float | None,
    capacity_kwh: float | None,
    min_soc: float | None,
    max_soc: float | None,
    backup_reserve_soc: float | None,
    safety_buffer_soc: float,
    soh: float | None = None,
    remaining_solar_kwh: float | None = None,
) -> PlannerMetrics:
    """Compute Required overnight SoC, Exportable surplus and Sunrise SoC.

    Divides predicted kWh load by usable battery capacity
    (``capacity * (MaxSoC - MinSoC) / 100 * (SoH / 100)``, matching
    ``derived.battery_energy``) so SoC requirements stay conservative and
    consistent with ``Battery usable energy``.
    """
    predicted = round(max(0.0, predicted_load_kwh), 2)
    energy = battery_energy(
        soc,
        capacity_kwh,
        min_soc=min_soc,
        max_soc=max_soc,
        reserve_soc=backup_reserve_soc,
        off_grid=False,
        soh=soh,
    )
    if energy is None or energy.usable_capacity <= 0 or soc is None:
        return PlannerMetrics(
            predicted_overnight_load_kwh=predicted,
            required_overnight_soc=None,
            exportable_battery_surplus_kwh=None,
            exportable_surplus_soc=None,
            estimated_sunrise_soc=None,
            usable_capacity_kwh=None,
            backup_reserve_soc=backup_reserve_soc,
            max_soc=max_soc,
            battery_soh=None,
        )

    effective_max = 100.0 if max_soc is None else _clamp(max_soc, 0.0, 100.0)
    effective_reserve = (
        _clamp(backup_reserve_soc, 0.0, effective_max)
        if backup_reserve_soc is not None
        else (_clamp(min_soc, 0.0, effective_max) if min_soc is not None else 0.0)
    )
    usable_cap = energy.usable_capacity
    credit_kwh = (
        max(0.0, remaining_solar_kwh) if remaining_solar_kwh is not None else 0.0
    )
    net_load_kwh = max(0.0, max(0.0, predicted_load_kwh) - credit_kwh)
    load_soc_pct = (net_load_kwh / usable_cap) * 100.0
    floor_soc = min(effective_max, effective_reserve + safety_buffer_soc)
    required_soc = _clamp(floor_soc + load_soc_pct, floor_soc, effective_max)
    surplus_soc = max(0.0, _clamp(soc, 0.0, 100.0) - required_soc)
    surplus_kwh = usable_cap * surplus_soc / 100.0
    sunrise_soc = _clamp(soc - load_soc_pct, 0.0, effective_max)

    return PlannerMetrics(
        predicted_overnight_load_kwh=predicted,
        required_overnight_soc=round(required_soc, 1),
        exportable_battery_surplus_kwh=round(surplus_kwh, 2),
        exportable_surplus_soc=round(surplus_soc, 1),
        estimated_sunrise_soc=round(sunrise_soc, 1),
        usable_capacity_kwh=round(usable_cap, 2),
        backup_reserve_soc=round(effective_reserve, 1),
        max_soc=round(effective_max, 1),
        battery_soh=energy.soh,
    )


def read_forecast_entity_kwh(
    hass: HomeAssistant, entity_id: str | None
) -> float | None:
    """Read a numeric solar forecast state in kWh (converting Wh -> kWh)."""
    if not entity_id:
        return None
    state = hass.states.get(entity_id)
    if state is None or state.state in ("unknown", "unavailable", ""):
        return None
    try:
        value = float(state.state)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    unit = str(state.attributes.get("unit_of_measurement") or "").strip().lower()
    if unit == "wh":
        value /= 1000.0
    return round(value, 3)


class BatteryPlanner:
    """Learns hourly house load and computes overnight battery reserve metrics."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SungrowEmsConfigEntry,
        runtime: SungrowEmsRuntimeData,
        settings: PlannerSettings,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.runtime = runtime
        self.settings = settings
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.planner.{entry.entry_id}"
        )
        self.profile = HourlyLoadProfile()
        self.calibrator = SolarCalibrator()
        self.metrics: PlannerMetrics | None = None
        self.refill: RefillTarget | None = None
        self.raw_forecast_today_kwh: float | None = None
        self.raw_forecast_tomorrow_kwh: float | None = None
        self.raw_forecast_remaining_today_kwh: float | None = None
        self.calibrated_forecast_today_kwh: float | None = None
        self.calibrated_forecast_tomorrow_kwh: float | None = None
        self.calibrated_forecast_remaining_today_kwh: float | None = None

        # Current clock-hour integration accumulator.
        self._bucket_date: date | None = None
        self._bucket_hour: int | None = None
        self._bucket_kwh: float = 0.0
        self._bucket_seconds: float = 0.0
        self._last_sample_at: datetime | None = None
        self._last_house_kw: float | None = None

        self._listeners: list[Callable[[], None]] = []

    # -- lifecycle -----------------------------------------------------------

    async def async_load(self) -> None:
        """Load persisted hourly profile and calibration ratio from Store."""
        try:
            saved = await self._store.async_load()
        except Exception:
            _LOGGER.warning(
                "Could not load planner history from storage", exc_info=True
            )
            saved = None
        if isinstance(saved, Mapping):
            self.profile = HourlyLoadProfile.from_dict(saved.get("profile"))
            self.calibrator = SolarCalibrator.from_dict(saved.get("calibrator"))

    async def async_save(self) -> None:
        """Persist the hourly profile and calibration ratio to Store."""
        payload = {
            "profile": self.profile.to_dict(),
            "calibrator": self.calibrator.to_dict(),
        }
        try:
            await self._store.async_save(payload)
        except Exception:
            _LOGGER.warning("Could not save planner history to storage", exc_info=True)

    def _schedule_save(self) -> None:
        self.hass.async_create_task(self.async_save())

    async def async_reset_profile(self, *, reset_calibration: bool = False) -> None:
        """Clear learned hourly load buckets (and optionally solar calibration)."""
        self.profile = HourlyLoadProfile()
        if reset_calibration:
            self.calibrator = SolarCalibrator()
        self._bucket_date = None
        self._bucket_hour = None
        self._bucket_kwh = 0.0
        self._bucket_seconds = 0.0
        self._last_sample_at = None
        self._last_house_kw = None
        self._update()
        await self.async_save()

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Subscribe to derived/coordinator updates, forecast entities and clock."""
        unsubs: list[CALLBACK_TYPE] = []
        if self.runtime.derived is not None:
            unsubs.append(self.runtime.derived.add_listener(self._async_handle_update))
        else:
            unsubs.append(
                self.runtime.inverter.async_add_listener(self._async_handle_update)
            )

        forecast_ids = [
            eid
            for eid in (
                self.settings.forecast_today_entity,
                self.settings.forecast_tomorrow_entity,
                self.settings.forecast_remaining_today_entity,
            )
            if eid
        ]
        if forecast_ids:
            unsubs.append(
                async_track_state_change_event(
                    self.hass, forecast_ids, self._async_forecast_changed
                )
            )

        # Refresh every 5 minutes so predicted load shrinks smoothly even if
        # telemetry is quiet, and flush hourly load buckets at :00:00.
        unsubs.append(
            async_track_time_change(
                self.hass,
                self._async_time_trigger,
                minute=[0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55],
                second=0,
            )
        )

        self._update()

        @callback
        def _stop() -> None:
            for unsub in unsubs:
                unsub()
            self._listeners.clear()

        return _stop

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    @callback
    def _async_handle_update(self) -> None:
        self._update()

    @callback
    def _async_forecast_changed(self, _event: Event[EventStateChangedData]) -> None:
        self._update()

    @callback
    def _async_time_trigger(self, now: datetime) -> None:
        self._update(now=dt_util.as_local(now))

    # -- live inputs ---------------------------------------------------------

    def _ev_power_w(self) -> float:
        """Live EV charger power (W), preferring direct AC22E-01 then iHM."""
        ac22 = self.runtime.ac22
        if (
            ac22 is not None
            and getattr(ac22, "last_update_success", True)
            and ac22.data is not None
        ):
            ac22_w = ac22.data.get_float("ac22_charging_power")
            if ac22_w is not None and ac22_w > 0:
                return ac22_w
        ihm = self.runtime.ihm
        if (
            ihm is not None
            and getattr(ihm, "last_update_success", True)
            and ihm.data is not None
        ):
            ihm_w = ihm.data.get_float("ihm_ev_charger_power")
            if ihm_w is not None and ihm_w > 0:
                return ihm_w
        return 0.0

    def _house_load_kw(self) -> float | None:
        """Instantaneous household load in kW, excluding EV charger power."""
        ev_kw = self._ev_power_w() / 1000.0
        ihm = self.runtime.ihm
        if (
            ihm is not None
            and getattr(ihm, "last_update_success", True)
            and ihm.data is not None
        ):
            load_kw = ihm.data.get_float("ihm_total_load_power")
            if load_kw is not None:
                return max(0.0, load_kw - ev_kw)
        inv_coord = self.runtime.inverter
        inv = (
            inv_coord.data if getattr(inv_coord, "last_update_success", True) else None
        )
        if inv is not None:
            load_w = inv.get_float("mb_load_power")
            if load_w is not None:
                return max(0.0, load_w / 1000.0 - ev_kw)
        return None

    def _battery_inputs(
        self,
    ) -> tuple[
        float | None,
        float | None,
        float | None,
        float | None,
        float | None,
        float | None,
    ]:
        """Return ``(soc, capacity_kwh, min_soc, max_soc, backup_reserve_soc, soh)``."""
        inv_coord = self.runtime.inverter
        inv = (
            inv_coord.data if getattr(inv_coord, "last_update_success", True) else None
        )
        ihm_coord = self.runtime.ihm
        ihm = (
            ihm_coord.data
            if ihm_coord is not None and getattr(ihm_coord, "last_update_success", True)
            else None
        )
        soc = inv.get_float("mb_battery_soc") if inv is not None else None
        if soc is None and ihm is not None:
            soc = ihm.get_float("ihm_battery_soc")
        min_soc = inv.get_float("mb_min_soc") if inv is not None else None
        max_soc = inv.get_float("mb_max_soc") if inv is not None else None
        reserve_soc = (
            inv.get_float("mb_backup_reserve_soc") if inv is not None else None
        )
        soh = inv.get_float("mb_battery_soh") if inv is not None else None
        capacity = (
            self.runtime.derived.battery_capacity
            if self.runtime.derived is not None
            else None
        )
        return soc, capacity, min_soc, max_soc, reserve_soc, soh

    def _daily_pv_kwh(self) -> float | None:
        inv_coord = self.runtime.inverter
        if (
            not getattr(inv_coord, "last_update_success", True)
            or inv_coord.data is None
        ):
            return None
        return inv_coord.data.get_float("mb_daily_pv_generation")

    # -- core update ---------------------------------------------------------

    def _integrate_house_load(self, now: datetime, house_kw: float | None) -> bool:
        """Integrate house load into the current clock hour; return True if saved."""
        saved = False
        cur_date = now.date()
        cur_hour = now.hour

        if self._bucket_date is None or self._bucket_hour is None:
            self._bucket_date = cur_date
            self._bucket_hour = cur_hour

        # If we stayed in the same clock hour, integrate elapsed energy.
        if (
            self._last_sample_at is not None
            and self._last_house_kw is not None
            and (self._bucket_date, self._bucket_hour) == (cur_date, cur_hour)
        ):
            elapsed = (now - self._last_sample_at).total_seconds()
            if 0 < elapsed <= INTEGRATION_MAX_GAP_SECONDS:
                self._bucket_kwh += self._last_house_kw * (elapsed / 3600.0)
                self._bucket_seconds += elapsed
        elif (self._bucket_date, self._bucket_hour) != (cur_date, cur_hour):
            # Clock hour rolled over: include the tail up to the hour boundary
            # if the last sample was recent.
            if self._last_sample_at is not None and self._last_house_kw is not None:
                boundary = now.replace(minute=0, second=0, microsecond=0)
                tail = (boundary - self._last_sample_at).total_seconds()
                if 0 < tail <= INTEGRATION_MAX_GAP_SECONDS:
                    self._bucket_kwh += self._last_house_kw * (tail / 3600.0)
                    self._bucket_seconds += tail
            if self._bucket_seconds >= MIN_OBSERVED_SECONDS_PER_HOUR:
                full_hour_kwh = self._bucket_kwh * (3600.0 / self._bucket_seconds)
                self.profile.record(
                    self._bucket_hour,
                    full_hour_kwh,
                    is_weekend=self._bucket_date.weekday() >= 5,
                    learning_days=self.settings.learning_days,
                )
                saved = True
            self._bucket_date = cur_date
            self._bucket_hour = cur_hour
            self._bucket_kwh = 0.0
            self._bucket_seconds = 0.0

        self._last_sample_at = now
        self._last_house_kw = house_kw
        return saved

    def _update(self, now: datetime | None = None) -> None:
        local_now = dt_util.as_local(now) if now is not None else dt_util.now()
        dirty = self._integrate_house_load(local_now, self._house_load_kw())

        raw_today = read_forecast_entity_kwh(
            self.hass, self.settings.forecast_today_entity
        )
        raw_tomorrow = read_forecast_entity_kwh(
            self.hass, self.settings.forecast_tomorrow_entity
        )
        raw_remaining = read_forecast_entity_kwh(
            self.hass, self.settings.forecast_remaining_today_entity
        )
        self.raw_forecast_today_kwh = raw_today
        self.raw_forecast_tomorrow_kwh = raw_tomorrow
        self.raw_forecast_remaining_today_kwh = raw_remaining

        if self.calibrator.observe(
            local_now,
            forecast_today_kwh=raw_today,
            actual_pv_kwh=self._daily_pv_kwh(),
            learning_days=self.settings.learning_days,
        ):
            dirty = True

        cal_today = self.calibrator.apply(
            raw_today, enabled=self.settings.calibration_enabled
        )
        cal_tomorrow = self.calibrator.apply(
            raw_tomorrow, enabled=self.settings.calibration_enabled
        )
        cal_remaining = self.calibrator.apply(
            raw_remaining, enabled=self.settings.calibration_enabled
        )
        self.calibrated_forecast_today_kwh = cal_today
        self.calibrated_forecast_tomorrow_kwh = cal_tomorrow
        self.calibrated_forecast_remaining_today_kwh = cal_remaining

        free_start, free_source = resolve_free_window_start(self.entry.options)
        self.refill = resolve_next_refill(
            local_now,
            solar_start=self.settings.solar_start,
            free_start=free_start,
            free_source=free_source,
            forecast_today_kwh=cal_today,
            forecast_tomorrow_kwh=cal_tomorrow,
            low_solar_kwh=self.settings.low_solar_kwh,
        )

        predicted_kwh = self.profile.predict_load_kwh(
            local_now,
            self.refill.when,
            fallback_kw=self.settings.fallback_load_kw,
            weekend_split=self.settings.weekend_split,
        )
        soc, capacity, min_soc, max_soc, reserve_soc, soh = self._battery_inputs()
        # Only credit today's remaining solar once we are at or past today's
        # solar_start: before solar_start (e.g. 00:00-08:00), refill.when is
        # today's solar_start so all of today's solar occurs *after* refill.
        remaining_credit = (
            cal_remaining if local_now.time() >= self.settings.solar_start else None
        )
        self.metrics = compute_planner_metrics(
            predicted_load_kwh=predicted_kwh,
            soc=soc,
            capacity_kwh=capacity,
            min_soc=min_soc,
            max_soc=max_soc,
            backup_reserve_soc=reserve_soc,
            safety_buffer_soc=self.settings.safety_buffer_soc,
            soh=soh,
            remaining_solar_kwh=remaining_credit,
        )

        if dirty:
            self._schedule_save()
        self._notify()

    # -- readouts for entities & diagnostics ---------------------------------

    def hours_to_refill(self, now: datetime | None = None) -> float | None:
        if self.refill is None:
            return None
        local_now = dt_util.as_local(now) if now is not None else dt_util.now()
        return round(
            max(0.0, (self.refill.when - local_now).total_seconds() / 3600.0), 2
        )

    def common_attributes(self) -> dict[str, Any]:
        refill = self.refill
        metrics = self.metrics
        return {
            "next_refill_time": refill.when.isoformat() if refill is not None else None,
            "refill_source": refill.source if refill is not None else None,
            "low_solar_active": refill.low_solar_active
            if refill is not None
            else False,
            "hours_to_refill": self.hours_to_refill(),
            "learned_days": self.profile.learned_days,
            "learned_hours": self.profile.total_samples,
            "weekend_split": self.settings.weekend_split,
            "safety_buffer_soc": self.settings.safety_buffer_soc,
            "usable_capacity_kwh": (
                metrics.usable_capacity_kwh if metrics is not None else None
            ),
            "battery_soh": (metrics.battery_soh if metrics is not None else None),
            "forecast_today_kwh": self.calibrated_forecast_today_kwh,
            "forecast_tomorrow_kwh": self.calibrated_forecast_tomorrow_kwh,
            "forecast_remaining_today_kwh": self.calibrated_forecast_remaining_today_kwh,
            "calibration_enabled": self.settings.calibration_enabled,
            "calibration_ratio": (
                round(self.calibrator.ratio, 3) if self.calibrator.samples > 0 else None
            ),
            "calibration_samples": self.calibrator.samples,
        }

    def diagnostics(self) -> dict[str, Any]:
        return {
            "settings": {
                "solar_start": self.settings.solar_start.isoformat(),
                "safety_buffer_soc": self.settings.safety_buffer_soc,
                "fallback_load_kw": self.settings.fallback_load_kw,
                "learning_days": self.settings.learning_days,
                "weekend_split": self.settings.weekend_split,
                "forecast_today_configured": bool(self.settings.forecast_today_entity),
                "forecast_tomorrow_configured": bool(
                    self.settings.forecast_tomorrow_entity
                ),
                "forecast_remaining_today_configured": bool(
                    self.settings.forecast_remaining_today_entity
                ),
                "low_solar_kwh": self.settings.low_solar_kwh,
                "calibration_enabled": self.settings.calibration_enabled,
            },
            "metrics": (
                {
                    "predicted_overnight_load_kwh": self.metrics.predicted_overnight_load_kwh,
                    "required_overnight_soc": self.metrics.required_overnight_soc,
                    "exportable_battery_surplus_kwh": self.metrics.exportable_battery_surplus_kwh,
                    "exportable_surplus_soc": self.metrics.exportable_surplus_soc,
                    "estimated_sunrise_soc": self.metrics.estimated_sunrise_soc,
                }
                if self.metrics is not None
                else None
            ),
            "refill": (
                {
                    "when": self.refill.when.isoformat(),
                    "source": self.refill.source,
                    "low_solar_active": self.refill.low_solar_active,
                }
                if self.refill is not None
                else None
            ),
            "profile": self.profile.to_dict(),
            "calibrator": self.calibrator.to_dict(),
        }
