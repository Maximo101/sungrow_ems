"""Tests for the optional battery & overnight load planner."""

from __future__ import annotations

from datetime import datetime, time as dt_time, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems.config_flow import _OPTION_DEFAULTS
from custom_components.sungrow_ems.const import (
    CONF_CONTROL_ENABLED,
    CONF_FREE_ENERGY_ENABLED,
    CONF_FREE_ENERGY_END,
    CONF_FREE_ENERGY_START,
    CONF_PLANNER_CALIBRATION_ENABLED,
    CONF_PLANNER_ENABLED,
    CONF_PLANNER_FALLBACK_LOAD_KW,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PLANNER_LEARNING_DAYS,
    CONF_PLANNER_LOW_SOLAR_KWH,
    CONF_PLANNER_SAFETY_BUFFER_SOC,
    CONF_PLANNER_SOLAR_START,
    CONF_PLANNER_WEEKEND_SPLIT,
    CONF_PRICING_ENABLED,
    CONF_PRICING_SPECIAL_END,
    CONF_PRICING_SPECIAL_START,
    CONF_PVOUTPUT_ENABLED,
    DOMAIN,
)
from custom_components.sungrow_ems.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)
from custom_components.sungrow_ems.planner import (
    REFILL_SOURCE_FREE_ENERGY,
    REFILL_SOURCE_PRICING_SPECIAL,
    REFILL_SOURCE_SOLAR,
    HourlyLoadProfile,
    SolarCalibrator,
    compute_planner_metrics,
    resolve_free_window_start,
    resolve_next_refill,
)

from .conftest import ENTRY_DATA, SERIAL, FakeDevice

LOAD_ID = "sensor.sungrow_ems_ihomemanager_predicted_overnight_load"
REQ_SOC_ID = "sensor.sungrow_ems_ihomemanager_required_overnight_soc"
SURPLUS_KWH_ID = "sensor.sungrow_ems_ihomemanager_exportable_battery_surplus"
SURPLUS_SOC_ID = "sensor.sungrow_ems_ihomemanager_exportable_surplus_soc"
SUNRISE_SOC_ID = "sensor.sungrow_ems_ihomemanager_estimated_sunrise_soc"

ALL_PLANNER_IDS = (
    LOAD_ID,
    REQ_SOC_ID,
    SURPLUS_KWH_ID,
    SURPLUS_SOC_ID,
    SUNRISE_SOC_ID,
)


def _planner_options(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        CONF_PLANNER_ENABLED: True,
        CONF_PLANNER_SOLAR_START: "07:30:00",
        CONF_PLANNER_SAFETY_BUFFER_SOC: 10.0,
        CONF_PLANNER_FALLBACK_LOAD_KW: 0.8,
        CONF_PLANNER_LEARNING_DAYS: 21,
        CONF_PLANNER_WEEKEND_SPLIT: True,
        CONF_PLANNER_LOW_SOLAR_KWH: 15.0,
        CONF_PLANNER_CALIBRATION_ENABLED: False,
    }
    base.update(overrides)
    return base


def _planner_entry(**overrides: object) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data=dict(ENTRY_DATA),
        options=_planner_options(**overrides),
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )


def test_hourly_load_profile_weekday_weekend_and_fallback() -> None:
    """EMA learner uses fallback until enough samples and splits weekday/weekend."""
    profile = HourlyLoadProfile()

    # No samples -> fallback rate.
    assert (
        profile.expected_kwh(20, is_weekend=False, fallback_kw=0.8, weekend_split=True)
        == 0.8
    )

    # Single sample still uses fallback (MIN_BUCKET_SAMPLES = 2).
    profile.record(20, 1.5, is_weekend=False, learning_days=21)
    assert (
        profile.expected_kwh(20, is_weekend=False, fallback_kw=0.8, weekend_split=True)
        == 0.8
    )

    # Second sample activates the learned EMA for weekday hour 20.
    profile.record(20, 1.5, is_weekend=False, learning_days=21)
    assert profile.expected_kwh(
        20, is_weekend=False, fallback_kw=0.8, weekend_split=True
    ) == pytest.approx(1.5, abs=1e-3)

    # Weekend hour 20 has 0 samples yet -> falls back to learned weekday bucket.
    assert profile.expected_kwh(
        20, is_weekend=True, fallback_kw=0.8, weekend_split=True
    ) == pytest.approx(1.5, abs=1e-3)

    # Learn weekend hour 20 at 2.4 kWh -> weekday and weekend diverge.
    profile.record(20, 2.4, is_weekend=True, learning_days=21)
    profile.record(20, 2.4, is_weekend=True, learning_days=21)
    assert profile.expected_kwh(
        20, is_weekend=False, fallback_kw=0.8, weekend_split=True
    ) == pytest.approx(1.5, abs=1e-3)
    assert profile.expected_kwh(
        20, is_weekend=True, fallback_kw=0.8, weekend_split=True
    ) == pytest.approx(2.4, abs=1e-3)

    # With weekend_split=False, both buckets blend by sample count (2x1.5 + 2x2.4)/4.
    assert profile.expected_kwh(
        20, is_weekend=False, fallback_kw=0.8, weekend_split=False
    ) == pytest.approx(1.95, abs=1e-3)

    # Predict partial-hour span across 20:30 -> 21:30 on a weekday:
    # 0.5 h * 1.5 (hour 20 learned) + 0.5 h * 0.8 (hour 21 fallback) = 1.15 kWh.
    tz = dt_util.get_default_time_zone()
    start = datetime(2026, 12, 14, 20, 30, 0, tzinfo=tz)  # Monday
    end = datetime(2026, 12, 14, 21, 30, 0, tzinfo=tz)
    assert profile.predict_load_kwh(
        start, end, fallback_kw=0.8, weekend_split=True
    ) == pytest.approx(1.15, abs=1e-3)

    # Round-trip serialisation.
    restored = HourlyLoadProfile.from_dict(profile.to_dict())
    assert restored.to_dict() == profile.to_dict()


def test_solar_calibrator_and_low_solar_refill_switching() -> None:
    """Calibrator updates at midnight, clamps ratio, and low solar switches to free window."""
    tz = dt_util.get_default_time_zone()
    cal = SolarCalibrator()

    # Day 1 morning forecast 30 kWh, actual end-of-day PV 24 kWh -> ratio 0.80.
    cal.observe(
        datetime(2026, 12, 14, 7, 0, 0, tzinfo=tz),
        forecast_today_kwh=30.0,
        actual_pv_kwh=2.0,
        learning_days=21,
    )
    cal.observe(
        datetime(2026, 12, 14, 19, 0, 0, tzinfo=tz),
        forecast_today_kwh=12.0,  # afternoon update ignored for morning snapshot
        actual_pv_kwh=24.0,
        learning_days=21,
    )
    assert cal.today_forecast_kwh == 30.0

    # Midnight rollover scores Day 1.
    cal.observe(
        datetime(2026, 12, 15, 0, 5, 0, tzinfo=tz),
        forecast_today_kwh=20.0,
        actual_pv_kwh=0.0,
        learning_days=21,
    )
    assert cal.samples == 1
    assert cal.ratio == pytest.approx(0.8, abs=1e-3)
    assert cal.apply(20.0, enabled=True) == pytest.approx(16.0, abs=1e-2)
    assert cal.apply(20.0, enabled=False) == pytest.approx(20.0, abs=1e-2)

    # Free-energy window discovery precedence.
    assert resolve_free_window_start(
        {CONF_FREE_ENERGY_ENABLED: True, CONF_FREE_ENERGY_START: "11:00:00"}
    ) == (dt_time(11, 0, 0), REFILL_SOURCE_FREE_ENERGY)
    assert resolve_free_window_start(
        {
            CONF_PRICING_ENABLED: True,
            CONF_PRICING_SPECIAL_START: "11:30:00",
            CONF_PRICING_SPECIAL_END: "14:00:00",
        }
    ) == (dt_time(11, 30, 0), REFILL_SOURCE_PRICING_SPECIAL)

    # Evening at 18:00: sufficient tomorrow solar (25 kWh >= 15) -> tomorrow 07:30.
    eve = datetime(2026, 12, 14, 18, 0, 0, tzinfo=tz)
    target_sunny = resolve_next_refill(
        eve,
        solar_start=dt_time(7, 30, 0),
        free_start=dt_time(11, 0, 0),
        free_source=REFILL_SOURCE_FREE_ENERGY,
        forecast_today_kwh=25.0,
        forecast_tomorrow_kwh=25.0,
        low_solar_kwh=15.0,
    )
    assert target_sunny.source == REFILL_SOURCE_SOLAR
    assert target_sunny.low_solar_active is False
    assert target_sunny.when == datetime(2026, 12, 15, 7, 30, 0, tzinfo=tz)

    # Evening at 18:00: low tomorrow solar (8 kWh < 15) -> tomorrow 11:00 free window.
    target_cloudy = resolve_next_refill(
        eve,
        solar_start=dt_time(7, 30, 0),
        free_start=dt_time(11, 0, 0),
        free_source=REFILL_SOURCE_FREE_ENERGY,
        forecast_today_kwh=25.0,
        forecast_tomorrow_kwh=8.0,
        low_solar_kwh=15.0,
    )
    assert target_cloudy.source == REFILL_SOURCE_FREE_ENERGY
    assert target_cloudy.low_solar_active is True
    assert target_cloudy.when == datetime(2026, 12, 15, 11, 0, 0, tzinfo=tz)

    # Morning at 08:30 on a low-solar day: targets today's 11:00 free window.
    morning = datetime(2026, 12, 15, 8, 30, 0, tzinfo=tz)
    target_morning = resolve_next_refill(
        morning,
        solar_start=dt_time(7, 30, 0),
        free_start=dt_time(11, 0, 0),
        free_source=REFILL_SOURCE_FREE_ENERGY,
        forecast_today_kwh=6.0,
        forecast_tomorrow_kwh=30.0,
        low_solar_kwh=15.0,
    )
    assert target_morning.source == REFILL_SOURCE_FREE_ENERGY
    assert target_morning.when == datetime(2026, 12, 15, 11, 0, 0, tzinfo=tz)


def test_planner_metrics_safety_buffer_usable_capacity_and_clamping() -> None:
    """Required SoC uses backup reserve + safety buffer + load / usable capacity."""
    # Capacity 40 kWh, Min SoC 5%, Max SoC 100% -> usable capacity = 38.0 kWh.
    # Backup reserve 6% + safety buffer 10% = 16% floor.
    # Load = 11.4 kWh -> 11.4 / 38.0 * 100 = 30.0% -> Required SoC = 46.0%.
    # Current SoC = 90% -> Surplus SoC = 44.0%, Surplus kWh = 38.0 * 0.44 = 16.72 kWh.
    # Estimated sunrise SoC = 90% - 30% = 60.0%.
    metrics = compute_planner_metrics(
        predicted_load_kwh=11.4,
        soc=90.0,
        capacity_kwh=40.0,
        min_soc=5.0,
        max_soc=100.0,
        backup_reserve_soc=6.0,
        safety_buffer_soc=10.0,
    )
    assert metrics.usable_capacity_kwh == 38.0
    assert metrics.required_overnight_soc == 46.0
    assert metrics.exportable_surplus_soc == 44.0
    assert metrics.exportable_battery_surplus_kwh == 16.72
    assert metrics.estimated_sunrise_soc == 60.0

    # Huge load clamps Required SoC to Max SoC (95%) and surplus to 0.
    clamped = compute_planner_metrics(
        predicted_load_kwh=80.0,
        soc=50.0,
        capacity_kwh=40.0,
        min_soc=5.0,
        max_soc=95.0,
        backup_reserve_soc=6.0,
        safety_buffer_soc=10.0,
    )
    assert clamped.required_overnight_soc == 95.0
    assert clamped.exportable_surplus_soc == 0.0
    assert clamped.exportable_battery_surplus_kwh == 0.0
    assert clamped.estimated_sunrise_soc == 0.0

    # Missing capacity -> SoC/surplus metrics stay None (never invented).
    missing = compute_planner_metrics(
        predicted_load_kwh=10.0,
        soc=80.0,
        capacity_kwh=None,
        min_soc=5.0,
        max_soc=100.0,
        backup_reserve_soc=6.0,
        safety_buffer_soc=10.0,
    )
    assert missing.predicted_overnight_load_kwh == 10.0
    assert missing.required_overnight_soc is None
    assert missing.exportable_battery_surplus_kwh is None


async def test_planner_live_learning_ev_exclusion_and_persistence(
    hass: HomeAssistant, inverter: FakeDevice, ihm: FakeDevice
) -> None:
    """EV charger power is excluded from learned house load and history persists across reload."""
    tz = dt_util.get_default_time_zone()
    # External solar forecast in Wh (8000 Wh = 8.0 kWh < 15 kWh threshold).
    hass.states.async_set(
        "sensor.solcast_forecast_tomorrow",
        "8000",
        {"unit_of_measurement": "Wh"},
    )

    entry = _planner_entry(
        **{
            CONF_FREE_ENERGY_ENABLED: True,
            CONF_FREE_ENERGY_START: "11:00:00",
            CONF_FREE_ENERGY_END: "14:00:00",
            CONF_PLANNER_FORECAST_TOMORROW: "sensor.solcast_forecast_tomorrow",
        }
    )
    entry.add_to_hass(hass)

    # Seed live battery & load registers:
    # Battery capacity (iHM 8147) = 38.6 kWh (scale 0.1 -> 386), SoC (13023) = 90.0% (900),
    # Min SoC (13059) = 5.0% (50), Max SoC (13058) = 100.0% (1000), Backup reserve (13100) = 6%.
    # iHM total load power (8159, S32 scale 0.01 kW) = 8.20 kW (7.0 kW EV + 1.2 kW house).
    # iHM EV charger power (8594, U32 scale 1 W) = 7000 W (7.00 kW).
    ihm.set("ihm_total_load_power", 820)
    ihm.set("ihm_ev_charger_power", 7000)

    t0 = datetime(2026, 12, 14, 19, 0, 0, tzinfo=tz)  # Monday 19:00
    with patch("custom_components.sungrow_ems.planner.dt_util.now", return_value=t0):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    planner = entry.runtime_data.planner
    assert planner is not None
    # Verify all 5 planner sensors exist and picked up the low-solar free-energy refill.
    load_state = hass.states.get(LOAD_ID)
    assert load_state is not None
    assert load_state.attributes["refill_source"] == REFILL_SOURCE_FREE_ENERGY
    assert load_state.attributes["low_solar_active"] is True
    assert load_state.attributes["forecast_tomorrow_kwh"] == 8.0
    for eid in ALL_PLANNER_IDS:
        assert hass.states.get(eid) is not None

    # Simulate polling every 2 minutes through hour 19 (19:00 -> 20:00) on two
    # weekdays so hour 19 reaches MIN_BUCKET_SAMPLES = 2 at ~1.2 kWh (not 8.2 kWh!).
    for day_offset in (0, 1):
        base = t0 + timedelta(days=day_offset)
        for minute in range(0, 62, 2):
            ts = base + timedelta(minutes=minute)
            planner._update(now=ts)
    await hass.async_block_till_done()

    assert planner.profile.weekday_counts[19] == 2
    assert planner.profile.weekday[19] == pytest.approx(1.2, abs=0.05)

    # Reloading flushes planner state on unload without a manual save: learned
    # hour 19 and calibrator state must survive restart.
    planner.calibrator.ratio = 0.85
    planner.calibrator.samples = 3
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    reloaded = entry.runtime_data.planner
    assert reloaded is not None
    assert reloaded.profile.weekday_counts[19] == 2
    assert reloaded.profile.weekday[19] == pytest.approx(1.2, abs=0.05)
    assert reloaded.calibrator.ratio == pytest.approx(0.85, abs=1e-3)
    assert reloaded.calibrator.samples == 3

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_planner_options_flow_and_cleanup_when_disabled(
    hass: HomeAssistant,
) -> None:
    """Enabling via options flow creates the 5 sensors; disabling cleans them up."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data=dict(ENTRY_DATA),
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Off by default -> no planner entities.
    assert entry.runtime_data.planner is None
    for eid in ALL_PLANNER_IDS:
        assert hass.states.get(eid) is None

    # Enable planner via options flow.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **_OPTION_DEFAULTS,
            CONF_FREE_ENERGY_ENABLED: False,
            CONF_PRICING_ENABLED: False,
            CONF_PLANNER_ENABLED: True,
            CONF_CONTROL_ENABLED: False,
            CONF_PVOUTPUT_ENABLED: False,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "planner"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_PLANNER_SOLAR_START: "07:15:00",
            CONF_PLANNER_SAFETY_BUFFER_SOC: 12.0,
            CONF_PLANNER_FALLBACK_LOAD_KW: 0.9,
            CONF_PLANNER_LEARNING_DAYS: 14,
            CONF_PLANNER_WEEKEND_SPLIT: True,
            CONF_PLANNER_FORECAST_TODAY: "sensor.solcast_today",
            CONF_PLANNER_FORECAST_TOMORROW: "sensor.solcast_tomorrow",
            CONF_PLANNER_LOW_SOLAR_KWH: 18.0,
            CONF_PLANNER_CALIBRATION_ENABLED: True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.runtime_data.planner is not None
    registry = er.async_get(hass)
    for eid in ALL_PLANNER_IDS:
        assert registry.async_get(eid) is not None

    # Disable planner -> entities removed, stored settings preserved.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **_OPTION_DEFAULTS,
            CONF_FREE_ENERGY_ENABLED: False,
            CONF_PRICING_ENABLED: False,
            CONF_PLANNER_ENABLED: False,
            CONF_CONTROL_ENABLED: False,
            CONF_PVOUTPUT_ENABLED: False,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.runtime_data.planner is None
    for eid in ALL_PLANNER_IDS:
        assert registry.async_get(eid) is None
    assert entry.options[CONF_PLANNER_SOLAR_START] == "07:15:00"
    assert entry.options[CONF_PLANNER_CALIBRATION_ENABLED] is True

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_device_diagnostics_separates_inverter_and_ihm(
    hass: HomeAssistant,
) -> None:
    """Inverter and iHM device diagnostics return distinct, redacted per-device payloads."""
    entry = _planner_entry(
        **{
            CONF_PLANNER_FORECAST_TODAY: "sensor.private_solcast_today",
            CONF_PLANNER_FORECAST_TOMORROW: "sensor.private_solcast_tomorrow",
        }
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    dev_reg = dr.async_get(hass)
    if hasattr(dev_reg, "async_get_device_by_identifier"):
        inv_dev = dev_reg.async_get_device_by_identifier(
            (DOMAIN, f"{SERIAL}_inverter"), entry.entry_id
        )
        ihm_dev = dev_reg.async_get_device_by_identifier(
            (DOMAIN, f"{SERIAL}_ihm"), entry.entry_id
        )
    else:
        inv_dev = dev_reg.async_get_device(identifiers={(DOMAIN, f"{SERIAL}_inverter")})
        ihm_dev = dev_reg.async_get_device(identifiers={(DOMAIN, f"{SERIAL}_ihm")})
    assert inv_dev is not None
    assert ihm_dev is not None

    inv_diag = await async_get_device_diagnostics(hass, entry, inv_dev)
    ihm_diag = await async_get_device_diagnostics(hass, entry, ihm_dev)
    entry_diag = await async_get_config_entry_diagnostics(hass, entry)

    assert inv_diag["device"]["role"] == "inverter"
    assert inv_diag["coordinator"]["device"] == "inverter"
    assert "derived" in inv_diag
    assert "planner" not in inv_diag
    assert inv_diag["entry"]["unique_id"] == "**REDACTED**"
    assert inv_diag["entry"]["options"][CONF_PLANNER_FORECAST_TODAY] == "**REDACTED**"
    assert (
        inv_diag["entry"]["options"][CONF_PLANNER_FORECAST_TOMORROW] == "**REDACTED**"
    )

    assert ihm_diag["device"]["role"] == "ihm"
    assert ihm_diag["coordinator"]["device"] == "ihm"
    assert ihm_diag["planner"] is not None
    assert "derived" not in ihm_diag
    assert ihm_diag["entry"]["options"][CONF_PLANNER_FORECAST_TODAY] == "**REDACTED**"

    assert "inverter" in entry_diag["coordinators"]
    assert "ihm" in entry_diag["coordinators"]
    assert entry_diag["planner"] is not None
    assert entry_diag["entry"]["options"][CONF_PLANNER_FORECAST_TODAY] == "**REDACTED**"

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_solar_calibrator_midnight_clock_skew_failsafe() -> None:
    """±5 min inverter clock drift around midnight never poisons calibration."""
    tz = dt_util.get_default_time_zone()
    cal = SolarCalibrator()

    # Day 1: morning forecast 60 kWh, end-of-day PV reaches 72 kWh (ratio 1.2).
    cal.observe(
        datetime(2026, 12, 19, 7, 0, 0, tzinfo=tz),
        forecast_today_kwh=60.0,
        actual_pv_kwh=1.5,
        learning_days=21,
    )
    cal.observe(
        datetime(2026, 12, 19, 20, 0, 0, tzinfo=tz),
        forecast_today_kwh=60.0,
        actual_pv_kwh=72.0,
        learning_days=21,
    )
    assert cal.today_actual_pv_kwh == 72.0

    # Fast inverter resets to 0.0 at 23:57:52 (2 min 8 s before HA midnight).
    # High-water mark must preserve 72.0 kWh instead of overwriting with 0.0.
    cal.observe(
        datetime(2026, 12, 19, 23, 57, 52, tzinfo=tz),
        forecast_today_kwh=60.0,
        actual_pv_kwh=0.0,
        learning_days=21,
    )
    assert cal.today_actual_pv_kwh == 72.0

    # Slow inverter on Day 2: at 00:02:00 HA has rolled over, but the inverter
    # still reports yesterday's 72.0 kWh before resetting. Calibration scores
    # Day 1 at 72/60 = 1.2, and the 00:00-00:04 grace window ignores the stale
    # 72.0 kWh so it does not latch into Day 2.
    cal.observe(
        datetime(2026, 12, 20, 0, 2, 0, tzinfo=tz),
        forecast_today_kwh=55.0,
        actual_pv_kwh=72.0,
        learning_days=21,
    )
    assert cal.samples == 1
    assert cal.ratio == pytest.approx(1.2, abs=1e-3)
    assert cal.today_actual_pv_kwh is None

    # After 00:05 the inverter has reset to 0.0 and Day 2 tracks normally.
    cal.observe(
        datetime(2026, 12, 20, 0, 5, 0, tzinfo=tz),
        forecast_today_kwh=55.0,
        actual_pv_kwh=0.0,
        learning_days=21,
    )
    assert cal.today_actual_pv_kwh == 0.0


def test_solar_calibrator_early_morning_dst_reset() -> None:
    """Late inverter reset at 01:00 (e.g. 1 h DST offset) clears carried-over PV."""
    tz = dt_util.get_default_time_zone()
    cal = SolarCalibrator(
        ratio=1.0,
        samples=1,
        today_date="2026-12-20",
        today_forecast_kwh=60.0,
        today_actual_pv_kwh=95.6,
    )
    # Day rolls over at 00:05, inverter still reports yesterday's 95.6 kWh (DST lag).
    cal.observe(
        datetime(2026, 12, 21, 0, 5, 0, tzinfo=tz),
        forecast_today_kwh=56.9,
        actual_pv_kwh=95.6,
        learning_days=21,
    )
    assert cal.today_actual_pv_kwh == 95.6

    # At 01:00:08 the inverter resets its daily PV counter to 0.0.
    changed = cal.observe(
        datetime(2026, 12, 21, 1, 0, 8, tzinfo=tz),
        forecast_today_kwh=56.9,
        actual_pv_kwh=0.0,
        learning_days=21,
    )
    assert changed is True
    assert cal.today_actual_pv_kwh == 0.0

    # Later in the morning today's real PV accumulates normally.
    cal.observe(
        datetime(2026, 12, 21, 10, 0, 0, tzinfo=tz),
        forecast_today_kwh=56.9,
        actual_pv_kwh=18.7,
        learning_days=21,
    )
    assert cal.today_actual_pv_kwh == 18.7


def test_compute_planner_metrics_applies_soh() -> None:
    """Overnight planner scales usable capacity by Battery SoH when available."""
    full = compute_planner_metrics(
        predicted_load_kwh=10.0,
        soc=80.0,
        capacity_kwh=44.8,
        min_soc=5.0,
        max_soc=100.0,
        backup_reserve_soc=6.0,
        safety_buffer_soc=10.0,
    )
    aged = compute_planner_metrics(
        predicted_load_kwh=10.0,
        soc=80.0,
        capacity_kwh=44.8,
        min_soc=5.0,
        max_soc=100.0,
        backup_reserve_soc=6.0,
        safety_buffer_soc=10.0,
        soh=90.0,
    )
    assert full.usable_capacity_kwh == round(44.8 * 0.95, 2)
    assert aged.usable_capacity_kwh == round(44.8 * 0.95 * 0.90, 2)
    assert aged.battery_soh == 90.0
    assert aged.required_overnight_soc is not None
    assert full.required_overnight_soc is not None
    assert aged.required_overnight_soc > full.required_overnight_soc
    assert aged.exportable_battery_surplus_kwh is not None
    assert full.exportable_battery_surplus_kwh is not None
    assert aged.exportable_battery_surplus_kwh < full.exportable_battery_surplus_kwh
