"""Optional free-energy / capped off-peak window tracker (purely local, read-only).

Enabled via the options flow (off by default). Tracks grid import accumulated
strictly inside a daily local-time window [start, end) (overnight windows with
end < start are supported) and exposes:

  * Free energy active   (binary_sensor: on while inside the window and below cap)
  * Free energy used     (sensor, kWh: grid import used inside today's window)
  * Free energy remaining (sensor, kWh: cap - used, unavailable when cap == 0)

Uses the spike-filtered iHM grid import meter when an iHomeManager is
configured, falling back to the inverter's total grid import register.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import (
    CONF_FREE_ENERGY_CAP,
    CONF_FREE_ENERGY_END,
    CONF_FREE_ENERGY_START,
    CONF_SPIKE_MAX_JUMP,
    DEFAULT_FREE_ENERGY_CAP,
    DEFAULT_FREE_ENERGY_END,
    DEFAULT_FREE_ENERGY_START,
    DEFAULT_SPIKE_MAX_JUMP,
)
from .coordinator import (
    SungrowEmsConfigEntry,
    SungrowEmsRuntimeData,
    get_option,
)

_LOGGER = logging.getLogger(__name__)

FREE_ENERGY_ACTIVE_KEY = "free_energy_active"
FREE_ENERGY_USED_KEY = "free_energy_used"
FREE_ENERGY_REMAINING_KEY = "free_energy_remaining"


def parse_local_time(raw: Any, fallback: str) -> dt_time:
    """Parse an ``HH:MM`` or ``HH:MM:SS`` string into a ``datetime.time``."""
    text = str(raw).strip() if raw is not None else fallback
    parts = text.split(":")
    try:
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
        second = int(parts[2]) if len(parts) > 2 else 0
        return dt_time(hour, minute, second)
    except (IndexError, ValueError):
        fb = fallback.split(":")
        return dt_time(int(fb[0]), int(fb[1]), int(fb[2]) if len(fb) > 2 else 0)


def in_window(now_time: dt_time, start: dt_time, end: dt_time) -> bool:
    """True when ``now_time`` lies in ``[start, end)`` (supports overnight wrap)."""
    if start < end:
        return start <= now_time < end
    if start > end:
        return now_time >= start or now_time < end
    return False


@dataclass(frozen=True, slots=True)
class FreeEnergySettings:
    """Configured free-energy window and optional daily import cap."""

    start: dt_time
    end: dt_time
    cap_kwh: float

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> FreeEnergySettings:
        return cls(
            start=parse_local_time(
                options.get(CONF_FREE_ENERGY_START), DEFAULT_FREE_ENERGY_START
            ),
            end=parse_local_time(
                options.get(CONF_FREE_ENERGY_END), DEFAULT_FREE_ENERGY_END
            ),
            cap_kwh=max(
                0.0, float(options.get(CONF_FREE_ENERGY_CAP, DEFAULT_FREE_ENERGY_CAP))
            ),
        )


class FreeEnergyTracker:
    """Tracks grid import inside a daily free-energy window."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SungrowEmsConfigEntry,
        runtime: SungrowEmsRuntimeData,
        settings: FreeEnergySettings,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.runtime = runtime
        self.settings = settings
        self.max_delta = float(
            get_option(entry, CONF_SPIKE_MAX_JUMP, DEFAULT_SPIKE_MAX_JUMP)
        )
        self.used_kwh: float = 0.0
        self.period: date | None = None
        self.last_source: float | None = None
        self.day_start: datetime = dt_util.start_of_local_day()
        self._ready = False
        self._listeners: list[Callable[[], None]] = []

    # -- lifecycle -----------------------------------------------------------

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Subscribe to derived updates, window boundaries and local midnight."""
        unsubs: list[CALLBACK_TYPE] = []
        if self.runtime.derived is not None:
            unsubs.append(self.runtime.derived.add_listener(self._async_handle_update))
        else:
            unsubs.append(
                self.runtime.inverter.async_add_listener(self._async_handle_update)
            )
        s = self.settings
        for target_time in sorted({s.start, s.end, dt_time(0, 0, 0)}):
            unsubs.append(
                async_track_time_change(
                    self.hass,
                    self._async_time_trigger,
                    hour=target_time.hour,
                    minute=target_time.minute,
                    second=target_time.second,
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
        used_kwh: float | None,
        last_source: float | None,
        period: date | None,
    ) -> None:
        """Restore persisted state from FreeEnergyUsedSensor before marking ready."""
        today = dt_util.now().date()
        if used_kwh is not None and used_kwh >= 0 and period == today:
            self.used_kwh = used_kwh
            self.period = period
        if last_source is not None:
            self.last_source = last_source
        self._ready = True
        self._async_handle_update()

    # -- state ---------------------------------------------------------------

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def in_window_now(self) -> bool:
        now_local = dt_util.now().time().replace(microsecond=0)
        return in_window(now_local, self.settings.start, self.settings.end)

    @property
    def cap_reached(self) -> bool:
        return self.settings.cap_kwh > 0 and self.used_kwh >= self.settings.cap_kwh

    @property
    def active(self) -> bool:
        return self.in_window_now and not self.cap_reached

    @property
    def remaining_kwh(self) -> float | None:
        if self.settings.cap_kwh <= 0:
            return None
        return round(max(self.settings.cap_kwh - self.used_kwh, 0.0), 2)

    def attributes(self) -> dict[str, Any]:
        return {
            "window_start": self.settings.start.strftime("%H:%M"),
            "window_end": self.settings.end.strftime("%H:%M"),
            "cap_kwh": self.settings.cap_kwh if self.settings.cap_kwh > 0 else None,
            "used_kwh": round(self.used_kwh, 3),
            "remaining_kwh": self.remaining_kwh,
            "cap_reached": self.cap_reached,
        }

    def diagnostics(self) -> dict[str, Any]:
        return {
            **self.attributes(),
            "active": self.active,
            "in_window": self.in_window_now,
            "period": self.period.isoformat() if self.period else None,
            "last_source": self.last_source,
        }

    # -- updates -------------------------------------------------------------

    def _source_kwh(self) -> float | None:
        """Current cumulative grid import meter in kWh."""
        derived = self.runtime.derived
        if self.runtime.ihm is not None and derived is not None:
            return derived.import_safe.value
        data = self.runtime.inverter.data
        if data is None or not self.runtime.inverter.last_update_success:
            return None
        return data.get_float("mb_total_import_energy")

    def _update(self) -> None:
        now_local = dt_util.now()
        today = now_local.date()
        self.day_start = dt_util.start_of_local_day(today)
        if self.period != today:
            self.used_kwh = 0.0
            self.period = today

        if not self._ready:
            return

        source = self._source_kwh()
        if source is None:
            return
        if self.last_source is not None and in_window(
            now_local.time().replace(microsecond=0),
            self.settings.start,
            self.settings.end,
        ):
            delta = source - self.last_source
            if 0 < delta <= self.max_delta:
                self.used_kwh += delta
            elif delta > self.max_delta:
                _LOGGER.warning(
                    "Free-energy tracker skipped an implausible step of %.3f kWh (limit %.1f)",
                    delta,
                    self.max_delta,
                )
        self.last_source = source

    @callback
    def _async_handle_update(self) -> None:
        self._update()
        for listener in list(self._listeners):
            listener()

    @callback
    def _async_time_trigger(self, _now: datetime) -> None:
        self._async_handle_update()
