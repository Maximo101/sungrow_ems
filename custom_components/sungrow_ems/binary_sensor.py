"""Binary sensors for Sungrow EMS.

* Off-grid (backup) mode: inverter running state 13000 == 0x1000 exactly.
  (The old ``& 4096`` test also matched standby, shutdown, fault and warn
  states 0x1200-0x1900, 0x5500, 0x9100.)
* EV charger fault: iHM charger status 8552 outside the normal codes
  1-6 (1 Idle, 2 Standby, 3 Charging, 4 Paused by charger, 5 Paused by
  vehicle, 6 Charging completed; fault codes seen in the field: 8, 9 and 10).
* Inverter fault: any bit set in the inverter's fault registers (13052-13067,
  13072-13077). Alarm-only registers are reported as attributes.
* AC22E-01 EV charger (optional 3rd device): Car connected (IR 21314 == 1),
  Charging (IR 21317 == 3), Charger enabled (IR 21268 == 1), and Start
  charging on plug-in (HR 21212 == 1).
* Battery full / Battery at reserve (inverter): hysteresis-guarded status
  sensors (2 % deadband) so the device Activity log records when the battery
  reaches full charge or hits its active discharge floor without chattering.
* Connection (one per device): on while the device is being polled
  successfully, off once its entities have gone unavailable. It only changes
  state on a real connect or disconnect, so it adds nothing to the Activity
  log or the database during normal running. Poll counters are in
  *Download diagnostics* and on the (disabled by default) Last successful
  poll sensor.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import SungrowEmsConfigEntry, SungrowEmsCoordinator, SungrowEmsData
from .entity import SungrowEmsEntity, SungrowNamedEntity, make_unique_id
from .free_energy import FREE_ENERGY_ACTIVE_KEY, FreeEnergyTracker
from .registers import (
    FAULT_BITS,
    IHM_CHARGER_STATUS,
    REGISTERS_BY_KEY,
    RUNNING_STATE_OFF_GRID,
    Device,
    active_bits,
)

PARALLEL_UPDATES = 0

#: Registers whose set bits mean the inverter or battery is in fault.
FAULT_KEYS: tuple[str, ...] = (
    "mb_grid_side_fault",
    "mb_system_fault_1",
    "mb_system_fault_2",
    "mb_dc_side_fault",
    "mb_permanent_fault",
    "mb_bdc_side_fault",
    "mb_bdc_side_permanent_fault",
    "mb_battery_fault",
    "mb_bms_protection",
    "mb_bms_fault_1",
    "mb_bms_fault_2",
)
#: Warning-level registers, reported as attributes only.
ALARM_KEYS: tuple[str, ...] = (
    "mb_inverter_alarm",
    "mb_battery_alarm",
    "mb_bms_alarm",
    "mb_bms_alarm_2",
)


@dataclass(frozen=True, kw_only=True)
class SungrowBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Binary sensor computed from one device's snapshot."""

    device: Device
    keys: tuple[str, ...]
    is_on_fn: Callable[[SungrowEmsData], bool | None]
    attrs_fn: Callable[[SungrowEmsData], dict[str, Any]] | None = None
    icon_on: str | None = None
    icon_off: str | None = None


def _off_grid(data: SungrowEmsData) -> bool | None:
    code = data.raw.get("mb_running_state")
    return None if code is None else code == RUNNING_STATE_OFF_GRID


def _off_grid_attrs(data: SungrowEmsData) -> dict[str, Any]:
    code = data.raw.get("mb_running_state")
    if code is None:
        return {}
    return {
        "running_state": REGISTERS_BY_KEY["mb_running_state"].label(code),
        "running_state_code": f"0x{code:04X}",
        "backup_power": data.values.get("mb_backup_total_power"),
    }


def _charger_fault(data: SungrowEmsData) -> bool | None:
    code = data.raw.get("ihm_charger_status")
    return None if code is None else code not in IHM_CHARGER_STATUS


def _charger_attrs(data: SungrowEmsData) -> dict[str, Any]:
    code = data.raw.get("ihm_charger_status")
    if code is None:
        return {}
    return {
        "status": REGISTERS_BY_KEY["ihm_charger_status"].label(code),
        "status_code": code,
        "fault_code": None if code in IHM_CHARGER_STATUS else code,
    }


def _inverter_fault(data: SungrowEmsData) -> bool | None:
    present = [data.raw.get(k) for k in FAULT_KEYS if k in data.raw]
    if not present:
        return None
    return any(present)


def _inverter_fault_attrs(data: SungrowEmsData) -> dict[str, Any]:
    faults = {
        key.removeprefix("mb_"): active_bits(data.raw[key], FAULT_BITS[key])
        for key in FAULT_KEYS
        if data.raw.get(key)
    }
    alarms = {
        key.removeprefix("mb_"): active_bits(data.raw[key], FAULT_BITS[key])
        for key in ALARM_KEYS
        if data.raw.get(key)
    }
    return {"faults": faults, "alarms": alarms}


def _ac22_bool(key: str) -> Callable[[SungrowEmsData], bool | None]:
    def _fn(data: SungrowEmsData) -> bool | None:
        code = data.raw.get(key)
        return None if code is None else code == 1

    return _fn


def _ac22_charging(data: SungrowEmsData) -> bool | None:
    code = data.raw.get("ac22_charging_status")
    return None if code is None else code == 3


BINARY_SENSORS: tuple[SungrowBinarySensorEntityDescription, ...] = (
    SungrowBinarySensorEntityDescription(
        key="off_grid",
        name="Off-grid (backup) mode",
        device=Device.INVERTER,
        keys=("mb_running_state",),
        is_on_fn=_off_grid,
        attrs_fn=_off_grid_attrs,
        icon_on="mdi:transmission-tower-off",
        icon_off="mdi:transmission-tower",
    ),
    SungrowBinarySensorEntityDescription(
        key="inverter_fault",
        name="Inverter fault",
        device=Device.INVERTER,
        device_class=BinarySensorDeviceClass.PROBLEM,
        keys=FAULT_KEYS,
        is_on_fn=_inverter_fault,
        attrs_fn=_inverter_fault_attrs,
    ),
    SungrowBinarySensorEntityDescription(
        key="ev_charger_fault",
        name="EV charger fault",
        device=Device.IHM,
        device_class=BinarySensorDeviceClass.PROBLEM,
        keys=("ihm_charger_status",),
        is_on_fn=_charger_fault,
        attrs_fn=_charger_attrs,
        icon="mdi:ev-station",
    ),
    SungrowBinarySensorEntityDescription(
        key="ac22_car_connected_bs",
        name="Car connected",
        device=Device.AC22,
        device_class=BinarySensorDeviceClass.PLUG,
        keys=("ac22_car_connected",),
        is_on_fn=_ac22_bool("ac22_car_connected"),
        icon_on="mdi:ev-plug-type2",
        icon_off="mdi:ev-plug-type2",
    ),
    SungrowBinarySensorEntityDescription(
        key="ac22_charging_bs",
        name="Charging",
        device=Device.AC22,
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        keys=("ac22_charging_status",),
        is_on_fn=_ac22_charging,
    ),
    SungrowBinarySensorEntityDescription(
        key="ac22_charger_enabled_bs",
        name="Charger enabled",
        device=Device.AC22,
        entity_category=EntityCategory.DIAGNOSTIC,
        keys=("ac22_charger_enabled",),
        is_on_fn=_ac22_bool("ac22_charger_enabled"),
        icon="mdi:ev-station",
    ),
    SungrowBinarySensorEntityDescription(
        key="ac22_start_on_plug_in_bs",
        name="Start charging on plug-in",
        device=Device.AC22,
        entity_category=EntityCategory.DIAGNOSTIC,
        keys=("ac22_start_on_plug_in",),
        is_on_fn=_ac22_bool("ac22_start_on_plug_in"),
        icon="mdi:power-plug",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SungrowEmsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    runtime = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    for description in BINARY_SENSORS:
        coordinator = runtime.coordinator_for(description.device)
        if coordinator is not None:
            entities.append(SungrowBinarySensor(coordinator, description))
    entities.append(SungrowBatteryFullBinarySensor(runtime.inverter))
    entities.append(SungrowBatteryAtReserveBinarySensor(runtime.inverter))
    entities.extend(SungrowConnectionSensor(c) for c in runtime.coordinators)
    if runtime.free_energy is not None:
        entities.append(
            FreeEnergyActiveBinarySensor(
                runtime.ihm or runtime.inverter, runtime.free_energy
            )
        )
    else:
        registry = er.async_get(hass)
        stale = registry.async_get_entity_id(
            "binary_sensor", DOMAIN, make_unique_id(entry, FREE_ENERGY_ACTIVE_KEY)
        )
        if stale is not None:
            registry.async_remove(stale)
    async_add_entities(entities)


class SungrowBinarySensor(SungrowEmsEntity, BinarySensorEntity):
    """Binary sensor driven by a coordinator snapshot."""

    entity_description: SungrowBinarySensorEntityDescription
    _unrecorded_attributes = frozenset({"backup_power"})

    def __init__(
        self,
        coordinator: SungrowEmsCoordinator,
        description: SungrowBinarySensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key, str(description.name))
        self.entity_description = description

    @property
    def available(self) -> bool:
        data = self.coordinator.data
        return (
            super().available
            and data is not None
            and any(key in data.raw for key in self.entity_description.keys)
        )

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        return None if data is None else self.entity_description.is_on_fn(data)

    @property
    def icon(self) -> str | None:
        description = self.entity_description
        if description.icon_on is None:
            return super().icon
        return description.icon_on if self.is_on else description.icon_off

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        data = self.coordinator.data
        if data is None or self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(data) or None


class SungrowConnectionSensor(SungrowEmsEntity, BinarySensorEntity):
    """Whether this device is being polled successfully.

    Off only after ``failure_threshold`` failed polls in a row, the same moment
    the device's other entities go unavailable. Short dropouts, which the
    last-known-good values ride through, do not switch it off.

    Its state and attributes stay the same from one good poll to the next, so
    Home Assistant writes nothing to the Activity log or the recorder until
    the connection actually changes.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SungrowEmsCoordinator) -> None:
        key = f"{coordinator.device}_connection"
        super().__init__(coordinator, key, "Connection")
        self.entity_description = BinarySensorEntityDescription(
            key=key, name="Connection"
        )

    @property
    def available(self) -> bool:
        """Always available: being off is the point of this sensor."""
        return True

    @property
    def is_on(self) -> bool:
        return (
            self.coordinator.last_update_success and self.coordinator.data is not None
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """The error that took the device offline. Empty while connected, so
        a good poll never changes the state."""
        if self.is_on:
            return None
        error = self.coordinator.last_exception
        return {"last_error": str(error) if error is not None else None}


class FreeEnergyActiveBinarySensor(SungrowNamedEntity, BinarySensorEntity):
    """On while local time is inside the configured free-energy window and below cap."""

    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"used_kwh", "remaining_kwh"})

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: FreeEnergyTracker
    ) -> None:
        self._tracker = tracker
        self._attr_unique_id = make_unique_id(
            coordinator.config_entry, FREE_ENERGY_ACTIVE_KEY
        )
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, "Free energy active")

    @property
    def available(self) -> bool:
        return self._tracker.is_ready

    @property
    def is_on(self) -> bool:
        return self._tracker.active

    @property
    def icon(self) -> str:
        return "mdi:flash-auto" if self._tracker.active else "mdi:flash-off"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._tracker.attributes()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._tracker.add_listener(self.async_write_ha_state))


_BATTERY_FULL_ON_PCT = 99.5
_BATTERY_FULL_OFF_PCT = 98.0
_BATTERY_RESERVE_ON_MARGIN_PCT = 0.5
_BATTERY_RESERVE_OFF_MARGIN_PCT = 2.5


class SungrowBatteryFullBinarySensor(SungrowEmsEntity, BinarySensorEntity):
    """On when reported battery SoC reaches full (with 1.5 % hysteresis)."""

    _unrecorded_attributes = frozenset({"soc"})

    def __init__(self, coordinator: SungrowEmsCoordinator) -> None:
        super().__init__(coordinator, "battery_full", "Battery full")
        self.entity_description = BinarySensorEntityDescription(
            key="battery_full", name="Battery full"
        )
        self._state: bool | None = None

    def _soc(self) -> float | None:
        data = self.coordinator.data
        if data is None:
            return None
        val = data.values.get("mb_battery_soc")
        if val is None or isinstance(val, bool):
            return None
        return float(val)

    def _evaluate(self) -> bool | None:
        soc = self._soc()
        if soc is None:
            return None
        if self._state is True:
            self._state = soc > _BATTERY_FULL_OFF_PCT
        elif self._state is False:
            self._state = soc >= _BATTERY_FULL_ON_PCT
        else:
            self._state = soc >= _BATTERY_FULL_ON_PCT
        return self._state

    @callback
    def _handle_coordinator_update(self) -> None:
        self._evaluate()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return super().available and self._soc() is not None

    @property
    def is_on(self) -> bool | None:
        if self._state is None:
            return self._evaluate()
        return self._state

    @property
    def icon(self) -> str:
        return "mdi:battery-check" if self.is_on else "mdi:battery-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        soc = self._soc()
        if soc is None:
            return None
        return {"soc": round(soc, 1), "threshold_pct": _BATTERY_FULL_ON_PCT}


class SungrowBatteryAtReserveBinarySensor(SungrowEmsEntity, BinarySensorEntity):
    """On when reported battery SoC reaches the active discharge floor (with 2 % hysteresis)."""

    _unrecorded_attributes = frozenset({"soc"})

    def __init__(self, coordinator: SungrowEmsCoordinator) -> None:
        super().__init__(coordinator, "battery_at_reserve", "Battery at reserve")
        self.entity_description = BinarySensorEntityDescription(
            key="battery_at_reserve", name="Battery at reserve"
        )
        self._state: bool | None = None

    def _soc_and_floor(self) -> tuple[float | None, float]:
        data = self.coordinator.data
        if data is None:
            return None, 0.0
        val = data.values.get("mb_battery_soc")
        if val is None or isinstance(val, bool):
            return None, 0.0
        soc = float(val)
        off_grid = data.raw.get("mb_running_state") == RUNNING_STATE_OFF_GRID
        reserve_raw = data.values.get("mb_backup_reserve_soc")
        floor = 0.0
        if (
            not off_grid
            and reserve_raw is not None
            and not isinstance(reserve_raw, bool)
        ):
            floor = min(max(float(reserve_raw), 0.0), 100.0)
        return soc, floor

    def _evaluate(self) -> bool | None:
        soc, floor = self._soc_and_floor()
        if soc is None:
            return None
        on_threshold = floor + _BATTERY_RESERVE_ON_MARGIN_PCT
        off_threshold = floor + _BATTERY_RESERVE_OFF_MARGIN_PCT
        if self._state is True:
            self._state = soc < off_threshold
        elif self._state is False:
            self._state = soc <= on_threshold
        else:
            self._state = soc <= on_threshold
        return self._state

    @callback
    def _handle_coordinator_update(self) -> None:
        self._evaluate()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        soc, _ = self._soc_and_floor()
        return super().available and soc is not None

    @property
    def is_on(self) -> bool | None:
        if self._state is None:
            return self._evaluate()
        return self._state

    @property
    def icon(self) -> str:
        return "mdi:battery-alert-variant-outline" if self.is_on else "mdi:battery-high"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        soc, floor = self._soc_and_floor()
        if soc is None:
            return None
        return {
            "soc": round(soc, 1),
            "floor_soc": round(floor, 1),
            "floor_source": "backup_reserve" if floor > 0 else "min_soc",
        }
