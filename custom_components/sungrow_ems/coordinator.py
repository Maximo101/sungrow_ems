"""Data update coordinators for Sungrow EMS.

One coordinator per physical device (inverter, iHomeManager, optional
AC22E-01 EV charger), each driving its own ``SungrowModbusHub``. They poll
independently, so a slow or offline device never delays the others.

Reliability model:
  * Per-key last-known-good. A register that comes back as a sentinel or out
    of range keeps its previous value. It is only dropped (entity goes
    unavailable) after ``failure_threshold`` consecutive invalid readings.
  * Per-block staleness. A block that fails or is skipped keeps its values
    until it has failed ``failure_threshold`` cycles in a row.
  * Whole-device failure. A cycle where nothing could be read returns the
    previous snapshot. ``UpdateFailed`` (all entities unavailable) is raised
    only after ``failure_threshold`` consecutive failed cycles, or on the very
    first refresh when there is nothing to fall back to.
  * Slow blocks (identity, firmware, settings readback) are read according to
    their ``refresh_interval`` instead of every poll.

Coordinators only ever read (``hub.async_read_blocks``). After a verified
write the controller pushes the written value in with ``async_apply_write``
so entities update at once instead of waiting for the next settings read.

Model profiles (``profiles.py``): once the inverter has reported its device
type code, blocks the model does not have are skipped and registers the
protocol marks unsupported for the model are not published.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_FAILURE_THRESHOLD,
    DEVICE_NAME_AC22,
    DEVICE_NAME_BATTERY,
    DEVICE_NAME_BATTERY_2,
    DEVICE_NAME_IHM,
    DEVICE_NAME_INVERTER,
    DOMAIN,
    MANUFACTURER,
)
from .modbus import ReadResult, SungrowModbusError, SungrowModbusHub
from .profiles import ModelProfile, profile_for
from .registers import (
    AC22_DEVICE_TYPE_CODE,
    IHM_DEVICE_TYPE_CODE,
    REGISTERS_BY_KEY,
    Block,
    Device,
    Value,
    blocks_for,
    decode_register,
    format_ihm_protocol_version,
)

if TYPE_CHECKING:
    from .controller import SungrowController
    from .derived import DerivedEngine
    from .free_energy import FreeEnergyTracker
    from .planner import BatteryPlanner
    from .pricing import PricingTracker
    from .pvoutput import PVOutputUploader

_LOGGER = logging.getLogger(__name__)

#: Keys whose change should refresh the device registry entry.
_IDENTITY_KEYS: dict[Device, tuple[str, ...]] = {
    Device.INVERTER: (
        "mb_serial_number",
        "mb_device_type_code",
        "mb_inverter_firmware",
        "mb_arm_version",
        "mb_dsp_version",
    ),
    Device.IHM: (
        "ihm_software_version",
        "ihm_protocol_version",
        "ihm_device_type_code",
    ),
    Device.AC22: (
        "ac22_device_type_code",
        "ac22_firmware_version",
    ),
    Device.BATTERY: (),
    Device.BATTERY_2: (),
}

#: Lifetime monotonic energy counters (``SensorStateClass.TOTAL_INCREASING``).
#: A transient drop to 0 (for example the first Modbus reply after a WiNet-S2
#: reconnect while its cache is still empty) causes Home Assistant's recorder
#: to treat the recovery as a meter reset and add the full lifetime total into
#: Long-Term Statistics.
LIFETIME_COUNTER_KEYS: frozenset[str] = frozenset(
    {
        "mb_total_output_energy",
        "mb_total_pv_generation",
        "mb_total_export_from_pv",
        "mb_total_battery_charge_from_pv",
        "mb_total_direct_consumption",
        "mb_total_battery_discharge",
        "mb_total_import_energy",
        "mb_total_battery_charge",
        "mb_total_export_energy",
        "ihm_grid_import_energy",
        "ihm_grid_export_energy",
        "ac22_total_charged_energy",
        "bat_total_charge",
        "bat_total_discharge",
        "bat2_total_charge",
        "bat2_total_discharge",
    }
)

#: Consecutive lower positive readings required before accepting a genuine
#: lifetime counter reset on the same hardware (3 polls = ~30 s by default).
_LIFETIME_DROP_CONFIRM_POLLS = 3


def get_option(entry: ConfigEntry, key: str, default: Any) -> Any:
    """Option value, falling back to entry data, then to the default."""
    if key in entry.options:
        return entry.options[key]
    return entry.data.get(key, default)


@dataclass(slots=True, frozen=True)
class SungrowEmsData:
    """Immutable snapshot published to entities after every poll."""

    values: Mapping[str, Value]
    raw: Mapping[str, int]
    updated: Mapping[str, datetime]
    last_success: datetime | None
    consecutive_failures: int
    last_error: str | None
    stale_blocks: tuple[str, ...] = ()
    last_change: datetime | None = None

    def get(self, key: str) -> Value | None:
        """Value for a register key, or None if not available."""
        return self.values.get(key)

    def get_float(self, key: str) -> float | None:
        """Numeric value as float, or None."""
        value = self.values.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        return float(value)

    @staticmethod
    def age_of(stamp: datetime) -> float:
        """Seconds since ``stamp``."""
        return (dt_util.utcnow() - stamp).total_seconds()

    def age(self, key: str | None = None) -> float | None:
        """Seconds since this key (or the last successful poll) was refreshed."""
        stamp = self.updated.get(key) if key else self.last_success
        return None if stamp is None else self.age_of(stamp)


class SungrowEmsCoordinator(DataUpdateCoordinator[SungrowEmsData]):
    """Polls one Sungrow device through its hub."""

    device: Device
    config_entry: SungrowEmsConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SungrowEmsConfigEntry,
        hub: SungrowModbusHub,
        *,
        device: Device,
        scan_interval: float,
        failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        device_id: int | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {device}",
            update_interval=timedelta(seconds=float(scan_interval)),
            always_update=True,
        )
        self.hub = hub
        self.device = device
        self.device_id = device_id
        self.failure_threshold = max(1, int(failure_threshold))
        self.blocks: tuple[Block, ...] = blocks_for(device)
        self._block_keys: dict[str, tuple[str, ...]] = {
            b.name: tuple(r.key for r in b.registers) for b in self.blocks
        }

        self._values: dict[str, Value] = {}
        self._raw: dict[str, int] = {}
        self._updated: dict[str, datetime] = {}
        self._invalid_streak: dict[str, int] = {}
        self._block_last_read: dict[str, float] = {}
        self._block_fail_streak: dict[str, int] = {}
        #: Last positive reading seen per lifetime counter key (survives
        #: temporary unavailability so a 0.0 on the first poll after a
        #: reconnect is still ignored). Cleared when hardware identity changes.
        self._last_positive_lifetime: dict[str, float] = {}
        self._lifetime_drop_streak: dict[str, int] = {}
        self._lifetime_drops_ignored: dict[str, int] = {}

        self._failures = 0
        self._last_success: datetime | None = None
        self._last_error: str | None = None
        self._identity_seen: dict[str, Value] = {}
        self._last_change: datetime | None = None
        self.last_read: ReadResult | None = None
        #: Profile whose skipped blocks / unsupported keys were last applied.
        self._applied_profile: ModelProfile | None = None

    # -- public helpers ----------------------------------------------------

    @property
    def consecutive_failures(self) -> int:
        return self._failures

    @property
    def profile(self) -> ModelProfile:
        """Model profile from the inverter's device type code (IR 5000).

        For the iHM and AC22 coordinators, or before the code is read, this
        is the cautious "unknown" profile.
        """
        if self.device is not Device.INVERTER:
            return profile_for(None)
        return profile_for(self._raw.get("mb_device_type_code"))

    @callback
    def async_apply_write(self, key: str, raw: int) -> None:
        """Publish a value the controller has just written and verified.

        ``raw`` is the unsigned register value (both words for a U32). The
        value is decoded exactly as a poll would decode it.
        """
        reg = REGISTERS_BY_KEY.get(key)
        if reg is None or reg.device is not self.device:
            return
        words = (
            [raw & 0xFFFF] if reg.count == 1 else [raw & 0xFFFF, (raw >> 16) & 0xFFFF]
        )
        value, decoded_raw = decode_register(reg, words)
        if value is None:
            return
        stamp = dt_util.utcnow()
        self._values[key] = value
        if decoded_raw is not None:
            self._raw[key] = decoded_raw
        self._updated[key] = stamp
        self._invalid_streak.pop(key, None)
        self._last_change = stamp
        if self.data is not None:
            self.async_set_updated_data(self._snapshot())

    @property
    def device_identifier(self) -> tuple[str, str]:
        """Device registry identifier for this coordinator's device."""
        base = self.config_entry.unique_id or self.config_entry.entry_id
        return (DOMAIN, f"{base}_{self.device}")

    def _model_line(self, model: str) -> str:
        """Model as shown on the device page, with the address it is polled on."""
        return f"{model} @ {self.hub.host}"

    @property
    def device_info(self) -> DeviceInfo:
        """DeviceInfo built from whatever identity registers have been read."""
        values = self._values
        if self.device is Device.INVERTER:
            model_reg = REGISTERS_BY_KEY["mb_device_type_code"]
            code = self._raw.get("mb_device_type_code")
            model = model_reg.label(code) if code is not None else None
            if model is not None and model.startswith("Unknown"):
                model = None
            return DeviceInfo(
                identifiers={self.device_identifier},
                name=model or DEVICE_NAME_INVERTER,
                manufacturer=MANUFACTURER,
                model=self._model_line(model or "Hybrid inverter"),
                model_id=f"0x{code:04X}" if code is not None else None,
                serial_number=_as_str(values.get("mb_serial_number"))
                or self.config_entry.unique_id,
                sw_version=_as_str(values.get("mb_inverter_firmware"))
                or _as_str(values.get("mb_arm_version")),
                hw_version=_as_str(values.get("mb_dsp_version")),
            )
        if self.device is Device.AC22:
            code = self._raw.get("ac22_device_type_code")
            return DeviceInfo(
                identifiers={self.device_identifier},
                name=DEVICE_NAME_AC22,
                manufacturer=MANUFACTURER,
                model=self._model_line("AC22E-01"),
                model_id=f"0x{code:04X}"
                if code is not None
                else f"0x{AC22_DEVICE_TYPE_CODE:04X}",
                sw_version=_as_str(values.get("ac22_firmware_version")),
            )
        if self.device is Device.BATTERY:
            unit = self.device_id if self.device_id is not None else self.hub.device_id
            return DeviceInfo(
                identifiers={self.device_identifier},
                name=DEVICE_NAME_BATTERY,
                manufacturer=MANUFACTURER,
                model=self._model_line(f"SBR Battery (unit {unit})"),
            )
        if self.device is Device.BATTERY_2:
            unit = self.device_id if self.device_id is not None else self.hub.device_id
            return DeviceInfo(
                identifiers={self.device_identifier},
                name=DEVICE_NAME_BATTERY_2,
                manufacturer=MANUFACTURER,
                model=self._model_line(f"SBR Battery 2 (unit {unit})"),
            )
        code = self._raw.get("ihm_device_type_code")
        return DeviceInfo(
            identifiers={self.device_identifier},
            name=DEVICE_NAME_IHM,
            manufacturer=MANUFACTURER,
            model=self._model_line("iHomeManager"),
            model_id=f"0x{code:04X}"
            if code is not None
            else f"0x{IHM_DEVICE_TYPE_CODE:04X}",
            sw_version=_as_str(values.get("ihm_software_version")),
            hw_version=format_ihm_protocol_version(
                self._raw.get("ihm_protocol_version")  # type: ignore[arg-type]
            ),
        )

    def diagnostics(self) -> dict[str, Any]:
        """Snapshot for diagnostics."""
        last = self.last_read
        now = time.monotonic()
        return {
            "device": str(self.device),
            # Seconds since each block was last read successfully, with its
            # refresh interval (None = every poll). A block that is much older
            # than its interval is serving stale values.
            "blocks": {
                block.name: {
                    "age_s": round(now - self._block_last_read[block.name], 1)
                    if block.name in self._block_last_read
                    else None,
                    "refresh_interval": block.refresh_interval,
                    "fail_streak": self._block_fail_streak.get(block.name, 0),
                }
                for block in self.blocks
            },
            "update_interval": self.update_interval.total_seconds()
            if self.update_interval
            else None,
            "failure_threshold": self.failure_threshold,
            "consecutive_failures": self._failures,
            "last_success": self._last_success.isoformat()
            if self._last_success
            else None,
            "last_error": self._last_error,
            "block_fail_streak": dict(self._block_fail_streak),
            "invalid_streak": dict(self._invalid_streak),
            "lifetime_drops_ignored": dict(self._lifetime_drops_ignored),
            "last_read": None
            if last is None
            else {
                "blocks_ok": list(last.blocks_ok),
                "blocks_failed": dict(last.blocks_failed),
                "blocks_skipped": list(last.blocks_skipped),
                "unsupported_spans": list(last.unsupported_spans),
                "requests": last.requests,
                "duration": round(last.duration, 3),
            },
            "hub": self.hub.diagnostics(),
        }

    # -- polling -----------------------------------------------------------

    def _due_blocks(self, now: float) -> list[Block]:
        due: list[Block] = []
        skip = self.profile.skip_blocks
        for block in self.blocks:
            if block.name in skip:
                continue
            last = self._block_last_read.get(block.name)
            if (
                last is None
                or block.refresh_interval is None
                or now - last >= block.refresh_interval
            ):
                due.append(block)
        return due

    async def _async_update_data(self) -> SungrowEmsData:
        now = time.monotonic()
        due = self._due_blocks(now)
        try:
            result = await self.hub.async_read_blocks(due, device_id=self.device_id)
        except SungrowModbusError as err:
            return self._handle_failure(err)

        self.last_read = result
        decoded = result.decode([b for b in due if b.name not in result.blocks_skipped])
        stamp = dt_util.utcnow()
        for key in self.profile.unsupported_keys:
            # Documented as unsupported for this model: whatever it returns
            # is not a reading.
            decoded.values.pop(key, None)
            decoded.raw.pop(key, None)
            decoded.invalid.discard(key)
            self._drop_key(key)

        if (
            self.device is Device.IHM
            and "ihm_active_power_limit_ratio" in decoded.invalid
        ):
            ihm_8051 = decoded.raw.get(
                "ihm_active_power_limitation",
                self._raw.get("ihm_active_power_limitation"),
            )
            if ihm_8051 is not None and ihm_8051 != 0xAA:
                # 8052 carries no valid reading while 8051 is off (0x55 or 0
                # on iHM P023); ignore it instead of building an invalid_streak.
                decoded.invalid.discard("ihm_active_power_limit_ratio")
                self._drop_key("ihm_active_power_limit_ratio")

        if self._hardware_identity_changed(decoded.values):
            self._last_positive_lifetime.clear()
            self._lifetime_drop_streak.clear()
        self._filter_lifetime_drops(decoded.values, decoded.raw)

        if any(self._values.get(k) != v for k, v in decoded.values.items()):
            # Shows how often the device itself refreshes what it serves
            # (a successful poll can return the same cached values).
            self._last_change = stamp
        for key, value in decoded.values.items():
            self._values[key] = value
            self._updated[key] = stamp
            self._invalid_streak.pop(key, None)
        self._raw.update(decoded.raw)

        for key in decoded.invalid:
            streak = self._invalid_streak.get(key, 0) + 1
            self._invalid_streak[key] = streak
            if streak >= self.failure_threshold and key in self._values:
                _LOGGER.debug(
                    "%s: %s invalid for %d polls, marking unavailable",
                    self.name,
                    key,
                    streak,
                )
                self._drop_key(key)

        for name in result.blocks_ok:
            self._block_last_read[name] = now
            self._block_fail_streak.pop(name, None)
        for name in (*result.blocks_failed, *result.blocks_skipped):
            streak = self._block_fail_streak.get(name, 0) + 1
            self._block_fail_streak[name] = streak
            if streak == self.failure_threshold:
                _LOGGER.warning(
                    "%s: block %s failed %d polls in a row, its values are now unavailable",
                    self.name,
                    name,
                    streak,
                )
            if streak >= self.failure_threshold:
                for key in self._block_keys.get(name, ()):
                    self._drop_key(key)

        self._apply_profile()

        if self._failures:
            _LOGGER.info(
                "%s: recovered after %d failed polls", self.name, self._failures
            )
        self._failures = 0
        self._last_success = stamp
        self._last_error = (
            "; ".join(f"{k}: {v}" for k, v in result.blocks_failed.items()) or None
        )
        self._async_maybe_update_device_registry()
        return self._snapshot()

    def _hardware_identity_changed(self, new_values: Mapping[str, Value]) -> bool:
        """True if serial number or device type code changed from a known value."""
        if self.device is Device.INVERTER:
            keys: tuple[str, ...] = ("mb_serial_number", "mb_device_type_code")
        elif self.device is Device.IHM:
            keys = ("ihm_device_type_code",)
        elif self.device is Device.AC22:
            keys = ("ac22_device_type_code",)
        else:
            return False
        for key in keys:
            prev = self._values.get(key)
            curr = new_values.get(key)
            if prev is not None and curr is not None and curr != prev:
                return True
        return False

    def _filter_lifetime_drops(
        self, values: dict[str, Value], raw: dict[str, int]
    ) -> None:
        """Reject transient drops/zeros on lifetime total_increasing counters.

        A drop to 0 while a positive lifetime value was previously known is
        always held back on the same device (WiNet-S2 reconnect cache-empty
        glitch). A drop to a smaller positive value is accepted after
        ``_LIFETIME_DROP_CONFIRM_POLLS`` consecutive readings so a genuine
        meter reset without an identity change still recovers.
        """
        for key in list(values):
            if key not in LIFETIME_COUNTER_KEYS:
                continue
            val = values[key]
            if isinstance(val, bool) or not isinstance(val, int | float):
                continue
            num = float(val)
            prev = self._last_positive_lifetime.get(key)
            if prev is None or num >= prev:
                if num > 0:
                    self._last_positive_lifetime[key] = num
                self._lifetime_drop_streak.pop(key, None)
                continue

            if num <= 0:
                count = self._lifetime_drops_ignored.get(key, 0) + 1
                self._lifetime_drops_ignored[key] = count
                if count == 1:
                    _LOGGER.warning(
                        "%s: ignoring transient zero on lifetime counter %s "
                        "(keeping %.1f kWh)",
                        self.name,
                        key,
                        prev,
                    )
                else:
                    _LOGGER.debug(
                        "%s: ignoring transient zero on lifetime counter %s "
                        "(keeping %.1f kWh; ignored %d)",
                        self.name,
                        key,
                        prev,
                        count,
                    )
                values.pop(key, None)
                raw.pop(key, None)
                continue

            streak = self._lifetime_drop_streak.get(key, 0) + 1
            if streak < _LIFETIME_DROP_CONFIRM_POLLS:
                self._lifetime_drop_streak[key] = streak
                self._lifetime_drops_ignored[key] = (
                    self._lifetime_drops_ignored.get(key, 0) + 1
                )
                if streak == 1:
                    _LOGGER.warning(
                        "%s: ignoring transient drop on lifetime counter %s "
                        "(%.1f -> %.1f kWh; %d/%d)",
                        self.name,
                        key,
                        prev,
                        num,
                        streak,
                        _LIFETIME_DROP_CONFIRM_POLLS,
                    )
                values.pop(key, None)
                raw.pop(key, None)
                continue

            _LOGGER.info(
                "%s: accepting sustained reset on lifetime counter %s "
                "(%.1f -> %.1f kWh after %d polls)",
                self.name,
                key,
                prev,
                num,
                streak,
            )
            self._last_positive_lifetime[key] = num
            self._lifetime_drop_streak.pop(key, None)

    def _apply_profile(self) -> None:
        """Forget what the current model profile excludes, once per profile.

        The profile follows IR 5000, so it can change while Home Assistant
        runs (inverter swapped on the same address). Blocks the new model
        skips are no longer read: clear their fail streaks (else they stay in
        ``stale_blocks``) and drop their last values, together with the keys
        the model does not support, so entities show unavailable instead of
        the old inverter's readings.
        """
        profile = self.profile
        previous = self._applied_profile
        if profile == previous:
            return
        self._applied_profile = profile
        for name in profile.skip_blocks:
            self._block_fail_streak.pop(name, None)
            self._block_last_read.pop(name, None)
        for key in profile.excluded_keys(self._block_keys):
            self._invalid_streak.pop(key, None)
            self._drop_key(key)
        if previous is not None:
            _LOGGER.info(
                "%s: model profile changed from %s to %s",
                self.name,
                previous.model,
                profile.model,
            )

    def _handle_failure(self, err: Exception) -> SungrowEmsData:
        self._failures += 1
        self._last_error = str(err)
        if self.data is None or self._failures >= self.failure_threshold:
            raise UpdateFailed(
                f"{self.name}: {self._failures} consecutive failed polls: {err}"
            ) from err
        if self._failures == 1:
            _LOGGER.info(
                "%s: poll failed, keeping last known values (%s)", self.name, err
            )
        else:
            _LOGGER.debug(
                "%s: poll failed %d/%d: %s",
                self.name,
                self._failures,
                self.failure_threshold,
                err,
            )
        return self._snapshot()

    def _drop_key(self, key: str) -> None:
        self._values.pop(key, None)
        self._raw.pop(key, None)
        self._updated.pop(key, None)

    def _snapshot(self) -> SungrowEmsData:
        return SungrowEmsData(
            values=dict(self._values),
            raw=dict(self._raw),
            updated=dict(self._updated),
            last_success=self._last_success,
            consecutive_failures=self._failures,
            last_error=self._last_error,
            stale_blocks=tuple(
                name for name, streak in self._block_fail_streak.items() if streak
            ),
            last_change=self._last_change,
        )

    @callback
    def _async_maybe_update_device_registry(self) -> None:
        """Push model / serial / firmware into the device registry when they change."""
        current = {
            k: self._values[k] for k in _IDENTITY_KEYS[self.device] if k in self._values
        }
        if not current or current == self._identity_seen:
            return
        registry = dr.async_get(self.hass)
        if hasattr(registry, "async_get_device_by_identifier"):
            device = registry.async_get_device_by_identifier(
                self.device_identifier, self.config_entry.entry_id
            )
        else:
            device = registry.async_get_device(identifiers={self.device_identifier})
        if device is None:
            return
        self._identity_seen = current
        info = self.device_info
        registry.async_update_device(
            device.id,
            name=_device_info_field(info, "name"),
            model=_device_info_field(info, "model"),
            model_id=_device_info_field(info, "model_id"),
            serial_number=_device_info_field(info, "serial_number"),
            sw_version=_device_info_field(info, "sw_version"),
            hw_version=_device_info_field(info, "hw_version"),
        )


def _device_info_field(info: DeviceInfo, name: str) -> Any:
    """Read a DeviceInfo field without triggering HA 2026.12 dict-get deprecation."""
    if hasattr(info, name):
        return getattr(info, name)
    return info.get(name)


@dataclass(slots=True)
class SungrowEmsRuntimeData:
    """Everything a config entry owns while loaded (``entry.runtime_data``)."""

    inverter: SungrowEmsCoordinator
    ihm: SungrowEmsCoordinator | None
    ac22: SungrowEmsCoordinator | None = None
    battery: SungrowEmsCoordinator | None = None
    battery_2: SungrowEmsCoordinator | None = None
    hubs: list[SungrowModbusHub] = field(default_factory=list)
    derived: DerivedEngine | None = None
    #: Optional free-energy window tracker (None unless enabled in options).
    free_energy: FreeEnergyTracker | None = None
    #: Optional electricity pricing & cost tracker (None unless enabled in options).
    pricing: PricingTracker | None = None
    #: Optional battery & overnight load planner (None unless enabled in options).
    planner: BatteryPlanner | None = None
    #: Optional PVOutput.org uploader (None unless enabled in the options).
    pvoutput: PVOutputUploader | None = None
    #: Write controller (None unless "Enable control" is on in the options).
    controller: SungrowController | None = None

    @property
    def coordinators(self) -> list[SungrowEmsCoordinator]:
        out: list[SungrowEmsCoordinator] = [self.inverter]
        if self.ihm is not None:
            out.append(self.ihm)
        if self.ac22 is not None:
            out.append(self.ac22)
        if self.battery is not None:
            out.append(self.battery)
        if self.battery_2 is not None:
            out.append(self.battery_2)
        return out

    def coordinator_for(self, device: Device) -> SungrowEmsCoordinator | None:
        if device is Device.INVERTER:
            return self.inverter
        if device is Device.IHM:
            return self.ihm
        if device is Device.BATTERY:
            return self.battery
        if device is Device.BATTERY_2:
            return self.battery_2
        return self.ac22


type SungrowEmsConfigEntry = ConfigEntry[SungrowEmsRuntimeData]


def _as_str(value: Value | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
