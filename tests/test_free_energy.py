"""Tests for the optional free-energy / capped off-peak window tracker."""

from __future__ import annotations

from datetime import datetime, time as dt_time
from unittest.mock import patch

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems.config_flow import _OPTION_DEFAULTS
from custom_components.sungrow_ems.const import (
    CONF_CONTROL_ENABLED,
    CONF_FREE_ENERGY_CAP,
    CONF_FREE_ENERGY_ENABLED,
    CONF_FREE_ENERGY_END,
    CONF_FREE_ENERGY_START,
    CONF_PVOUTPUT_ENABLED,
    DOMAIN,
)
from custom_components.sungrow_ems.free_energy import in_window, parse_local_time

from .conftest import ENTRY_DATA, SERIAL, FakeDevice

ACTIVE_ID = "binary_sensor.sungrow_ems_ihomemanager_free_energy_active"
USED_ID = "sensor.sungrow_ems_ihomemanager_free_energy_used"
REM_ID = "sensor.sungrow_ems_ihomemanager_free_energy_remaining"


def test_in_window_daytime_and_overnight() -> None:
    s, e = dt_time(11, 0), dt_time(14, 0)
    assert not in_window(dt_time(10, 59, 59), s, e)
    assert in_window(dt_time(11, 0, 0), s, e)
    assert in_window(dt_time(13, 59, 59), s, e)
    assert not in_window(dt_time(14, 0, 0), s, e)

    # Overnight wrap (23:00 -> 06:00).
    os, oe = dt_time(23, 0), dt_time(6, 0)
    assert not in_window(dt_time(22, 59), os, oe)
    assert in_window(dt_time(23, 0), os, oe)
    assert in_window(dt_time(2, 30), os, oe)
    assert not in_window(dt_time(6, 0), os, oe)

    assert not in_window(dt_time(12, 0), dt_time(12, 0), dt_time(12, 0))
    assert parse_local_time("11:30:00", "11:00:00") == dt_time(11, 30, 0)
    assert parse_local_time("bad", "11:00:00") == dt_time(11, 0, 0)


def _fe_entry(
    *,
    enabled: bool = True,
    start: str = "11:00:00",
    end: str = "14:00:00",
    cap: float = 48.5,
) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data=dict(ENTRY_DATA),
        options={
            CONF_FREE_ENERGY_ENABLED: enabled,
            CONF_FREE_ENERGY_START: start,
            CONF_FREE_ENERGY_END: end,
            CONF_FREE_ENERGY_CAP: cap,
        },
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )


async def test_free_energy_window_tracking_and_cap(
    hass: HomeAssistant, ihm: FakeDevice
) -> None:
    """Import outside the window is ignored; inside counts up to the cap and flips off."""
    entry = _fe_entry(cap=10.0)
    entry.add_to_hass(hass)
    tz = dt_util.get_default_time_zone()

    # Start at 10:30 (outside window): active is off, import ignored.
    t_before = datetime(2026, 12, 12, 10, 30, 0, tzinfo=tz)
    with patch(
        "custom_components.sungrow_ems.free_energy.dt_util.now", return_value=t_before
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get(ACTIVE_ID).state == STATE_OFF
        assert float(hass.states.get(USED_ID).state) == 0.0
        assert float(hass.states.get(REM_ID).state) == 10.0

        # +5 kWh imported before 11:00 -> must not count.
        ihm.set("ihm_grid_import_energy", 123506)  # 12350.6 kWh (+5.0)
        await entry.runtime_data.ihm.async_refresh()
        await hass.async_block_till_done()
        assert float(hass.states.get(USED_ID).state) == 0.0

    # Inside window (11:15): active turns on and counts +6.0 kWh.
    t_in = datetime(2026, 12, 12, 11, 15, 0, tzinfo=tz)
    with patch(
        "custom_components.sungrow_ems.free_energy.dt_util.now", return_value=t_in
    ):
        ihm.set("ihm_grid_import_energy", 123566)  # 12356.6 kWh (+6.0)
        await entry.runtime_data.ihm.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(ACTIVE_ID).state == STATE_ON
        assert float(hass.states.get(USED_ID).state) == 6.0
        assert float(hass.states.get(REM_ID).state) == 4.0

        # +4.5 kWh more -> 10.5 kWh >= 10.0 cap -> active turns off immediately.
        ihm.set("ihm_grid_import_energy", 123611)  # 12361.1 kWh (+4.5)
        await entry.runtime_data.ihm.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(ACTIVE_ID).state == STATE_OFF
        assert hass.states.get(ACTIVE_ID).attributes["cap_reached"] is True
        assert float(hass.states.get(USED_ID).state) == 10.5
        assert float(hass.states.get(REM_ID).state) == 0.0


async def test_free_energy_unlimited_and_cleanup_when_disabled(
    hass: HomeAssistant,
) -> None:
    """cap=0 leaves Remaining unavailable; turning the feature off removes all 3 entities."""
    entry = _fe_entry(cap=0.0)
    entry.add_to_hass(hass)
    tz = dt_util.get_default_time_zone()
    t_in = datetime(2026, 12, 12, 12, 0, 0, tzinfo=tz)
    with patch(
        "custom_components.sungrow_ems.free_energy.dt_util.now", return_value=t_in
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get(ACTIVE_ID).state == STATE_ON
        assert hass.states.get(REM_ID).state == STATE_UNAVAILABLE

    # Disable via options reload -> entities are removed from the registry.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_FREE_ENERGY_ENABLED: False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    for eid in (ACTIVE_ID, USED_ID, REM_ID):
        assert reg.async_get(eid) is None


async def test_free_energy_options_flow(hass: HomeAssistant) -> None:
    """Options flow shows the free_energy step, validates start != end, and saves."""
    entry = _fe_entry(enabled=False)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **_OPTION_DEFAULTS,
            CONF_FREE_ENERGY_ENABLED: True,
            CONF_CONTROL_ENABLED: False,
            CONF_PVOUTPUT_ENABLED: False,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "free_energy"

    # Reject identical start and end times.
    bad = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_FREE_ENERGY_START: "11:00:00",
            CONF_FREE_ENERGY_END: "11:00:00",
            CONF_FREE_ENERGY_CAP: 48.5,
        },
    )
    assert bad["type"] is FlowResultType.FORM
    assert bad["errors"] == {"base": "free_energy_same_time"}

    done = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_FREE_ENERGY_START: "11:00:00",
            CONF_FREE_ENERGY_END: "14:00:00",
            CONF_FREE_ENERGY_CAP: 48.5,
        },
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["data"][CONF_FREE_ENERGY_ENABLED] is True
    assert done["data"][CONF_FREE_ENERGY_START] == "11:00:00"
    assert done["data"][CONF_FREE_ENERGY_END] == "14:00:00"
    assert done["data"][CONF_FREE_ENERGY_CAP] == 48.5


async def test_free_energy_disabled_anchor_still_marks_tracker_ready(
    hass: HomeAssistant,
) -> None:
    """Disabling Free energy used must not leave Free energy remaining unavailable."""
    entry = _fe_entry(cap=10.0)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    reg = er.async_get(hass)
    reg.async_update_entity(USED_ID, disabled_by=er.RegistryEntryDisabler.USER)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.runtime_data.free_energy is not None
    assert entry.runtime_data.free_energy.is_ready is True
    rem = hass.states.get(REM_ID)
    assert rem is not None
    assert rem.state != STATE_UNAVAILABLE
    assert float(rem.state) == 10.0
