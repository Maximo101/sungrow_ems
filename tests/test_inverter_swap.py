"""Inverter swap: SH10RS -> SH20T on the same host, lifetime counters near zero.

End to end against tests/mock_modbus_server.py with the real pymodbus client.
The SH10RS is replaced by an SH20T (device type 0xE26, new serial) whose
lifetime counters start again near zero. The iHM stays, so its grid meters
carry on. Checks:

* setup still loads and the entry keeps its unique ID (the old serial);
* the inverter device keeps its identifier and gets the new model and serial;
* entity unique IDs do not change;
* the lifetime sensors (state class total_increasing) drop to the new values
  and Home Assistant's statistics see that drop as a meter reset;
* the Grid import/export Safe spike filters are not disturbed by the swap,
  and they re-baseline when a meter really restarts near zero;
* PVOutput b5 (battery lifetime discharge) follows the new counter.
"""

from __future__ import annotations

from collections.abc import Iterator
import time
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.components.sensor import ATTR_STATE_CLASS, SensorStateClass
from homeassistant.components.sensor.recorder import reset_detected
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pymodbus.client import AsyncModbusTcpClient
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems import coordinator as coordinator_mod
from custom_components.sungrow_ems.const import (
    CONF_IHM_DEVICE_ID,
    CONF_IHM_ENABLED,
    CONF_IHM_HOST,
    CONF_IHM_PORT,
    CONF_INVERTER_DEVICE_ID,
    CONF_INVERTER_HOST,
    CONF_INVERTER_PORT,
    CONF_PVOUTPUT_TIER,
    DOMAIN,
    PVOUTPUT_TIER_DONATION,
)
from custom_components.sungrow_ems.derived import SpikeFilter
from custom_components.sungrow_ems.profiles import profile_for
from custom_components.sungrow_ems.pvoutput import (
    PVOutputSettings,
    build_status_payload,
    resolve_source,
)

from .mock_modbus_server import MockServer, build_server
from .snapshot_factory import SERIAL, synthetic_snapshot

pytestmark = pytest.mark.usefixtures("socket_enabled")

OLD_SERIAL = SERIAL
NEW_SERIAL = "TEST0000002"
SH10RS = 0x0D1B
SH20T = 0x0E26

#: Lifetime counters (U32, 0.1 kWh) by address -> entity ID.
LIFETIME_SENSORS: dict[int, str] = {
    5004: "sensor.sungrow_ems_inverter_total_output_energy",
    13003: "sensor.sungrow_ems_inverter_total_pv_generation",
    13027: "sensor.sungrow_ems_inverter_total_battery_discharge",
}
#: Years of use on the SH10RS ...
OLD_LIFETIME: dict[int, int] = {5004: 250_000, 13003: 280_000, 13027: 80_000}
#: ... and a few days on the new SH20T.
NEW_LIFETIME: dict[int, int] = {5004: 120, 13003: 150, 13027: 3}
#: iHM grid meters (8176 import, 8178 export): the iHM is not replaced.
IHM_LIFETIME: dict[int, int] = {8176: 300_000, 8178: 150_000}

DONATION = PVOutputSettings.from_options({CONF_PVOUTPUT_TIER: PVOUTPUT_TIER_DONATION})


@pytest.fixture(autouse=True)
def real_pymodbus() -> Iterator[None]:
    with patch(
        "custom_components.sungrow_ems.modbus.AsyncModbusTcpClient",
        AsyncModbusTcpClient,
    ):
        yield


def _sh10rs() -> dict:
    return synthetic_snapshot(
        device_type_code=SH10RS, lifetime=OLD_LIFETIME, ihm_lifetime=IHM_LIFETIME
    )


def _sh20t() -> dict:
    return synthetic_snapshot(
        device_type_code=SH20T,
        serial=NEW_SERIAL,
        lifetime=NEW_LIFETIME,
        ihm_lifetime=IHM_LIFETIME,
    )


def _entry(server: MockServer) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data={
            CONF_INVERTER_HOST: "127.0.0.1",
            CONF_INVERTER_PORT: server.port_of("inverter"),
            CONF_INVERTER_DEVICE_ID: 1,
            CONF_IHM_ENABLED: True,
            CONF_IHM_HOST: "127.0.0.1",
            CONF_IHM_PORT: server.port_of("ihm"),
            CONF_IHM_DEVICE_ID: 247,
        },
        unique_id=OLD_SERIAL,
        version=1,
        minor_version=4,
    )


def _unique_ids(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str]:
    registry = er.async_get(hass)
    return {
        e.unique_id: e.entity_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }


def _inverter_device(hass: HomeAssistant, entry_id: str) -> dr.DeviceEntry:
    dev_reg = dr.async_get(hass)
    ident = (DOMAIN, f"{OLD_SERIAL}_inverter")
    device = (
        dev_reg.async_get_device_by_identifier(ident, entry_id)
        if hasattr(dev_reg, "async_get_device_by_identifier")
        else dev_reg.async_get_device(identifiers={ident})
    )
    assert device is not None
    return device


def _lifetime_states(hass: HomeAssistant) -> dict[str, float]:
    out: dict[str, float] = {}
    for entity_id in LIFETIME_SENSORS.values():
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert (
            state.attributes.get(ATTR_STATE_CLASS) == SensorStateClass.TOTAL_INCREASING
        )
        out[entity_id] = float(state.state)
    return out


def _assert_reset_seen(
    hass: HomeAssistant, before: dict[str, float], after: dict[str, float]
) -> None:
    """Home Assistant's statistics must see each drop as a meter reset."""
    for entity_id, old in before.items():
        new = after[entity_id]
        assert 0 <= new < old, entity_id
        state = hass.states.get(entity_id)
        assert reset_detected(hass, entity_id, new, old, state), entity_id


async def _close(
    hass: HomeAssistant, entry: MockConfigEntry, server: MockServer
) -> None:
    """Unload first: the server waits for every client socket to close."""
    if entry.state is ConfigEntryState.LOADED:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    await server.close()


def _b5(entry: MockConfigEntry) -> int | float | None:
    resolved = resolve_source(entry.runtime_data, "b5", "auto")
    return None if resolved is None else resolved[1]


async def _set_up_sh10rs(
    hass: HomeAssistant,
) -> tuple[MockServer, MockConfigEntry, dict[str, str], str, dict[str, float]]:
    server = build_server(_sh10rs(), ports={"inverter": 0, "ihm": 0}, tick=None)
    await server.start()
    entry = _entry(server)
    entry.add_to_hass(hass)
    try:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED

        device = _inverter_device(hass, entry.entry_id)
        assert device.model is not None and device.model.startswith("SH10RS")
        assert device.serial_number == OLD_SERIAL
        assert device.model_id == "0x0D1B"
        before = _lifetime_states(hass)
        assert before["sensor.sungrow_ems_inverter_total_battery_discharge"] == 8000.0
        assert _b5(entry) == 8_000_000  # Wh
    except BaseException:
        await _close(hass, entry, server)
        raise
    return server, entry, _unique_ids(hass, entry), device.id, before


def _assert_sh20t(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    unique_ids: dict[str, str],
    device_id: str,
    before: dict[str, float],
) -> None:
    # Entry and device identity are kept; model and serial follow the hardware.
    assert entry.unique_id == OLD_SERIAL
    device = _inverter_device(hass, entry.entry_id)
    assert device.id == device_id
    assert device.name == "SH20T"
    assert device.model is not None and device.model.startswith("SH20T")
    assert device.serial_number == NEW_SERIAL
    assert device.model_id == "0x0E26"
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 2  # inverter + iHM, no second inverter device

    # Entity identity is frozen: same unique IDs, same entity IDs.
    assert _unique_ids(hass, entry) == unique_ids

    # Lifetime counters dropped to the SH20T's values: a reset, not a dip.
    after = _lifetime_states(hass)
    assert after["sensor.sungrow_ems_inverter_total_battery_discharge"] == 0.3
    _assert_reset_seen(hass, before, after)

    # The iHM meters carried on: the spike filters saw nothing unusual.
    engine = entry.runtime_data.derived
    assert engine is not None
    for spike in (engine.import_safe, engine.export_safe):
        assert spike.rebaselines == 0
        assert spike.rejected == 0
    assert engine.import_safe.value == 30_000.0
    assert hass.states.get("sensor.sungrow_ems_ihomemanager_grid_import_safe").state

    # PVOutput b5 follows the new counter (300 Wh), never the old one.
    assert _b5(entry) == 300
    payload, used = build_status_payload(entry.runtime_data, DONATION)
    assert payload["b5"] == 300
    assert used["b5"] == "battery_lifetime_discharge"


async def test_swap_with_restart(hass: HomeAssistant) -> None:
    """SH10RS removed, SH20T on the same host and port, Home Assistant restarted."""
    server, entry, unique_ids, device_id, before = await _set_up_sh10rs(hass)
    ports = {"inverter": server.port_of("inverter"), "ihm": server.port_of("ihm")}
    await _close(hass, entry, server)

    server = build_server(_sh20t(), ports=ports, tick=None)
    await server.start()
    try:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert entry.runtime_data.inverter.profile.model == "SH20T"
        _assert_sh20t(hass, entry, unique_ids, device_id, before)
        # Phase B/C sensors were enabled once for the three-phase model.
        assert entry.data.get("three_phase_entities_enabled") is True
        assert hass.states.get("sensor.sungrow_ems_inverter_phase_b_voltage")
    finally:
        await _close(hass, entry, server)


async def _swap_while_running(
    hass: HomeAssistant,
) -> tuple[MockServer, MockConfigEntry, dict[str, str], str, dict[str, float]]:
    """No restart: the SH20T answers on the same socket after a week offline."""
    server, entry, unique_ids, device_id, before = await _set_up_sh10rs(hass)
    try:
        # Swap the register contents behind the same listener.
        new = build_server(_sh20t(), ports={"inverter": 0, "ihm": 0}, tick=None)
        old_inv, new_inv = server.devices["inverter"], new.devices["inverter"]
        old_inv.words, old_inv.rejected = new_inv.words, new_inv.rejected

        # A week later: every slow block (identity: hourly) is due again.
        week = 7 * 24 * 3600
        clock = SimpleNamespace(monotonic=lambda: time.monotonic() + week)
        coordinator = entry.runtime_data.inverter
        with patch.object(coordinator_mod, "time", clock):
            for _ in range(3):
                await coordinator.async_refresh()
                await hass.async_block_till_done()
    except BaseException:
        await _close(hass, entry, server)
        raise
    return server, entry, unique_ids, device_id, before


async def test_swap_while_running(hass: HomeAssistant) -> None:
    """Home Assistant keeps running; the SH20T appears on the same host."""
    server, entry, unique_ids, device_id, before = await _swap_while_running(hass)
    try:
        coordinator = entry.runtime_data.inverter
        assert coordinator.last_update_success
        assert coordinator.profile.model == "SH20T"
        _assert_sh20t(hass, entry, unique_ids, device_id, before)
    finally:
        await _close(hass, entry, server)


async def test_swap_while_running_drops_skipped_block(hass: HomeAssistant) -> None:
    """Blocks and keys the new profile excludes stop showing old readings."""
    server, entry, _ids, _device, _before = await _swap_while_running(hass)
    try:
        data = entry.runtime_data.inverter.data
        assert data.stale_blocks == ()
        assert "mb_mppt4_voltage" not in data.values
        assert "mb_mppt4_current" not in data.values
        assert "mb_battery_capacity_13039" not in data.values  # unsupported
    finally:
        await _close(hass, entry, server)


def test_spike_filter_rebaselines_on_meter_restart() -> None:
    """A meter that restarts near zero is a reset after N consistent readings."""
    spike = SpikeFilter(max_jump=50.0, rebaseline_count=3)
    assert spike.update(30_000.0)
    # The new meter reads 0.3-1.0 kWh: at or below min_valid, ignored.
    for raw in (0.3, 1.0):
        assert not spike.update(raw)
    assert spike.value == 30_000.0
    # Then counts up: held back twice, accepted on the third reading.
    assert not spike.update(1.2)
    assert not spike.update(1.4)
    assert spike.update(1.4)
    assert spike.value == 1.4
    assert spike.rebaselines == 1
    # Carries on normally from the new baseline.
    assert spike.update(2.0)
    assert spike.value == 2.0


async def test_spike_filter_drop_is_a_statistics_reset(hass: HomeAssistant) -> None:
    """The re-baselined value is far enough below the old one to be a reset."""
    spike = SpikeFilter(max_jump=50.0, rebaseline_count=3)
    spike.update(30_000.0)
    for raw in (5.0, 5.0, 5.1):
        spike.update(raw)
    entity_id = "sensor.sungrow_ems_ihomemanager_grid_import_safe"
    hass.states.async_set(
        entity_id, str(spike.value), {ATTR_STATE_CLASS: "total_increasing"}
    )
    state = hass.states.get(entity_id)
    assert reset_detected(hass, entity_id, spike.value, 30_000.0, state)


def test_profile_excluded_keys() -> None:
    blocks = {"inv_mppt4": ("mb_mppt4_voltage", "mb_mppt4_current"), "x": ("a",)}
    assert profile_for(SH10RS).excluded_keys(blocks) == {"mb_charge_cutoff_voltage"}
    assert profile_for(SH20T).excluded_keys(blocks) == {
        "mb_mppt4_voltage",
        "mb_mppt4_current",
        "mb_battery_capacity_13039",
        "mb_charge_cutoff_voltage",
    }
