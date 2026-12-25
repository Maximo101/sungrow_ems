"""Number entities (control, opt-in): Backup reserve and AC22 charge current.

Only created when "Enable control" is on in the options. Every change goes
through the controller's SafeWriter (bounds, delta, cooldown, daily budget,
read-back).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfElectricCurrent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .controller import SungrowController
from .coordinator import SungrowEmsConfigEntry, SungrowEmsCoordinator
from .entity import SungrowEmsEntity

PARALLEL_UPDATES = 1
#: The AC22 setpoint is a holding register behind the WiNet-S: read it
#: rarely ([INV] 1.2 rule 6).
SCAN_INTERVAL = timedelta(seconds=300)

BACKUP_RESERVE_KEY = "backup_reserve_soc_control"
EXPORT_LIMIT_RATIO_KEY = "export_limit_ratio_control"
AC22_CURRENT_KEY = "ac22_charge_current_control"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SungrowEmsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    controller = entry.runtime_data.controller
    if controller is None:
        return
    runtime = entry.runtime_data
    entities: list[NumberEntity] = [
        BackupReserveNumber(runtime.inverter, controller),
        ExportLimitRatioNumber(runtime.ihm or runtime.inverter, controller),
    ]
    if controller.has_ac22:
        host = runtime.ac22 or runtime.ihm or runtime.inverter
        entities.append(Ac22CurrentNumber(host, controller))
    async_add_entities(entities)


class BackupReserveNumber(SungrowEmsEntity, NumberEntity):
    """Backup reserve SoC (inverter HR 13100), Min SoC .. 100 %."""

    _attr_icon = "mdi:battery-lock"
    _attr_mode = NumberMode.BOX
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: SungrowEmsCoordinator, controller: SungrowController
    ) -> None:
        super().__init__(coordinator, BACKUP_RESERVE_KEY, "Backup reserve")
        self._controller = controller

    @property
    def native_min_value(self) -> float:
        return self._controller.reserve_bounds()[0]

    @property
    def native_max_value(self) -> float:
        return 100.0

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        return data.get_float("mb_backup_reserve_soc") if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"min_soc": self._controller.value("mb_min_soc")}

    async def async_set_native_value(self, value: float) -> None:
        await self._controller.async_set_backup_reserve(value)


class ExportLimitRatioNumber(SungrowEmsEntity, NumberEntity):
    """Feed-in limitation ratio (iHM HR 8031 or inverter HR 13088, 0..100 %)."""

    _attr_icon = "mdi:transmission-tower-export"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0.0
    _attr_native_max_value = 100.0
    _attr_native_step = 0.5
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: SungrowEmsCoordinator, controller: SungrowController
    ) -> None:
        super().__init__(coordinator, EXPORT_LIMIT_RATIO_KEY, "Export limit ratio")
        self._controller = controller
        self._read_key = (
            "ihm_feed_in_limitation_ratio"
            if controller.has_ihm
            else "mb_feed_in_limitation_ratio"
        )
        self._write_key = (
            "ihm_feed_in_limitation_ratio"
            if controller.has_ihm
            else "inverter_feed_in_limitation_ratio"
        )

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        return data.get_float(self._read_key) if data else None

    async def async_set_native_value(self, value: float) -> None:
        await self._controller.async_write(
            self._write_key, round(value, 1), bounds=(0.0, 100.0)
        )


class Ac22CurrentNumber(SungrowEmsEntity, NumberEntity):
    """AC22 output current setpoint (HR 21203 x0.1 A, direct TLS or behind WiNet-S).

    Unverified register (community map): only writable with "Allow
    unverified writes". Uses the direct AC22 coordinator when configured,
    otherwise polled directly every 5 minutes via ``ac22_unit``.
    """

    _attr_icon = "mdi:ev-station"
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.1
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
    _attr_entity_category = EntityCategory.CONFIG
    _unrecorded_attributes = frozenset({"approx_power_w"})

    def __init__(
        self, coordinator: SungrowEmsCoordinator, controller: SungrowController
    ) -> None:
        super().__init__(coordinator, AC22_CURRENT_KEY, "EV charge current")
        self._controller = controller
        self._attr_should_poll = not controller.has_direct_ac22
        self._setpoint: float | None = None
        self._rated: float | None = None

    def _current_setpoint(self) -> float | None:
        if self._controller.has_direct_ac22:
            data = self.coordinator.data
            if data is not None:
                val = data.get_float("ac22_charging_current_setpoint")
                if val is not None:
                    return val
        return self._setpoint

    def _current_rated(self) -> float | None:
        if self._controller.has_direct_ac22:
            data = self.coordinator.data
            if data is not None:
                val = data.get_float("ac22_max_charging_current")
                if val is not None and val > 0:
                    return val
        return self._rated

    @property
    def available(self) -> bool:
        return self._current_setpoint() is not None

    @property
    def native_min_value(self) -> float:
        return 6.0

    @property
    def native_max_value(self) -> float:
        return self._current_rated() or 32.0

    @property
    def native_value(self) -> float | None:
        return self._current_setpoint()

    def _phase_voltage(self) -> float:
        for key in ("ac22_phase_a_voltage", "mb_phase_a_voltage"):
            val = self._controller.value(key)
            if val is not None and 90.0 <= val <= 300.0:
                return val
        ihm_v = self._controller.value("ihm_meter_voltage_a")
        if ihm_v is not None and 90.0 <= ihm_v <= 300.0:
            return ihm_v
        return 230.0

    def _phase_count(self) -> int:
        ac22 = self._controller.runtime.ac22
        if ac22 is not None and ac22.data is not None:
            raw_mode = ac22.data.raw.get("ac22_phase_mode")
            if raw_mode in (1, 3):
                return int(raw_mode)
        return 3 if self._controller.runtime.inverter.profile.three_phase else 1

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        setpoint = self._current_setpoint()
        voltage = self._phase_voltage()
        phases = self._phase_count()
        unit = (
            self._controller.runtime.ac22.hub.device_id
            if self._controller.runtime.ac22 is not None
            else self._controller.ac22_unit
        )
        return {
            "rated_current": self._current_rated(),
            "unit_id": unit,
            "phases": phases,
            "approx_power_w": round(setpoint * voltage * phases)
            if setpoint is not None
            else None,
            "verified": False,
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if not self._controller.has_direct_ac22:
            self.async_schedule_update_ha_state(force_refresh=True)

    async def async_update(self) -> None:
        setpoint, rated = await self._controller.async_read_ac22()
        self._setpoint = setpoint
        if rated:
            self._rated = rated

    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        await self._controller.async_write(
            "ac22_charge_current",
            round(value, 1),
            bounds=(6.0, self._current_rated()),
        )
        self._setpoint = round(value, 1)
        self.async_write_ha_state()
