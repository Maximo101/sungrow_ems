"""Tests for the optional AC22E-01 EV charger device (Modbus/TLS port 516, unit 248)."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems.const import (
    CONF_AC22_DEVICE_ID,
    CONF_AC22_ENABLED,
    CONF_AC22_HOST,
    CONF_AC22_PORT,
    CONF_AC22_USE_TLS,
    DEFAULT_AC22_DEVICE_ID,
    DEFAULT_AC22_PORT,
    DOMAIN,
)
from custom_components.sungrow_ems.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)

from .conftest import AC22_PORT, ENTRY_DATA, SERIAL, FakeDevice


def _ac22_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data={
            **ENTRY_DATA,
            CONF_AC22_ENABLED: True,
            CONF_AC22_HOST: "ac22.test",
            CONF_AC22_PORT: AC22_PORT,
            CONF_AC22_DEVICE_ID: DEFAULT_AC22_DEVICE_ID,
            CONF_AC22_USE_TLS: True,
        },
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )


async def test_ac22_creates_third_device_and_entities(
    hass: HomeAssistant, ac22: FakeDevice
) -> None:
    """Enabling AC22E-01 creates its own device, sensors and binary sensors."""
    entry = _ac22_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.runtime_data.ac22 is not None
    assert entry.runtime_data.ac22.hub.use_tls is True

    dev_reg = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
    names = {d.name for d in devices}
    assert names == {"SH10RS", "iHM", "AC22E-01"}

    ac22_dev = next(d for d in devices if d.name == "AC22E-01")
    assert ac22_dev.sw_version == "LE-01.1E1.001.101.50"
    assert ac22_dev.model_id == "0x3F80"

    # Key live-verified sensors
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_total_charged_energy").state
        == "185.372"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_session_energy").state == "0.414"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_control_pilot_voltage").state
        == "8.87"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_offered_charging_current").state
        == "16.1"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_minimum_charging_power").state
        == "4140"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_maximum_charging_power").state
        == "22080"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_phase_mode").state
        == "Three phase"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_charging_status").state
        == "Charging completed"
    )
    assert (
        hass.states.get("sensor.sungrow_ems_ev_charger_start_mode").state
        == "Start with EMS"
    )

    # Binary sensors
    assert (
        hass.states.get("binary_sensor.sungrow_ems_ev_charger_car_connected").state
        == "on"
    )
    assert (
        hass.states.get("binary_sensor.sungrow_ems_ev_charger_charging").state == "off"
    )
    assert (
        hass.states.get("binary_sensor.sungrow_ems_ev_charger_charger_enabled").state
        == "on"
    )
    assert (
        hass.states.get(
            "binary_sensor.sungrow_ems_ev_charger_start_charging_on_plug_in"
        ).state
        == "on"
    )
    assert (
        hass.states.get("binary_sensor.sungrow_ems_ev_charger_connection").state == "on"
    )

    # Per-device diagnostics redacts host IP
    diag = await async_get_device_diagnostics(hass, entry, ac22_dev)
    assert diag["device"]["role"] == "ac22"
    assert "ac22.test" not in str(diag)
    entry_diag = await async_get_config_entry_diagnostics(hass, entry)
    assert "ac22" in entry_diag["coordinators"]
    assert "ac22.test" not in str(entry_diag)

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_ac22_lifetime_drop_to_zero_ignored(
    hass: HomeAssistant, ac22: FakeDevice
) -> None:
    """Transient 0.0 on ac22_total_charged_energy is ignored by the lifetime guard."""
    entry = _ac22_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coord = entry.runtime_data.ac22
    assert coord is not None
    assert coord.data.get("ac22_total_charged_energy") == 185.372

    ac22.set("ac22_total_charged_energy", 0)
    await coord.async_refresh()
    assert coord.data.get("ac22_total_charged_energy") == 185.372
    assert (
        coord.diagnostics()["lifetime_drops_ignored"]["ac22_total_charged_energy"] == 1
    )

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_config_flow_with_ac22_validation(
    hass: HomeAssistant, ac22: FakeDevice
) -> None:
    """Config flow validates AC22 host required, unreachable error, and success."""
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    # Missing AC22 host when enabled
    res = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            **ENTRY_DATA,
            CONF_AC22_ENABLED: True,
            CONF_AC22_HOST: "",
            CONF_AC22_PORT: DEFAULT_AC22_PORT,
            CONF_AC22_DEVICE_ID: DEFAULT_AC22_DEVICE_ID,
            CONF_AC22_USE_TLS: True,
        },
    )
    assert res["type"] is FlowResultType.FORM
    assert res["errors"]["base"] == "ac22_host_required"

    # Offline AC22
    ac22.offline = True
    res = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            **ENTRY_DATA,
            CONF_AC22_ENABLED: True,
            CONF_AC22_HOST: "ac22.test",
            CONF_AC22_PORT: DEFAULT_AC22_PORT,
            CONF_AC22_DEVICE_ID: DEFAULT_AC22_DEVICE_ID,
            CONF_AC22_USE_TLS: True,
        },
    )
    assert res["type"] is FlowResultType.FORM
    assert res["errors"]["base"] == "ac22_cannot_connect"

    # Online AC22 succeeds
    ac22.offline = False
    res = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            **ENTRY_DATA,
            CONF_AC22_ENABLED: True,
            CONF_AC22_HOST: "ac22.test",
            CONF_AC22_PORT: DEFAULT_AC22_PORT,
            CONF_AC22_DEVICE_ID: DEFAULT_AC22_DEVICE_ID,
            CONF_AC22_USE_TLS: True,
        },
    )
    assert res["type"] is FlowResultType.CREATE_ENTRY
    assert res["data"][CONF_AC22_ENABLED] is True
    assert res["data"][CONF_AC22_HOST] == "ac22.test"
    assert res["data"][CONF_AC22_USE_TLS] is True


async def test_ac22_identity_change_resets_lifetime_guard(
    hass: HomeAssistant, ac22: FakeDevice
) -> None:
    """Changing AC22 device type code resets the lifetime counter guard."""
    entry = _ac22_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coord = entry.runtime_data.ac22
    assert coord is not None
    assert coord.data.get("ac22_total_charged_energy") == 185.372

    # Simulate a replacement charger with a different device type code
    ac22.set("ac22_device_type_code", 0x3F81)
    ac22.set("ac22_total_charged_energy", 1200)
    coord._block_last_read.pop("ac22_info", None)
    await coord.async_refresh()
    assert coord.data.get("ac22_total_charged_energy") == 1.2

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_planner_prefers_ac22_ev_power_over_ihm(
    hass: HomeAssistant, ac22: FakeDevice, ihm: FakeDevice
) -> None:
    """Overnight Planner excludes direct AC22 charging power before falling back to iHM."""
    from custom_components.sungrow_ems.const import CONF_PLANNER_ENABLED

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data={
            **ENTRY_DATA,
            CONF_AC22_ENABLED: True,
            CONF_AC22_HOST: "ac22.test",
            CONF_AC22_PORT: AC22_PORT,
            CONF_AC22_DEVICE_ID: DEFAULT_AC22_DEVICE_ID,
            CONF_AC22_USE_TLS: True,
        },
        options={CONF_PLANNER_ENABLED: True},
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )
    ac22.set("ac22_charging_power", 7400)
    ihm.set("ihm_ev_charger_power", 7100)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    planner = entry.runtime_data.planner
    assert planner is not None
    assert planner._ev_power_w() == 7400.0

    # If AC22 reports 0 W while iHM still sees power, fall back to iHM
    ac22.set("ac22_charging_power", 0)
    await entry.runtime_data.ac22.async_refresh()
    assert planner._ev_power_w() == 7100.0

    assert await hass.config_entries.async_unload(entry.entry_id)
