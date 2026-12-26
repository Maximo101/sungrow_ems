"""Config entry lifecycle, coordinators and entities inside Home Assistant."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sungrow_ems.const import (
    CONF_FAILURE_THRESHOLD,
    CONF_IHM_ENABLED,
    DOMAIN,
)
from custom_components.sungrow_ems.entity import make_unique_id

from .conftest import ENTRY_DATA, SERIAL, FakeDevice

INV = "sensor.sungrow_ems_inverter_"
IHM = "sensor.sungrow_ems_ihomemanager_"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _poll(hass: HomeAssistant, seconds: float = 11) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


async def test_setup_creates_all_entities_and_two_devices(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == 238
    assert {e.domain for e in entities} == {"sensor", "binary_sensor"}
    assert all(e.unique_id.endswith("_ems") for e in entities)

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert {d.name for d in devices} == {"SH10RS", "iHM"}
    inverter_device = next(d for d in devices if d.name == "SH10RS")
    assert inverter_device.model == "SH10RS @ inverter.test"
    ihm_device = next(d for d in devices if d.name == "iHM")
    assert ihm_device.model == "iHomeManager @ ihm.test"
    assert inverter_device.serial_number == SERIAL
    assert inverter_device.manufacturer == "Sungrow"


async def test_states_are_decoded(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    assert hass.states.get(f"{INV}battery_soc").state == "65.5"
    assert hass.states.get(f"{INV}pv_dc_power").state == "4200"
    assert hass.states.get(f"{IHM}grid_import_energy").state == "12345.6"
    model = hass.states.get(f"{IHM}model")  # register 8000, fixed 0x072A
    assert model.state == "iHomeManager"
    assert model.attributes["code_hex"] == "0x072A"
    assert (
        hass.states.get("binary_sensor.sungrow_ems_inverter_inverter_fault").state
        == STATE_OFF
    )
    assert (
        hass.states.get("binary_sensor.sungrow_ems_ihomemanager_ev_charger_fault").state
        == STATE_OFF
    )


async def test_binary_sensors_follow_the_registers(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    inverter: FakeDevice,
    ihm: FakeDevice,
) -> None:
    await _setup(hass, entry)
    inverter.set("mb_running_state", 0x1000)
    inverter.set("mb_grid_side_fault", 1)
    ihm.set("ihm_charger_status", 9)
    await _poll(hass)
    for entity_id in (
        "binary_sensor.sungrow_ems_inverter_off_grid_backup_mode",
        "binary_sensor.sungrow_ems_inverter_inverter_fault",
        "binary_sensor.sungrow_ems_ihomemanager_ev_charger_fault",
    ):
        assert hass.states.get(entity_id).state == STATE_ON, entity_id

    # Codes 4 and 5 (paused by charger / vehicle) are normal states, not faults.
    for code, label in ((4, "Paused by charger"), (5, "Paused by vehicle")):
        ihm.set("ihm_charger_status", code)
        await _poll(hass)
        assert (
            hass.states.get("sensor.sungrow_ems_ihomemanager_ev_charger_status").state
            == label
        )
        assert (
            hass.states.get(
                "binary_sensor.sungrow_ems_ihomemanager_ev_charger_fault"
            ).state
            == STATE_OFF
        )


async def test_battery_sensors(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    inverter.set("mb_battery_power", -3000)  # charging at 3 kW
    inverter.set("mb_power_flow_status", 0b0011)
    inverter.set("mb_min_soc", 50)  # 5.0 %
    inverter.set("mb_max_soc", 1000)  # 100.0 %
    inverter.set("mb_backup_reserve_soc", 6)
    await _setup(hass, entry)
    assert hass.states.get(f"{INV}battery_status").state == "Charging"
    usable = hass.states.get(f"{INV}battery_usable_energy")
    assert usable.state == "21.71"
    assert usable.attributes["usable_capacity_kwh"] == 36.48
    assert usable.attributes["discharge_floor"] == "backup_reserve"
    to_full = hass.states.get(f"{INV}time_until_fully_charged")
    assert to_full.state == "252"  # 4h 12m as duration in minutes
    assert to_full.attributes["unit_of_measurement"] == "min"
    assert to_full.attributes["minutes"] == 252
    assert to_full.attributes["formatted"] == "4h 12m"
    assert to_full.attributes["finishes_at"] is not None
    # Not discharging: the estimate is unknown, not unavailable.
    assert hass.states.get(f"{INV}time_until_fully_discharged").state == STATE_UNKNOWN

    inverter.set("mb_battery_power", 2000)
    inverter.set("mb_power_flow_status", 0b1100)
    await _poll(hass)
    assert hass.states.get(f"{INV}battery_status").state == "Discharging"
    assert hass.states.get(f"{INV}time_until_fully_charged").state == STATE_UNKNOWN
    to_empty = hass.states.get(f"{INV}time_until_fully_discharged")
    assert to_empty.state == "651"
    assert to_empty.attributes["formatted"] == "10h 51m"

    # Off grid, the backup reserve becomes usable.
    inverter.set("mb_running_state", 0x1000)
    await _poll(hass)
    usable = hass.states.get(f"{INV}battery_usable_energy")
    assert usable.state == "23.89"
    assert usable.attributes["discharge_floor"] == "min_soc"


async def test_battery_stored_energy_entity_is_removed(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        make_unique_id(entry, "battery_stored_energy"),
        config_entry=entry,
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old.entity_id) is None
    assert registry.async_get(f"{INV}battery_usable_energy") is not None


async def test_control_off_never_writes(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    inverter: FakeDevice,
    ihm: FakeDevice,
) -> None:
    """Default install: read-only. No control entities, control actions refuse."""
    await _setup(hass, entry)
    await _poll(hass)
    await _poll(hass)
    allowed = {"read_input_registers", "read_holding_registers"}
    assert inverter.functions() <= allowed
    assert ihm.functions() <= allowed
    assert entry.runtime_data.controller is None
    assert hass.states.async_entity_ids("number") == []
    assert hass.states.async_entity_ids("select") == []
    assert set(hass.services.async_services().get(DOMAIN, {})) == {
        "pvoutput_push_now",
        "set_backup_reserve",
        "set_export_limit",
        "force_charge_start",
        "force_charge_cancel",
        "force_charge_set_power",
        "force_discharge_start",
        "force_discharge_cancel",
        "planner_reset_profile",
    }
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_backup_reserve", {"percent": 10}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "force_charge_start", {"target_soc": 80}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "force_charge_set_power", {"power_kw": 5.0}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "force_discharge_start", {"target_soc": 40}, blocking=True
        )
    assert inverter.functions() <= allowed
    assert ihm.functions() <= allowed


async def test_ihm_settings_are_not_read_every_poll(
    hass: HomeAssistant, entry: MockConfigEntry, ihm: FakeDevice
) -> None:
    await _setup(hass, entry)
    assert len(ihm.addresses("read_holding_registers")) == 1  # first poll
    ihm.calls.clear()
    await _poll(hass)
    assert ihm.addresses("read_holding_registers") == []
    assert len(ihm.calls) == 2  # ihm_system + ihm_meter_charger
    # The cadence runs on the monotonic clock: age the block by a minute.
    entry.runtime_data.ihm._block_last_read["ihm_settings"] -= 61
    await _poll(hass)
    assert len(ihm.addresses("read_holding_registers")) == 1


async def test_unload_closes_both_sockets(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    inverter: FakeDevice,
    ihm: FakeDevice,
) -> None:
    await _setup(hass, entry)
    assert (inverter.open_sockets, ihm.open_sockets) == (1, 1)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert (inverter.open_sockets, ihm.open_sockets) == (0, 0)
    calls = len(inverter.calls)
    await _poll(hass)
    assert len(inverter.calls) == calls  # polling stopped


async def test_both_offline_retries_setup_and_leaks_nothing(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    inverter: FakeDevice,
    ihm: FakeDevice,
) -> None:
    inverter.offline = True
    ihm.offline = True
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert (inverter.open_sockets, ihm.open_sockets) == (0, 0)


async def test_inverter_offline_with_ihm_online_loads_and_recovers(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    inverter: FakeDevice,
    ihm: FakeDevice,
) -> None:
    """When the inverter is offline at startup, iHM still loads and inverter recovers later."""
    inverter.offline = True
    inverter.set("mb_device_type_code", 0xE26)  # SH20T (three-phase)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(f"{IHM}grid_import_energy").state == "12345.6"
    assert hass.states.get(f"{INV}battery_soc").state == STATE_UNAVAILABLE
    assert not entry.data.get("three_phase_entities_enabled")

    # Inverter comes back online: values appear and 3-phase entities enable once.
    inverter.offline = False
    entry.runtime_data.inverter.hub._next_connect_at = 0.0
    await entry.runtime_data.inverter.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(f"{INV}battery_soc").state == "65.5"
    assert entry.data.get("three_phase_entities_enabled") is True


async def test_ihm_offline_does_not_block_the_inverter(
    hass: HomeAssistant, entry: MockConfigEntry, ihm: FakeDevice
) -> None:
    ihm.offline = True
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(f"{INV}battery_soc").state == "65.5"
    assert hass.states.get(f"{IHM}grid_import_energy").state == STATE_UNAVAILABLE


async def test_without_ihm_only_inverter_entities_exist(
    hass: HomeAssistant, inverter: FakeDevice, ihm: FakeDevice
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"inverter_host": "inverter.test", CONF_IHM_ENABLED: False},
        unique_id=SERIAL,
        version=1,
        minor_version=2,
    )
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert ihm.connects == 0
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert [d.name for d in devices] == ["SH10RS"]


async def test_last_known_good_until_failure_threshold(
    hass: HomeAssistant, inverter: FakeDevice
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"inverter_host": "inverter.test", CONF_IHM_ENABLED: False},
        options={CONF_FAILURE_THRESHOLD: 3, "retries": 0},
        unique_id=SERIAL,
        version=1,
        minor_version=2,
    )
    await _setup(hass, entry)
    entity_id = f"{INV}battery_soc"
    inverter.timeout_from = 0

    for _ in range(2):
        await _poll(hass, 70)
        assert hass.states.get(entity_id).state == "65.5"  # held
    await _poll(hass, 70)
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    inverter.timeout_from = None
    inverter.set("mb_battery_soc", 700)
    await _poll(hass, 70)
    assert hass.states.get(entity_id).state == "70.0"


async def test_sentinel_keeps_previous_value(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    await _setup(hass, entry)
    inverter.set("mb_battery_soc", 0xFFFF)
    await _poll(hass)
    assert hass.states.get(f"{INV}battery_soc").state == "65.5"


async def test_poll_status_sensor_is_disabled_by_default(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    registry = er.async_get(hass)
    for prefix in (INV, IHM):
        entity = registry.async_get(f"{prefix}last_successful_poll")
        assert (
            entity is not None
            and entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        )
        assert hass.states.get(f"{prefix}last_successful_poll") is None


async def test_connection_sensor_is_quiet_until_the_device_drops(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    await _setup(hass, entry)
    entity_id = "binary_sensor.sungrow_ems_inverter_connection"
    first = hass.states.get(entity_id)
    assert first.state == STATE_ON
    assert first.attributes["device_class"] == "connectivity"
    assert "last_error" not in first.attributes
    ihm_state = hass.states.get("binary_sensor.sungrow_ems_ihomemanager_connection")
    assert ihm_state.name == "iHM Connection"

    # Good polls with changing values: no new state, so nothing is logged.
    for power in (1000, 2000, 3000):
        inverter.set("mb_total_dc_power", power)
        await _poll(hass)
    assert hass.states.get(f"{INV}pv_dc_power").state == "3000"
    assert hass.states.get(entity_id).last_updated == first.last_updated


async def test_connection_sensor_goes_off_with_the_device(
    hass: HomeAssistant, inverter: FakeDevice
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"inverter_host": "inverter.test", CONF_IHM_ENABLED: False},
        options={CONF_FAILURE_THRESHOLD: 3, "retries": 0},
        unique_id=SERIAL,
        version=1,
        minor_version=2,
    )
    await _setup(hass, entry)
    entity_id = "binary_sensor.sungrow_ems_inverter_connection"
    inverter.timeout_from = 0

    for _ in range(2):
        await _poll(hass, 70)
        assert hass.states.get(entity_id).state == STATE_ON  # riding it out
    await _poll(hass, 70)
    state = hass.states.get(entity_id)
    assert state.state == STATE_OFF
    assert state.attributes["last_error"]
    assert hass.states.get(f"{INV}battery_soc").state == STATE_UNAVAILABLE

    inverter.timeout_from = None
    await _poll(hass, 70)
    assert hass.states.get(entity_id).state == STATE_ON
    assert "last_error" not in hass.states.get(entity_id).attributes


async def test_device_names_and_entity_ids(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Devices are "SH10RS" / "iHM"; entity IDs keep the sungrow_ems_ prefixes."""
    await _setup(hass, entry)
    device_registry = dr.async_get(hass)
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    by_device: dict[str, list[er.RegistryEntry]] = {}
    for entity in entities:
        by_device.setdefault(
            device_registry.async_get(entity.device_id).name, []
        ).append(entity)
    assert len(by_device["iHM"]) > 50
    assert all(
        e.entity_id.split(".", 1)[1].startswith("sungrow_ems_ihomemanager_")
        for e in by_device["iHM"]
    )
    assert all(
        e.entity_id.split(".", 1)[1].startswith("sungrow_ems_inverter_")
        for e in by_device["SH10RS"]
    )
    assert not any("iHM" in (e.original_name or "") for e in entities)

    assert hass.states.get(f"{IHM}battery_soc").name == "iHM Battery SoC"
    assert hass.states.get(f"{INV}battery_soc").name == "SH10RS Battery SoC"
    assert hass.states.get("binary_sensor.sungrow_ems_ihomemanager_connection")
    assert hass.states.get(f"{IHM}grid_import_safe") is not None


async def test_existing_entity_ids_are_kept(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """An entity registered under another ID keeps it after the device rename."""
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        make_unique_id(entry, "mb_battery_soc"),
        suggested_object_id="my_custom_battery_soc",
        config_entry=entry,
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.my_custom_battery_soc")
    assert state is not None
    assert state.name == "SH10RS Battery SoC"
    assert hass.states.get(f"{INV}battery_soc") is None


_METER_KEYS_ON_BEFORE = (
    "mb_total_export_from_pv",
    "mb_daily_direct_consumption",
    "mb_total_direct_consumption",
)


async def test_meter_registers_disabled_by_default_behind_ihm(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    registry = er.async_get(hass)
    for key in (*_METER_KEYS_ON_BEFORE, "mb_daily_export_energy"):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, make_unique_id(entry, key)
        )
        assert entity_id is not None
        assert (
            registry.async_get(entity_id).disabled_by
            is er.RegistryEntryDisabler.INTEGRATION
        )
    # Everything else from the inverter stays as it was.
    pv = registry.async_get_entity_id(
        "sensor", DOMAIN, make_unique_id(entry, "mb_daily_pv_generation")
    )
    assert registry.async_get(pv).disabled_by is None


async def test_meter_registers_stay_enabled_without_ihm(
    hass: HomeAssistant, inverter: FakeDevice
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"inverter_host": "inverter.test", CONF_IHM_ENABLED: False},
        unique_id=SERIAL,
        version=1,
        minor_version=3,
    )
    await _setup(hass, entry)
    registry = er.async_get(hass)
    for key in _METER_KEYS_ON_BEFORE:
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, make_unique_id(entry, key)
        )
        assert registry.async_get(entity_id).disabled_by is None


async def test_migration_1_3_disables_meter_registers_once(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Existing installs: the three that were on by default are switched off;
    a meter register the user had turned on themselves is left alone."""
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key in (*_METER_KEYS_ON_BEFORE, "mb_load_power"):
        registry.async_get_or_create(
            "sensor", DOMAIN, make_unique_id(entry, key), config_entry=entry
        )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.minor_version == 5
    for key in _METER_KEYS_ON_BEFORE:
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, make_unique_id(entry, key)
        )
        assert (
            registry.async_get(entity_id).disabled_by
            is er.RegistryEntryDisabler.INTEGRATION
        )
    load = registry.async_get_entity_id(
        "sensor", DOMAIN, make_unique_id(entry, "mb_load_power")
    )
    assert registry.async_get(load).disabled_by is None


async def test_daily_battery_charge_from_grid_never_goes_down(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    """13040 and 13012 tick at different moments: no 0.1 kWh flicker."""
    inverter.set("mb_daily_battery_charge", 186)  # 18.6 kWh
    inverter.set("mb_daily_battery_charge_from_pv", 146)  # 14.6 kWh
    await _setup(hass, entry)
    engine = entry.runtime_data.derived
    assert engine.values["daily_battery_charge_from_grid"] == 4.0
    inverter.set("mb_daily_battery_charge_from_pv", 147)  # 13012 ticked first
    await entry.runtime_data.inverter.async_refresh()
    await hass.async_block_till_done()
    assert engine.values["daily_battery_charge_from_grid"] == 4.0
    inverter.set("mb_daily_battery_charge", 188)
    await entry.runtime_data.inverter.async_refresh()
    await hass.async_block_till_done()
    assert engine.values["daily_battery_charge_from_grid"] == 4.1


async def test_migration_1_4_retires_discharge_efficiency(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data=dict(ENTRY_DATA),
        options={"discharge_efficiency": 0.85, "inverter_scan_interval": 15},
        unique_id=SERIAL,
        version=1,
        minor_version=3,
    )
    await _setup(hass, entry)
    assert entry.minor_version == 5
    assert "discharge_efficiency" not in entry.options
    assert entry.options["inverter_scan_interval"] == 15


async def test_migration_1_5_disables_last_poll_once(
    hass: HomeAssistant,
) -> None:
    """Existing 1.4 installs have Last successful poll disabled once; re-enabling sticks."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data=dict(ENTRY_DATA),
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key in ("inverter_last_poll", "ihm_last_poll"):
        registry.async_get_or_create(
            "sensor", DOMAIN, make_unique_id(entry, key), config_entry=entry
        )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.minor_version == 5
    for key in ("inverter_last_poll", "ihm_last_poll"):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, make_unique_id(entry, key)
        )
        assert (
            registry.async_get(entity_id).disabled_by
            is er.RegistryEntryDisabler.INTEGRATION
        )


async def test_battery_full_and_reserve_binary_sensors_hysteresis(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    """Battery full and Battery at reserve track thresholds with hysteresis."""
    full_id = "binary_sensor.sungrow_ems_inverter_battery_full"
    reserve_id = "binary_sensor.sungrow_ems_inverter_battery_at_reserve"
    inverter.set("mb_backup_reserve_soc", 6)
    inverter.set("mb_battery_soc", 655)  # 65.5 %
    await _setup(hass, entry)
    assert hass.states.get(full_id).state == STATE_OFF
    assert hass.states.get(reserve_id).state == STATE_OFF

    # Reach full (>= 99.5 %), stay on at 98.5 % (deadband), turn off at 98.0 %.
    inverter.set("mb_battery_soc", 996)
    await _poll(hass)
    assert hass.states.get(full_id).state == STATE_ON
    inverter.set("mb_battery_soc", 985)
    await _poll(hass)
    assert hass.states.get(full_id).state == STATE_ON
    inverter.set("mb_battery_soc", 980)
    await _poll(hass)
    assert hass.states.get(full_id).state == STATE_OFF

    # Reach reserve floor (6 % + 0.5 % = 6.5 %), stay on at 7.5 %, clear at 8.5 %.
    inverter.set("mb_battery_soc", 64)  # 6.4 %
    await _poll(hass)
    assert hass.states.get(reserve_id).state == STATE_ON
    assert hass.states.get(reserve_id).attributes["floor_source"] == "backup_reserve"
    inverter.set("mb_battery_soc", 75)  # 7.5 %
    await _poll(hass)
    assert hass.states.get(reserve_id).state == STATE_ON
    inverter.set("mb_battery_soc", 85)  # 8.5 %
    await _poll(hass)
    assert hass.states.get(reserve_id).state == STATE_OFF

    # Off-grid releases backup reserve (floor drops to 0 %): 6.4 % is no longer at reserve.
    inverter.set("mb_running_state", 0x1000)
    inverter.set("mb_battery_soc", 64)
    await _poll(hass)
    assert hass.states.get(reserve_id).state == STATE_OFF
    assert hass.states.get(reserve_id).attributes["floor_source"] == "min_soc"


async def test_derived_engine_does_not_double_feed_spike_filter(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    inverter: FakeDevice,
    ihm: FakeDevice,
) -> None:
    """Inverter polls must not re-feed a single corrupt iHM reading into SpikeFilter."""
    await _setup(hass, entry)
    engine = entry.runtime_data.derived
    assert engine.import_safe.value == 12345.6

    # One corrupt jump on iHM (+1000 kWh > max_jump 50).
    ihm.set("ihm_grid_import_energy", 133456)
    await entry.runtime_data.ihm.async_refresh()
    await hass.async_block_till_done()
    assert engine.import_safe.value == 12345.6
    assert engine.import_safe.rejected == 1

    # Multiple inverter polls must NOT re-feed the stale iHM reading or re-baseline.
    for _ in range(5):
        await entry.runtime_data.inverter.async_refresh()
        await hass.async_block_till_done()
    assert engine.import_safe.value == 12345.6
    assert engine.import_safe.rejected == 1
    assert engine.import_safe.rebaselines == 0


async def test_ihm_8052_invalid_ignored_when_8051_disabled(
    hass: HomeAssistant, entry: MockConfigEntry, ihm: FakeDevice
) -> None:
    """8052 out-of-range readings do not build an invalid_streak while 8051 is off (0x55 or 0)."""
    ihm.set("ihm_active_power_limitation", 0)
    ihm.set("ihm_active_power_limit_ratio", 0xFFFF)
    await _setup(hass, entry)
    coord = entry.runtime_data.ihm
    assert coord is not None
    assert "ihm_active_power_limit_ratio" not in coord._invalid_streak


async def test_inverter_firmware_13250_and_forced_charge_windows(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    """13250 populates device sw_version; 33208-33219 populate forced-charge window sensors."""
    inverter.set("mb_inverter_firmware", "PEARL-H_B000.V000.P068")
    inverter.set("mb_forced_charge_enable", 0xAA)
    inverter.set("mb_forced_charge_days", 1)
    inverter.set("mb_forced_charge_1_start_hour", 11)
    inverter.set("mb_forced_charge_1_start_minute", 0)
    inverter.set("mb_forced_charge_1_end_hour", 14)
    inverter.set("mb_forced_charge_1_end_minute", 0)
    inverter.set("mb_forced_charge_1_target_soc", 100)
    await _setup(hass, entry)

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    inv_dev = next(d for d in devices if d.name == "SH10RS")
    assert inv_dev.sw_version == "PEARL-H_B000.V000.P068"
    assert hass.states.get(f"{INV}forced_charge_schedule").state == "Enabled"
    assert hass.states.get(f"{INV}forced_charge_days").state == "Every day"
    assert (
        hass.states.get(f"{INV}forced_charge_window_1").state
        == "11:00\u201314:00 \u2192 100 %"
    )
    assert hass.states.get(f"{INV}forced_charge_window_2").state == "Not set"


async def test_device_registry_lookup_uses_two_arg_by_identifier_when_present(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    """HA 2026.10+ DeviceRegistry.async_get_device_by_identifier(identifier, config_entry_id)."""
    await _setup(hass, entry)
    dev_reg = dr.async_get(hass)
    calls: list[tuple[tuple[str, str], str]] = []
    orig_by_id = getattr(dev_reg, "async_get_device_by_identifier", None)

    def _lookup(
        identifier: tuple[str, str], config_entry_id: str
    ) -> dr.DeviceEntry | None:
        if orig_by_id is not None:
            return orig_by_id(identifier, config_entry_id)
        return dev_reg.async_get_device(identifiers={identifier})

    def _by_identifier(
        identifier: tuple[str, str], config_entry_id: str
    ) -> dr.DeviceEntry | None:
        calls.append((identifier, config_entry_id))
        return _lookup(identifier, config_entry_id)

    with patch.object(
        dev_reg, "async_get_device_by_identifier", _by_identifier, create=True
    ):
        inverter.set("mb_inverter_firmware", "PEARL-H_B000.V000.P069")
        entry.runtime_data.inverter._block_last_read.clear()
        await entry.runtime_data.inverter.async_refresh()
        await hass.async_block_till_done()

    assert calls == [((DOMAIN, f"{SERIAL}_inverter"), entry.entry_id)]
    device = _lookup((DOMAIN, f"{SERIAL}_inverter"), entry.entry_id)
    assert device is not None
    assert device.sw_version == "PEARL-H_B000.V000.P069"


async def test_diagnostics_plausibility_checks(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Passive plausibility checks classify ok/mismatch/idle and appear in diagnostics."""
    from custom_components.sungrow_ems.diagnostics import (
        async_get_config_entry_diagnostics,
        compute_plausibility_checks,
    )

    good = compute_plausibility_checks(
        {
            "mb_battery_voltage": 473.3,
            "mb_battery_current": -14.7,
            "mb_battery_power": -6915,
            "mb_mppt1_voltage": 167.4,
            "mb_mppt1_current": 11.5,
            "mb_mppt2_voltage": 358.8,
            "mb_mppt2_current": 13.8,
            "mb_mppt3_voltage": 311.1,
            "mb_mppt3_current": 11.7,
            "mb_total_dc_power": 10577,
            "mb_phase_a_voltage": 244.9,
            "mb_phase_a_current": 4.8,
            "mb_phase_b_voltage": 245.8,
            "mb_phase_b_current": 4.8,
            "mb_phase_c_voltage": 238.0,
            "mb_phase_c_current": 4.7,
            "mb_total_active_power": 3443,
            "mb_battery_soc": 98.2,
        },
        {
            "ihm_grid_active_power": -0.5,
            "ihm_meter_phase_a_power": -170,
            "ihm_meter_phase_b_power": -165,
            "ihm_meter_phase_c_power": -165,
            "ihm_inverter_active_power": 3.44,
            "ihm_total_load_power": 2.94,
            "ihm_battery_soc": 98.0,
        },
    )
    assert good["summary"]["mismatch"] == 0
    assert good["summary"]["ok"] == 7

    bad = compute_plausibility_checks(
        {"mb_battery_soc": 98.0, "mb_total_active_power": 3000},
        {
            "ihm_battery_soc": 80.0,
            "ihm_inverter_active_power": 3.0,
            "ihm_grid_active_power": 1.0,
            "ihm_meter_phase_a_power": -500,
            "ihm_meter_phase_b_power": 100,
            "ihm_meter_phase_c_power": 100,
            "ihm_total_load_power": 4.0,
        },
    )
    assert bad["checks"]["ihm_vs_inverter_soc"]["status"] == "mismatch"
    assert bad["checks"]["ihm_meter_phases_vs_grid"]["status"] == "mismatch"

    await _setup(hass, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert "plausibility" in diag
    assert set(diag["plausibility"]) == {"summary", "checks"}


async def test_lifetime_counter_ignores_transient_zero_glitch(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    """Transient 0.0 on lifetime counters (e.g. WiNet-S2 reconnect) must be ignored."""
    inverter.set("mb_total_pv_generation", 8961)  # 896.1 kWh total PV
    inverter.set("mb_total_battery_discharge", 171056)  # 17105.6 kWh total discharge
    await _setup(hass, entry)

    coord = entry.runtime_data.inverter
    assert coord.data.get("mb_total_pv_generation") == 896.1
    assert coord.data.get("mb_total_battery_discharge") == 17105.6

    # Simulate WiNet-S2 returning 0.0 across consecutive polls.
    inverter.set("mb_total_pv_generation", 0)
    inverter.set("mb_total_battery_discharge", 0)
    for _ in range(4):
        await coord.async_refresh()
        await hass.async_block_till_done()
        assert coord.data.get("mb_total_pv_generation") == 896.1
        assert coord.data.get("mb_total_battery_discharge") == 17105.6

    assert coord.diagnostics()["lifetime_drops_ignored"]["mb_total_pv_generation"] == 4
    assert (
        coord.diagnostics()["lifetime_drops_ignored"]["mb_total_battery_discharge"] == 4
    )

    # Recovery to real values resumes normally.
    inverter.set("mb_total_pv_generation", 8962)
    inverter.set("mb_total_battery_discharge", 171057)
    await coord.async_refresh()
    await hass.async_block_till_done()
    assert coord.data.get("mb_total_pv_generation") == 896.2
    assert coord.data.get("mb_total_battery_discharge") == 17105.7


async def test_lifetime_counter_accepts_sustained_positive_reset(
    hass: HomeAssistant, entry: MockConfigEntry, inverter: FakeDevice
) -> None:
    """A genuine positive reset on the same serial is accepted after 3 polls."""
    inverter.set("mb_total_pv_generation", 8961)  # 896.1 kWh
    await _setup(hass, entry)

    coord = entry.runtime_data.inverter
    assert coord.data.get("mb_total_pv_generation") == 896.1

    inverter.set("mb_total_pv_generation", 120)  # 12.0 kWh
    for _ in range(2):
        await coord.async_refresh()
        await hass.async_block_till_done()
        assert coord.data.get("mb_total_pv_generation") == 896.1

    # Third consecutive poll confirms the new baseline.
    await coord.async_refresh()
    await hass.async_block_till_done()
    assert coord.data.get("mb_total_pv_generation") == 12.0
