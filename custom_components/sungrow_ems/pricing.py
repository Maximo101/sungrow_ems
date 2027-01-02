"""Optional electricity pricing & cost tracker (purely local, read-only).

Enabled via the options flow (off by default). Evaluates time-of-use import
tariffs and feed-in tariffs (including overnight windows, weekday-only peak,
and daily kWh caps on special/free import and peak FiT windows), and exposes
nine restart-safe sensors using Home Assistant's configured currency:

  * Current electricity price  (currency/kWh, measurement)
  * Current feed-in tariff     (currency/kWh, measurement)
  * Daily import cost          (currency, total, resets at local midnight)
  * Daily export credit        (currency, total, resets at local midnight)
  * Daily net cost             (currency, measurement, includes daily supply)
  * Yesterday net cost         (currency, measurement, captured at midnight)
  * Total electricity cost     (currency, total_increasing, supply + import)
  * Total export credit        (currency, total_increasing)

Import precedence:
  Special/Free (while under cap; reverts to Default/Shoulder once exceeded)
  -> Peak (respecting weekdays-only toggle) -> Off-peak -> Default/Shoulder.

Export (FiT) precedence:
  Peak FiT (while under cap; reverts to Default FiT once exceeded) -> Default FiT.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
import logging
import math
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_PRICING_DAILY_SUPPLY,
    CONF_PRICING_FIT_DEFAULT,
    CONF_PRICING_FIT_ENTITY,
    CONF_PRICING_FIT_PEAK_CAP,
    CONF_PRICING_FIT_PEAK_END,
    CONF_PRICING_FIT_PEAK_RATE,
    CONF_PRICING_FIT_PEAK_START,
    CONF_PRICING_IMPORT_PRICE_ENTITY,
    CONF_PRICING_OFFPEAK_END,
    CONF_PRICING_OFFPEAK_RATE,
    CONF_PRICING_OFFPEAK_START,
    CONF_PRICING_PEAK_END,
    CONF_PRICING_PEAK_RATE,
    CONF_PRICING_PEAK_START,
    CONF_PRICING_PEAK_WEEKDAYS_ONLY,
    CONF_PRICING_SHOULDER_RATE,
    CONF_PRICING_SPECIAL_CAP,
    CONF_PRICING_SPECIAL_END,
    CONF_PRICING_SPECIAL_RATE,
    CONF_PRICING_SPECIAL_START,
    CONF_SPIKE_MAX_JUMP,
    DEFAULT_PRICING_DAILY_SUPPLY,
    DEFAULT_PRICING_FIT_DEFAULT,
    DEFAULT_PRICING_FIT_PEAK_CAP,
    DEFAULT_PRICING_FIT_PEAK_END,
    DEFAULT_PRICING_FIT_PEAK_RATE,
    DEFAULT_PRICING_FIT_PEAK_START,
    DEFAULT_PRICING_OFFPEAK_END,
    DEFAULT_PRICING_OFFPEAK_RATE,
    DEFAULT_PRICING_OFFPEAK_START,
    DEFAULT_PRICING_PEAK_END,
    DEFAULT_PRICING_PEAK_RATE,
    DEFAULT_PRICING_PEAK_START,
    DEFAULT_PRICING_PEAK_WEEKDAYS_ONLY,
    DEFAULT_PRICING_SHOULDER_RATE,
    DEFAULT_PRICING_SPECIAL_CAP,
    DEFAULT_PRICING_SPECIAL_END,
    DEFAULT_PRICING_SPECIAL_RATE,
    DEFAULT_PRICING_SPECIAL_START,
    DEFAULT_SPIKE_MAX_JUMP,
)
from .coordinator import (
    SungrowEmsConfigEntry,
    SungrowEmsRuntimeData,
    get_option,
)
from .free_energy import in_window, parse_local_time

_LOGGER = logging.getLogger(__name__)

PRICING_CURRENT_IMPORT_PRICE_KEY = "current_electricity_price"
PRICING_CURRENT_FIT_KEY = "current_feed_in_tariff"
PRICING_CURRENT_TARIFF_PERIOD_KEY = "current_tariff_period"
PRICING_DAILY_IMPORT_COST_KEY = "daily_import_cost"
PRICING_DAILY_EXPORT_CREDIT_KEY = "daily_export_credit"
PRICING_DAILY_NET_COST_KEY = "daily_net_cost"
PRICING_YESTERDAY_NET_COST_KEY = "yesterday_net_cost"
PRICING_TOTAL_ELECTRICITY_COST_KEY = "total_electricity_cost"
PRICING_TOTAL_EXPORT_CREDIT_KEY = "total_export_credit"

TARIFF_PERIOD_LABELS: Mapping[str, str] = {
    "dynamic": "Dynamic",
    "special": "Special",
    "peak": "Peak",
    "off_peak": "Off-peak",
    "shoulder": "Shoulder",
}
TARIFF_PERIOD_OPTIONS: tuple[str, ...] = (
    "Dynamic",
    "Special",
    "Peak",
    "Off-peak",
    "Shoulder",
)

PRICING_SENSOR_KEYS: tuple[str, ...] = (
    PRICING_CURRENT_IMPORT_PRICE_KEY,
    PRICING_CURRENT_FIT_KEY,
    PRICING_CURRENT_TARIFF_PERIOD_KEY,
    PRICING_DAILY_IMPORT_COST_KEY,
    PRICING_DAILY_EXPORT_CREDIT_KEY,
    PRICING_DAILY_NET_COST_KEY,
    PRICING_YESTERDAY_NET_COST_KEY,
    PRICING_TOTAL_ELECTRICITY_COST_KEY,
    PRICING_TOTAL_EXPORT_CREDIT_KEY,
)


@dataclass(frozen=True, slots=True)
class PricingSettings:
    """Configured electricity import and feed-in tariff schedule."""

    daily_supply_charge: float
    shoulder_rate: float
    peak_start: dt_time
    peak_end: dt_time
    peak_rate: float
    peak_weekdays_only: bool
    offpeak_start: dt_time
    offpeak_end: dt_time
    offpeak_rate: float
    special_start: dt_time
    special_end: dt_time
    special_rate: float
    special_cap_kwh: float
    fit_default_rate: float
    fit_peak_start: dt_time
    fit_peak_end: dt_time
    fit_peak_rate: float
    fit_peak_cap_kwh: float
    import_price_entity: str | None = None
    fit_entity: str | None = None

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> PricingSettings:
        def _clean_eid(raw: Any) -> str | None:
            if raw is None:
                return None
            text = str(raw).strip()
            return text or None

        return cls(
            daily_supply_charge=max(
                0.0,
                float(
                    options.get(CONF_PRICING_DAILY_SUPPLY, DEFAULT_PRICING_DAILY_SUPPLY)
                ),
            ),
            shoulder_rate=float(
                options.get(CONF_PRICING_SHOULDER_RATE, DEFAULT_PRICING_SHOULDER_RATE)
            ),
            peak_start=parse_local_time(
                options.get(CONF_PRICING_PEAK_START), DEFAULT_PRICING_PEAK_START
            ),
            peak_end=parse_local_time(
                options.get(CONF_PRICING_PEAK_END), DEFAULT_PRICING_PEAK_END
            ),
            peak_rate=float(
                options.get(CONF_PRICING_PEAK_RATE, DEFAULT_PRICING_PEAK_RATE)
            ),
            peak_weekdays_only=bool(
                options.get(
                    CONF_PRICING_PEAK_WEEKDAYS_ONLY, DEFAULT_PRICING_PEAK_WEEKDAYS_ONLY
                )
            ),
            offpeak_start=parse_local_time(
                options.get(CONF_PRICING_OFFPEAK_START), DEFAULT_PRICING_OFFPEAK_START
            ),
            offpeak_end=parse_local_time(
                options.get(CONF_PRICING_OFFPEAK_END), DEFAULT_PRICING_OFFPEAK_END
            ),
            offpeak_rate=float(
                options.get(CONF_PRICING_OFFPEAK_RATE, DEFAULT_PRICING_OFFPEAK_RATE)
            ),
            special_start=parse_local_time(
                options.get(CONF_PRICING_SPECIAL_START), DEFAULT_PRICING_SPECIAL_START
            ),
            special_end=parse_local_time(
                options.get(CONF_PRICING_SPECIAL_END), DEFAULT_PRICING_SPECIAL_END
            ),
            special_rate=float(
                options.get(CONF_PRICING_SPECIAL_RATE, DEFAULT_PRICING_SPECIAL_RATE)
            ),
            special_cap_kwh=max(
                0.0,
                float(
                    options.get(CONF_PRICING_SPECIAL_CAP, DEFAULT_PRICING_SPECIAL_CAP)
                ),
            ),
            fit_default_rate=float(
                options.get(CONF_PRICING_FIT_DEFAULT, DEFAULT_PRICING_FIT_DEFAULT)
            ),
            fit_peak_start=parse_local_time(
                options.get(CONF_PRICING_FIT_PEAK_START), DEFAULT_PRICING_FIT_PEAK_START
            ),
            fit_peak_end=parse_local_time(
                options.get(CONF_PRICING_FIT_PEAK_END), DEFAULT_PRICING_FIT_PEAK_END
            ),
            fit_peak_rate=float(
                options.get(CONF_PRICING_FIT_PEAK_RATE, DEFAULT_PRICING_FIT_PEAK_RATE)
            ),
            fit_peak_cap_kwh=max(
                0.0,
                float(
                    options.get(CONF_PRICING_FIT_PEAK_CAP, DEFAULT_PRICING_FIT_PEAK_CAP)
                ),
            ),
            import_price_entity=_clean_eid(
                options.get(CONF_PRICING_IMPORT_PRICE_ENTITY)
            ),
            fit_entity=_clean_eid(options.get(CONF_PRICING_FIT_ENTITY)),
        )

    def import_rate_at(
        self, now_local: datetime, special_used_kwh: float = 0.0
    ) -> tuple[float, str]:
        """Return ``(rate, period_name)`` for grid import at ``now_local``.

        Precedence: Special/Free (while under cap; reverts to Shoulder once
        exceeded) -> Peak (respecting weekdays-only) -> Off-peak -> Shoulder.
        """
        now_t = now_local.time().replace(microsecond=0)
        if in_window(now_t, self.special_start, self.special_end):
            if self.special_cap_kwh <= 0 or special_used_kwh < self.special_cap_kwh:
                return (self.special_rate, "special")
            return (self.shoulder_rate, "shoulder")
        if in_window(now_t, self.peak_start, self.peak_end) and (
            not self.peak_weekdays_only or now_local.weekday() < 5
        ):
            return (self.peak_rate, "peak")
        if in_window(now_t, self.offpeak_start, self.offpeak_end):
            return (self.offpeak_rate, "off_peak")
        return (self.shoulder_rate, "shoulder")

    def export_rate_at(
        self, now_local: datetime, fit_peak_used_kwh: float = 0.0
    ) -> tuple[float, str]:
        """Return ``(rate, period_name)`` for grid export (FiT) at ``now_local``.

        Precedence: Peak FiT (while under cap; reverts to Default FiT once
        exceeded) -> Default FiT.
        """
        now_t = now_local.time().replace(microsecond=0)
        if in_window(now_t, self.fit_peak_start, self.fit_peak_end):
            if self.fit_peak_cap_kwh <= 0 or fit_peak_used_kwh < self.fit_peak_cap_kwh:
                return (self.fit_peak_rate, "peak_fit")
            return (self.fit_default_rate, "default_fit")
        return (self.fit_default_rate, "default_fit")

    def boundary_times(self) -> set[dt_time]:
        """Every unique local time where rates or daily counters change."""
        times: set[dt_time] = {dt_time(0, 0, 0)}
        for start, end in (
            (self.peak_start, self.peak_end),
            (self.offpeak_start, self.offpeak_end),
            (self.special_start, self.special_end),
            (self.fit_peak_start, self.fit_peak_end),
        ):
            if start != end:
                times.add(start)
                times.add(end)
        return times


class PricingTracker:
    """Tracks live electricity rates, daily/yesterday net costs and cumulative totals."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SungrowEmsConfigEntry,
        runtime: SungrowEmsRuntimeData,
        settings: PricingSettings,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.runtime = runtime
        self.settings = settings
        self.max_delta = float(
            get_option(entry, CONF_SPIKE_MAX_JUMP, DEFAULT_SPIKE_MAX_JUMP)
        )
        self.daily_import_cost: float = 0.0
        self.daily_export_credit: float = 0.0
        self.yesterday_net_cost: float | None = None
        self.total_electricity_cost: float = 0.0
        self.total_export_credit: float = 0.0
        self.special_used_kwh: float = 0.0
        self.fit_peak_used_kwh: float = 0.0
        self.last_import_source: float | None = None
        self.last_export_source: float | None = None
        self.period: date | None = None
        self.supply_applied_date: date | None = None
        self.day_start: datetime = dt_util.start_of_local_day()
        self._ready = False
        self._listeners: list[Callable[[], None]] = []

    # -- lifecycle -----------------------------------------------------------

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Subscribe to derived updates, tariff boundaries and local midnight."""
        unsubs: list[CALLBACK_TYPE] = []
        if self.runtime.derived is not None:
            unsubs.append(self.runtime.derived.add_listener(self._async_handle_update))
        else:
            unsubs.append(
                self.runtime.inverter.async_add_listener(self._async_handle_update)
            )
        for target_time in sorted(self.settings.boundary_times()):
            unsubs.append(
                async_track_time_change(
                    self.hass,
                    self._async_time_trigger,
                    hour=target_time.hour,
                    minute=target_time.minute,
                    second=target_time.second,
                )
            )
        ext_ids = [
            eid
            for eid in (self.settings.import_price_entity, self.settings.fit_entity)
            if eid
        ]
        if ext_ids:
            unsubs.append(
                async_track_state_change_event(
                    self.hass, ext_ids, self._async_external_rate_changed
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

    @callback
    def restore(
        self,
        *,
        daily_import_cost: float | None,
        daily_export_credit: float | None,
        yesterday_net_cost: float | None,
        total_electricity_cost: float | None,
        total_export_credit: float | None,
        special_used_kwh: float | None,
        fit_peak_used_kwh: float | None,
        last_import_source: float | None,
        last_export_source: float | None,
        period: date | None,
        supply_applied_date: date | None,
    ) -> None:
        """Restore persisted state from RestoreSensor before marking ready."""
        if total_electricity_cost is not None and total_electricity_cost >= 0:
            self.total_electricity_cost = total_electricity_cost
        if total_export_credit is not None and total_export_credit >= 0:
            self.total_export_credit = total_export_credit
        if yesterday_net_cost is not None:
            self.yesterday_net_cost = yesterday_net_cost
        if period is not None:
            self.period = period
            if daily_import_cost is not None:
                self.daily_import_cost = daily_import_cost
            if daily_export_credit is not None:
                self.daily_export_credit = daily_export_credit
            if special_used_kwh is not None and special_used_kwh >= 0:
                self.special_used_kwh = special_used_kwh
            if fit_peak_used_kwh is not None and fit_peak_used_kwh >= 0:
                self.fit_peak_used_kwh = fit_peak_used_kwh
        if supply_applied_date is not None:
            self.supply_applied_date = supply_applied_date
        if last_import_source is not None:
            self.last_import_source = last_import_source
        if last_export_source is not None:
            self.last_export_source = last_export_source
        self._ready = True
        self._async_handle_update()

    # -- state ---------------------------------------------------------------

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def currency(self) -> str:
        return self.hass.config.currency or "$"

    def _read_external_rate(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unknown", "unavailable", ""):
            return None
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) else None

    @property
    def current_import_price(self) -> float:
        ext = self._read_external_rate(self.settings.import_price_entity)
        if ext is not None:
            return round(ext, 4)
        rate, _ = self.settings.import_rate_at(dt_util.now(), self.special_used_kwh)
        return round(rate, 4)

    @property
    def current_import_period(self) -> str:
        if self._read_external_rate(self.settings.import_price_entity) is not None:
            return "dynamic"
        _, period = self.settings.import_rate_at(dt_util.now(), self.special_used_kwh)
        return period

    @property
    def current_fit_rate(self) -> float:
        ext = self._read_external_rate(self.settings.fit_entity)
        if ext is not None:
            return round(ext, 4)
        rate, _ = self.settings.export_rate_at(dt_util.now(), self.fit_peak_used_kwh)
        return round(rate, 4)

    @property
    def current_fit_period(self) -> str:
        if self._read_external_rate(self.settings.fit_entity) is not None:
            return "dynamic_fit"
        _, period = self.settings.export_rate_at(dt_util.now(), self.fit_peak_used_kwh)
        return period

    @property
    def daily_net_cost(self) -> float:
        return (
            self.settings.daily_supply_charge
            + self.daily_import_cost
            - self.daily_export_credit
        )

    def diagnostics(self) -> dict[str, Any]:
        return {
            "currency": self.currency,
            "current_import_price": self.current_import_price,
            "current_import_period": self.current_import_period,
            "current_fit_rate": self.current_fit_rate,
            "current_fit_period": self.current_fit_period,
            "daily_supply_charge": self.settings.daily_supply_charge,
            "daily_import_cost": round(self.daily_import_cost, 4),
            "daily_export_credit": round(self.daily_export_credit, 4),
            "daily_net_cost": round(self.daily_net_cost, 4),
            "yesterday_net_cost": round(self.yesterday_net_cost, 4)
            if self.yesterday_net_cost is not None
            else None,
            "total_electricity_cost": round(self.total_electricity_cost, 4),
            "total_export_credit": round(self.total_export_credit, 4),
            "special_used_kwh": round(self.special_used_kwh, 3),
            "fit_peak_used_kwh": round(self.fit_peak_used_kwh, 3),
            "period": self.period.isoformat() if self.period else None,
            "supply_applied_date": self.supply_applied_date.isoformat()
            if self.supply_applied_date
            else None,
        }

    # -- updates -------------------------------------------------------------

    def _import_source_kwh(self) -> float | None:
        """Current cumulative grid import meter in kWh."""
        derived = self.runtime.derived
        if self.runtime.ihm is not None and derived is not None:
            return derived.import_safe.value
        data = self.runtime.inverter.data
        if data is None or not self.runtime.inverter.last_update_success:
            return None
        return data.get_float("mb_total_import_energy")

    def _export_source_kwh(self) -> float | None:
        """Current cumulative grid export meter in kWh."""
        derived = self.runtime.derived
        if self.runtime.ihm is not None and derived is not None:
            return derived.export_safe.value
        data = self.runtime.inverter.data
        if data is None or not self.runtime.inverter.last_update_success:
            return None
        return data.get_float("mb_total_export_energy")

    def _roll_day_if_needed(self, today: date) -> None:
        self.day_start = dt_util.start_of_local_day(today)
        if self.period is not None and self.period != today:
            self.yesterday_net_cost = self.daily_net_cost
            self.daily_import_cost = 0.0
            self.daily_export_credit = 0.0
            self.special_used_kwh = 0.0
            self.fit_peak_used_kwh = 0.0
            self.period = today
        elif self.period is None:
            self.period = today

        if self.supply_applied_date != today:
            self.total_electricity_cost += self.settings.daily_supply_charge
            self.supply_applied_date = today

    def _apply_import_delta(self, now_local: datetime, delta: float) -> None:
        ext = self._read_external_rate(self.settings.import_price_entity)
        if ext is not None:
            cost = delta * ext
        else:
            s = self.settings
            now_t = now_local.time().replace(microsecond=0)
            if in_window(now_t, s.special_start, s.special_end):
                if s.special_cap_kwh <= 0:
                    cost = delta * s.special_rate
                else:
                    remaining = max(s.special_cap_kwh - self.special_used_kwh, 0.0)
                    under_cap = min(delta, remaining)
                    over_cap = delta - under_cap
                    cost = under_cap * s.special_rate + over_cap * s.shoulder_rate
                self.special_used_kwh += delta
            else:
                rate, _ = s.import_rate_at(now_local, self.special_used_kwh)
                cost = delta * rate
        self.daily_import_cost += cost
        if cost >= 0:
            self.total_electricity_cost += cost
        else:
            self.total_export_credit += -cost

    def _apply_export_delta(self, now_local: datetime, delta: float) -> None:
        ext = self._read_external_rate(self.settings.fit_entity)
        if ext is not None:
            credit = delta * ext
        else:
            s = self.settings
            now_t = now_local.time().replace(microsecond=0)
            if in_window(now_t, s.fit_peak_start, s.fit_peak_end):
                if s.fit_peak_cap_kwh <= 0:
                    credit = delta * s.fit_peak_rate
                else:
                    remaining = max(s.fit_peak_cap_kwh - self.fit_peak_used_kwh, 0.0)
                    under_cap = min(delta, remaining)
                    over_cap = delta - under_cap
                    credit = under_cap * s.fit_peak_rate + over_cap * s.fit_default_rate
                self.fit_peak_used_kwh += delta
            else:
                credit = delta * s.fit_default_rate
        self.daily_export_credit += credit
        if credit >= 0:
            self.total_export_credit += credit
        else:
            self.total_electricity_cost += -credit

    def _update(self) -> None:
        if not self._ready:
            return
        now_local = dt_util.now()
        self._roll_day_if_needed(now_local.date())

        import_src = self._import_source_kwh()
        if import_src is not None:
            if self.last_import_source is not None:
                delta = import_src - self.last_import_source
                if 0 < delta <= self.max_delta:
                    self._apply_import_delta(now_local, delta)
                elif delta > self.max_delta:
                    _LOGGER.warning(
                        "Pricing tracker skipped an implausible import step of %.3f kWh (limit %.1f)",
                        delta,
                        self.max_delta,
                    )
            self.last_import_source = import_src

        export_src = self._export_source_kwh()
        if export_src is not None:
            if self.last_export_source is not None:
                delta = export_src - self.last_export_source
                if 0 < delta <= self.max_delta:
                    self._apply_export_delta(now_local, delta)
                elif delta > self.max_delta:
                    _LOGGER.warning(
                        "Pricing tracker skipped an implausible export step of %.3f kWh (limit %.1f)",
                        delta,
                        self.max_delta,
                    )
            self.last_export_source = export_src

    @callback
    def _async_handle_update(self) -> None:
        self._update()
        for listener in list(self._listeners):
            listener()

    @callback
    def _async_time_trigger(self, _now: datetime) -> None:
        self._async_handle_update()

    @callback
    def _async_external_rate_changed(
        self, _event: Event[EventStateChangedData]
    ) -> None:
        self._async_handle_update()
