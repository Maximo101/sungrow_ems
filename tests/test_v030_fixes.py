"""Regression tests for v0.3.0 bug fixes and hardening."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util, yaml as yaml_util
from jinja2 import Template
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems.const import (
    CONF_BATTERY_2_UNIT,
    CONF_BATTERY_UNIT,
    CONF_CONTROL_ENABLED,
    CONF_IHM_DEVICE_ID,
    CONF_IHM_ENABLED,
    CONF_IHM_HOST,
    CONF_IHM_PORT,
    CONF_INVERTER_DEVICE_ID,
    CONF_INVERTER_HOST,
    CONF_INVERTER_PORT,
    DOMAIN,
)
from custom_components.sungrow_ems.diagnostics import _entry_hosts, _scrub_hosts
from custom_components.sungrow_ems.force_charge import (
    ForceChargeState,
    Method,
    Session,
)
from custom_components.sungrow_ems.modbus import SungrowModbusHub
from custom_components.sungrow_ems.planner import (
    BatteryPlanner,
    PlannerSettings,
    read_forecast_entity_kwh,
)
from custom_components.sungrow_ems.pricing import PricingSettings, PricingTracker
from custom_components.sungrow_ems.registers import BLOCKS_BY_NAME, Table
from custom_components.sungrow_ems.writer import WriteRefused

from .conftest import SERIAL, FakeDevice


def make_entry(
    *,
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    base_data: dict[str, Any] = {
        CONF_INVERTER_HOST: "inverter.test",
        CONF_INVERTER_PORT: 502,
        CONF_INVERTER_DEVICE_ID: 1,
        CONF_IHM_ENABLED: False,
        CONF_IHM_HOST: "",
        CONF_IHM_PORT: 503,
        CONF_IHM_DEVICE_ID: 247,
    }
    if data:
        base_data.update(data)
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=SERIAL,
        data=base_data,
        options=options or {},
        minor_version=5,
    )


BLUEPRINTS_DIR = Path(__file__).parent.parent / "blueprints/automation/sungrow_ems"
CARDS_JS = (
    Path(__file__).parent.parent
    / "custom_components/sungrow_ems/frontend/sungrow-ems-cards.js"
)


def test_free_energy_blueprint_uses_trigger_variables_and_queued_mode() -> None:
    """cap_margin template trigger must use trigger_variables and guard empty/None."""
    path = BLUEPRINTS_DIR / "free_energy_auto_charge.yaml"
    data: Any = yaml_util.load_yaml_dict(str(path))
    assert data["mode"] == "queued"
    tv = data.get("trigger_variables") or {}
    assert {"active_entity", "remaining_entity", "cap_margin_val"} <= set(tv)

    cap_trigger = next(t for t in data["triggers"] if t["id"] == "cap_margin")
    tpl = Template(cap_trigger["value_template"])
    # Empty or None remaining_entity must evaluate safely to false.
    for empty in ("", None):
        out = tpl.render(
            remaining_entity=empty,
            active_entity="binary_sensor.fe_active",
            cap_margin_val=2.0,
            states=lambda _e: "unavailable",
            is_state=lambda _e, s: s == "on",
        ).strip()
        assert out.lower() == "false"

    # Below margin while active -> true.
    out = tpl.render(
        remaining_entity="sensor.fe_rem",
        active_entity="binary_sensor.fe_active",
        cap_margin_val=2.0,
        states=lambda _e: "1.5",
        is_state=lambda _e, s: s == "on",
    ).strip()
    assert out.lower() == "true"


def test_peak_fit_blueprint_queued_mode_and_unavailable_load_guard() -> None:
    """Peak FiT blueprint uses queued mode so 3-min ticks cannot drop cut-off."""
    path = BLUEPRINTS_DIR / "peak_fit_surplus_export.yaml"
    data: Any = yaml_util.load_yaml_dict(str(path))
    assert data["mode"] == "queued"
    text = path.read_text(encoding="utf-8")
    assert "float(none) is not none" in text


async def test_force_charge_refused_before_wire_does_not_set_restore_pending(
    hass: HomeAssistant, inverter: FakeDevice, ihm: FakeDevice
) -> None:
    """WriteRefused on first register leaves state IDLE with no restore_pending."""
    entry = make_entry(
        options={CONF_CONTROL_ENABLED: True},
        data={
            CONF_INVERTER_HOST: "inverter.test",
            CONF_IHM_ENABLED: True,
            CONF_IHM_HOST: "ihm.test",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    fc = entry.runtime_data.controller.force_charge
    writer = entry.runtime_data.controller.writer
    writer.async_write = AsyncMock(
        side_effect=WriteRefused("ihm_charge_power", "device_unhealthy", "offline")
    )

    with pytest.raises(ServiceValidationError):
        await fc.async_start(90)

    assert fc.state is ForceChargeState.IDLE
    assert fc.session is None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_force_charge_refuses_start_while_restore_pending(
    hass: HomeAssistant, inverter: FakeDevice, ihm: FakeDevice
) -> None:
    """A new start must be refused while previous settings are pending restore."""
    entry = make_entry(
        options={CONF_CONTROL_ENABLED: True},
        data={
            CONF_INVERTER_HOST: "inverter.test",
            CONF_IHM_ENABLED: True,
            CONF_IHM_HOST: "ihm.test",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    fc = entry.runtime_data.controller.force_charge
    fc.session = Session(
        method=str(Method.IHM_COMPULSORY),
        target_soc=90.0,
        power_kw=10.0,
        started="2027-01-01T00:00:00+00:00",
        deadline="2027-01-01T01:00:00+00:00",
        start_soc=50.0,
        previous={"ihm_ems_mode": 1},
        applied=["ihm_ems_mode"],
        restore_pending=True,
    )
    fc.state = ForceChargeState.ABORTED

    with pytest.raises(ServiceValidationError, match="pending restore"):
        await fc.async_start(90)
    assert fc.session.previous == {"ihm_ems_mode": 1}
    await hass.config_entries.async_unload(entry.entry_id)


def test_planner_does_not_credit_daytime_solar_before_solar_start(
    hass: HomeAssistant,
) -> None:
    """At 02:00 AM (before 08:00 solar_start), today's forecast must not zero out dark load."""
    hass.states.async_set(
        "sensor.solcast_remaining", "45.0", {"unit_of_measurement": "kWh"}
    )
    inv_data = SimpleNamespace(
        get_float=lambda k: {
            "mb_battery_soc": 80.0,
            "mb_min_soc": 5.0,
            "mb_max_soc": 100.0,
            "mb_backup_reserve_soc": 10.0,
            "mb_battery_soh": 100.0,
            "mb_load_power": 1000.0,
            "mb_daily_pv_generation": 0.0,
        }.get(k)
    )
    runtime = SimpleNamespace(
        inverter=SimpleNamespace(data=inv_data, last_update_success=True),
        ihm=None,
        ac22=None,
        derived=SimpleNamespace(battery_capacity=20.0),
        free_energy=None,
        pricing=None,
    )
    entry = make_entry()
    settings = PlannerSettings.from_options(
        {
            "planner_solar_start": "08:00:00",
            "planner_fallback_load_kw": 1.0,
            "planner_safety_buffer_soc": 5.0,
            "planner_forecast_remaining_today": "sensor.solcast_remaining",
        }
    )
    planner = BatteryPlanner(hass, entry, runtime, settings)
    tz = dt_util.get_default_time_zone()
    planner._update(now=datetime(2027, 1, 2, 2, 0, tzinfo=tz))

    assert planner.metrics is not None
    # 6 hours * 1.0 kW = 6.0 kWh load must NOT be zeroed by 45 kWh daytime solar.
    assert planner.metrics.predicted_overnight_load_kwh == pytest.approx(6.0, abs=0.1)
    assert planner.metrics.required_overnight_soc is not None
    assert planner.metrics.required_overnight_soc > 40.0


def test_planner_ignores_offline_coordinator_and_nan_forecasts(
    hass: HomeAssistant,
) -> None:
    """Offline coordinators return None load; NaN/inf external states are rejected."""
    hass.states.async_set("sensor.bad_fc", "nan", {"unit_of_measurement": "kWh"})
    assert read_forecast_entity_kwh(hass, "sensor.bad_fc") is None
    hass.states.async_set("sensor.inf_fc", "inf", {"unit_of_measurement": "kWh"})
    assert read_forecast_entity_kwh(hass, "sensor.inf_fc") is None

    inv_data = SimpleNamespace(get_float=lambda _k: 2500.0)
    runtime = SimpleNamespace(
        inverter=SimpleNamespace(data=inv_data, last_update_success=False),
        ihm=None,
        ac22=None,
        derived=SimpleNamespace(battery_capacity=20.0),
        free_energy=None,
        pricing=None,
    )
    planner = BatteryPlanner(
        hass, make_entry(), runtime, PlannerSettings.from_options({})
    )
    assert planner._house_load_kw() is None
    assert planner._daily_pv_kwh() is None

    hass.states.async_set("sensor.bad_price", "nan")
    tracker = PricingTracker(
        hass,
        make_entry(),
        runtime,
        PricingSettings.from_options(
            {"pricing_import_price_entity": "sensor.bad_price"}
        ),
    )
    assert tracker._read_external_rate("sensor.bad_price") is None


def test_diagnostics_scrub_hosts_longest_first_and_private_ipv4() -> None:
    """Longer IP prefixes must be redacted first and private IPv4 literals scrubbed."""
    short_ip = ".".join(("192", "168", "1", "2"))
    long_ip = ".".join(("192", "168", "1", "20"))
    other_ip = ".".join(("10", "0", "0", "42"))
    entry = make_entry(
        data={
            CONF_INVERTER_HOST: short_ip,
            CONF_IHM_ENABLED: True,
            CONF_IHM_HOST: long_ip,
        }
    )
    hosts = _entry_hosts(entry)
    assert hosts[0] == long_ip
    payload = {
        "err": f"Connect failed ('{long_ip}', 503) and ('{other_ip}', 502)",
        "nested": (f"{short_ip}:502",),
    }
    scrubbed = _scrub_hosts(payload, hosts)
    assert long_ip not in scrubbed["err"]
    assert "**REDACTED**0" not in scrubbed["err"]
    assert other_ip not in scrubbed["err"]
    assert scrubbed["nested"] == ("**REDACTED**:502",)


async def test_modbus_confirmed_spans_avoid_re_split_transient_outage() -> None:
    """Exact-span _confirmed tracking prevents a 10-poll outage after plan_reset."""
    hub = SungrowModbusHub(host="127.0.0.1", port=502, device_id=1)
    block = BLOCKS_BY_NAME["inv_identity"]
    full_ukey = (1, Table.INPUT, block.start, block.count)
    half1 = (1, Table.INPUT, block.start, 5)
    half2 = (1, Table.INPUT, block.start + 5, block.count - 5)
    hub._confirmed.add(half1)
    hub._confirmed.add(half2)
    # The full unsplit span was never confirmed, so rejecting it must split immediately.
    assert hub._is_transient_rejection(full_ukey) is False
    # Each confirmed half IS treated as transient on a single glitch.
    assert hub._is_transient_rejection(half1) is True


async def test_options_flow_rejects_conflicting_battery_units(
    hass: HomeAssistant, inverter: FakeDevice
) -> None:
    """Battery stack unit IDs cannot collide with each other or the inverter unit."""
    entry = make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    from custom_components.sungrow_ems.config_flow import _OPTION_DEFAULTS

    base_opts = {
        **_OPTION_DEFAULTS,
        "free_energy_enabled": False,
        "pricing_enabled": False,
        "planner_enabled": False,
        "control_enabled": False,
        "pvoutput_enabled": False,
    }
    bad = {
        **base_opts,
        CONF_BATTERY_UNIT: 1,  # matches inverter unit 1
        CONF_BATTERY_2_UNIT: 0,
    }
    res2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=bad
    )
    assert res2["type"] == "form"
    assert res2["errors"]["base"] == "battery_unit_conflict"

    bad_dup = {
        **base_opts,
        CONF_BATTERY_UNIT: 2,
        CONF_BATTERY_2_UNIT: 2,
    }
    res3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=bad_dup
    )
    assert res3["type"] == "form"
    assert res3["errors"]["base"] == "battery_unit_conflict"
    await hass.config_entries.async_unload(entry.entry_id)


def test_phase_loads_card_handles_exclude_ev_with_default_entities() -> None:
    """Phase Loads card must switch to house-power entities when exclude_ev is enabled."""
    js = CARDS_JS.read_text(encoding="utf-8")
    assert "isDefaultRaw" in js
    assert "_fetchSeq" in js
