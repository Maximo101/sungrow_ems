"""Regression tests for v0.2.8 features, bug fixes and opt-in controls."""

from __future__ import annotations

from datetime import datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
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
    CONF_PLANNER_ENABLED,
    CONF_PLANNER_FORECAST_REMAINING_TODAY,
    CONF_PRICING_ENABLED,
    CONF_PRICING_FIT_DEFAULT,
    CONF_PRICING_FIT_ENTITY,
    CONF_PRICING_IMPORT_PRICE_ENTITY,
    DOMAIN,
    UNIQUE_ID_SUFFIX,
)
from custom_components.sungrow_ems.diagnostics import (
    async_get_config_entry_diagnostics,
    compute_plausibility_checks,
)
from custom_components.sungrow_ems.planner import compute_planner_metrics
from custom_components.sungrow_ems.profiles import ModelFamily, profile_for

from .conftest import SERIAL, FakeDevice


async def test_battery_pack_device_and_cleanup(
    hass: HomeAssistant, inverter: FakeDevice, ihm: FakeDevice
) -> None:
    """Optional Battery Pack device shares inverter hub on its own unit ID."""
    # Seed battery pack registers (10741-10749) on the inverter FakeDevice
    # (FakeClient routes port 502 -> inverter fixture regardless of unit ID).
    inverter.set("bat_voltage", 3950)  # 395.0 V
    inverter.set("bat_current", -100)  # -10.0 A (S16)
    inverter.set("bat_temperature", 245)  # 24.5 C
    inverter.set("bat_soc", 850)  # 85.0 %
    inverter.set("bat_soh", 98)  # 98 % (scale 1)
    inverter.set("bat_total_charge", 1000)  # 100.0 kWh
    inverter.set("bat_total_discharge", 900)  # 90.0 kWh

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=SERIAL,
        title="Sungrow SH10RS",
        data={
            CONF_INVERTER_HOST: "inverter.test",
            CONF_INVERTER_PORT: 502,
            CONF_INVERTER_DEVICE_ID: 1,
            CONF_IHM_ENABLED: True,
            CONF_IHM_HOST: "ihm.test",
            CONF_IHM_PORT: 503,
            CONF_IHM_DEVICE_ID: 247,
        },
        options={CONF_BATTERY_UNIT: 2, CONF_BATTERY_2_UNIT: 3},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.runtime_data.battery is not None
    assert entry.runtime_data.battery_2 is not None
    # Both stacks share the inverter hub — never open a second TCP hub to WiNet-S.
    assert entry.runtime_data.battery.hub is entry.runtime_data.inverter.hub
    assert entry.runtime_data.battery_2.hub is entry.runtime_data.inverter.hub
    assert entry.runtime_data.battery.device_id == 2
    assert entry.runtime_data.battery_2.device_id == 3
    assert hass.states.get("sensor.sungrow_ems_battery_voltage").state == "395.0"
    assert hass.states.get("sensor.sungrow_ems_battery_current").state == "-10.0"
    assert hass.states.get("sensor.sungrow_ems_battery_soc").state == "85.0"
    assert hass.states.get("sensor.sungrow_ems_battery_health").state == "98"
    assert hass.states.get("sensor.sungrow_ems_battery_2_voltage").state == "395.0"
    assert hass.states.get("sensor.sungrow_ems_battery_2_health").state == "98"
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert {"Battery", "Battery 2"} <= {d.name for d in devices}

    # Disabling both (0) removes stale battery entities on reload.
    hass.config_entries.async_update_entry(
        entry, options={CONF_BATTERY_UNIT: 0, CONF_BATTERY_2_UNIT: 0}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.battery is None
    assert entry.runtime_data.battery_2 is None
    reg = er.async_get(hass)
    assert reg.async_get("sensor.sungrow_ems_battery_voltage") is None
    assert reg.async_get("sensor.sungrow_ems_battery_2_voltage") is None


async def test_ac22_plausibility_check_and_redaction(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """8th plausibility check compares AC22 power vs iHM EV power; new options redacted."""
    res = compute_plausibility_checks(
        {
            "mb_battery_voltage": 380.0,
            "mb_battery_current": 10.0,
            "mb_battery_power": 3800.0,
        },
        {"ihm_ev_charger_power": 7200.0},
        {"ac22_charging_power": 7150.0},
    )
    assert res["checks"]["ac22_vs_ihm_ev_power"]["status"] == "ok"

    mismatch = compute_plausibility_checks(
        {},
        {"ihm_ev_charger_power": 7200.0},
        {"ac22_charging_power": 2000.0},
    )
    assert mismatch["checks"]["ac22_vs_ihm_ev_power"]["status"] == "mismatch"

    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_PRICING_ENABLED: True,
            CONF_PRICING_IMPORT_PRICE_ENTITY: "sensor.secret_import_price",
            CONF_PRICING_FIT_ENTITY: "sensor.secret_fit_rate",
            CONF_PLANNER_ENABLED: True,
            CONF_PLANNER_FORECAST_REMAINING_TODAY: "sensor.secret_solcast_rem",
        },
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    opts = diag["entry"]["options"]
    assert opts[CONF_PRICING_IMPORT_PRICE_ENTITY] == "**REDACTED**"
    assert opts[CONF_PRICING_FIT_ENTITY] == "**REDACTED**"
    assert opts[CONF_PLANNER_FORECAST_REMAINING_TODAY] == "**REDACTED**"


async def test_dynamic_and_negative_pricing(
    hass: HomeAssistant, entry: MockConfigEntry, ihm: FakeDevice
) -> None:
    """External import/FiT entities and negative FiT keep totals monotonic."""
    hass.states.async_set("sensor.amber_import", "0.45")
    hass.states.async_set("sensor.amber_fit", "-0.10")
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_PRICING_ENABLED: True,
            CONF_PRICING_IMPORT_PRICE_ENTITY: "sensor.amber_import",
            CONF_PRICING_FIT_ENTITY: "sensor.amber_fit",
            CONF_PRICING_FIT_DEFAULT: -0.05,
        },
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    tracker = entry.runtime_data.pricing
    assert tracker is not None
    assert tracker.current_import_price == 0.45
    assert tracker.current_import_period == "dynamic"
    assert tracker.current_fit_rate == -0.10
    assert tracker.current_fit_period == "dynamic_fit"
    assert (
        hass.states.get("sensor.sungrow_ems_ihomemanager_current_tariff_period").state
        == "Dynamic"
    )

    # Exporting 2 kWh at -0.10 $/kWh debits net cost by +$0.20 without making
    # total_export_credit go backwards.
    before_credit = tracker.total_export_credit
    before_cost = tracker.total_electricity_cost
    tracker._apply_export_delta(datetime(2026, 12, 25, 13, 0), 2.0)
    assert tracker.daily_export_credit == pytest.approx(-0.20)
    assert tracker.total_export_credit == pytest.approx(before_credit)
    assert tracker.total_electricity_cost == pytest.approx(before_cost + 0.20)


async def test_planner_remaining_solar_and_reset_action(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Remaining-today solar credits afternoon load; reset action clears EMA."""
    metrics_no_rem = compute_planner_metrics(
        predicted_load_kwh=10.0,
        soc=80.0,
        capacity_kwh=40.0,
        min_soc=0.0,
        max_soc=100.0,
        backup_reserve_soc=10.0,
        safety_buffer_soc=10.0,
    )
    metrics_with_rem = compute_planner_metrics(
        predicted_load_kwh=10.0,
        soc=80.0,
        capacity_kwh=40.0,
        min_soc=0.0,
        max_soc=100.0,
        backup_reserve_soc=10.0,
        safety_buffer_soc=10.0,
        remaining_solar_kwh=6.0,
    )
    assert (
        metrics_with_rem.required_overnight_soc < metrics_no_rem.required_overnight_soc
    )
    assert metrics_with_rem.estimated_sunrise_soc > metrics_no_rem.estimated_sunrise_soc

    hass.states.async_set(
        "sensor.solcast_rem_today", "4.5", {"unit_of_measurement": "kWh"}
    )
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_PLANNER_ENABLED: True,
            CONF_PLANNER_FORECAST_REMAINING_TODAY: "sensor.solcast_rem_today",
        },
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    planner = entry.runtime_data.planner
    assert planner is not None
    assert planner.calibrated_forecast_remaining_today_kwh == 4.5
    planner.profile.record(20, 1.5, is_weekend=False, learning_days=21)
    assert planner.profile.total_samples == 1

    await hass.services.async_call(
        DOMAIN,
        "planner_reset_profile",
        {"reset_calibration": True},
        blocking=True,
    )
    assert planner.profile.total_samples == 0
    assert planner.calibrator.samples == 0


async def test_retired_unverified_control_entities_removed_on_setup(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Retired export-limit and AC22 control entities are cleaned up on upgrade."""
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={CONF_CONTROL_ENABLED: True})
    registry = er.async_get(hass)
    retired = (
        ("number", "export_limit_ratio_control"),
        ("number", "ac22_charge_current_control"),
        ("select", "export_limit_mode_control"),
        ("select", "ac22_start_mode_control"),
        ("select", "ac22_start_on_plug_in_control"),
    )
    created_ids = [
        registry.async_get_or_create(
            platform,
            DOMAIN,
            f"{entry.entry_id}_{key}{UNIQUE_ID_SUFFIX}",
            config_entry=entry,
        ).entity_id
        for platform, key in retired
    ]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    for entity_id in created_ids:
        assert registry.async_get(entity_id) is None


def test_ch2_meter_profile_gate() -> None:
    """Channel 2 meter is read on SH-T / SH-RT / SH-CX and skipped on SH-RS / RL / TL."""
    assert "inv_ch2_meter" not in profile_for(0xE26).skip_blocks  # SH20T
    assert "inv_ch2_meter" in profile_for(0xD1B).skip_blocks  # SH10RS
    assert profile_for(0xE26).family is ModelFamily.SH_T
