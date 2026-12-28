"""Number entities (control, opt-in): Backup reserve.

Only created when "Enable control" is on in the options. Every change goes
through the controller's SafeWriter (bounds, delta, cooldown, daily budget,
read-back).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .controller import SungrowController
from .coordinator import SungrowEmsConfigEntry, SungrowEmsCoordinator
from .entity import SungrowEmsEntity

PARALLEL_UPDATES = 1

BACKUP_RESERVE_KEY = "backup_reserve_soc_control"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SungrowEmsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    controller = entry.runtime_data.controller
    if controller is None:
        return
    runtime = entry.runtime_data
    async_add_entities([BackupReserveNumber(runtime.inverter, controller)])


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
