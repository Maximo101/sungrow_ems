"""Entity descriptions, derived calculators, translations and diagnostics."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems import sensor_types
from custom_components.sungrow_ems.binary_sensor import BINARY_SENSORS
from custom_components.sungrow_ems.derived import (
    DERIVED_SENSORS,
    DailyMeter,
    LeftRiemann,
    PowerAverager,
    SpikeFilter,
    _split_pct,
    battery_energy,
    battery_status,
    compute_derived,
    format_forced_charge_window,
    system_status,
)
from custom_components.sungrow_ems.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.sungrow_ems.registers import REGISTERS_BY_KEY, Table
from custom_components.sungrow_ems.sensor_types import SENSOR_DESCRIPTIONS, Kind

from .conftest import SERIAL

PACKAGE = Path(sensor_types.__file__).parent


def test_entity_counts() -> None:
    # 185 inverter+iHM + 25 AC22 + 7 battery + 7 battery_2 = 224 register sensors; 47 derived; 7 binary
    assert len(SENSOR_DESCRIPTIONS) == 224 == len(REGISTERS_BY_KEY)
    assert len(DERIVED_SENSORS) == 47
    assert len(BINARY_SENSORS) == 7
    keys = [d.key for d in (*SENSOR_DESCRIPTIONS, *DERIVED_SENSORS, *BINARY_SENSORS)]
    assert len(keys) == len(set(keys))


def test_every_kind_has_a_preset() -> None:
    reg = REGISTERS_BY_KEY["mb_battery_soc"]
    for kind in Kind:
        assert isinstance(sensor_types._preset(kind, reg), dict)
    with pytest.raises(ValueError):
        Kind("not_a_kind")


def test_device_class_unit_and_state_class_agree() -> None:
    for d in (*SENSOR_DESCRIPTIONS, *DERIVED_SENSORS):
        unit, dc, sc = d.native_unit_of_measurement, d.device_class, d.state_class
        if dc is SensorDeviceClass.ENERGY:
            assert unit == UnitOfEnergy.KILO_WATT_HOUR, d.key
            assert sc in (SensorStateClass.TOTAL_INCREASING, SensorStateClass.TOTAL), (
                d.key
            )
        elif dc is SensorDeviceClass.ENERGY_STORAGE:
            assert sc is SensorStateClass.MEASUREMENT, d.key
        elif dc is SensorDeviceClass.POWER:
            assert unit in (UnitOfPower.WATT, UnitOfPower.KILO_WATT), d.key
            assert sc is SensorStateClass.MEASUREMENT, d.key
        if sc is not None and dc not in (None, SensorDeviceClass.POWER_FACTOR):
            assert unit is not None, d.key
        if unit is None and dc is None:
            # Text, enum and bitfield sensors must not produce statistics,
            # except plain counts.
            assert sc is None or d.suggested_display_precision == 0, d.key


def test_numeric_precision_follows_the_register_scale() -> None:
    by_key = {d.key: d for d in SENSOR_DESCRIPTIONS}
    assert by_key["mb_battery_soc"].suggested_display_precision == 1
    assert by_key["mb_total_dc_power"].suggested_display_precision == 0
    assert by_key["mb_battery_capacity"].suggested_display_precision == 2


def test_ihm_power_is_published_in_watts() -> None:
    d = next(x for x in SENSOR_DESCRIPTIONS if x.key == "ihm_grid_active_power")
    assert d.native_unit_of_measurement == UnitOfPower.WATT
    assert d.value_fn is not None and d.value_fn(1.23, 123) == 1230


def test_settings_readback_is_diagnostic() -> None:
    """Holding registers are shown for information only."""
    for d in SENSOR_DESCRIPTIONS:
        if REGISTERS_BY_KEY[d.key].table is Table.HOLDING:
            assert d.entity_category is EntityCategory.DIAGNOSTIC, d.key


def test_daily_derived_totals_reset_at_midnight() -> None:
    for d in DERIVED_SENSORS:
        if d.state_class is SensorStateClass.TOTAL:
            assert d.daily_total, d.key


def test_translations_match_strings() -> None:
    strings = (PACKAGE / "strings.json").read_text(encoding="utf-8")
    assert json.loads(strings) == json.loads(
        (PACKAGE / "translations" / "en.json").read_text(encoding="utf-8")
    )
    assert "Phase 2" not in strings
    data = json.loads(strings)
    # Control is opt-in and says so where it is turned on.
    assert (
        "Off by default"
        in (data["options"]["step"]["init"]["data_description"]["control_enabled"])
    )
    for action in (
        "set_backup_reserve",
        "force_charge_start",
        "force_charge_cancel",
        "force_discharge_start",
        "force_discharge_cancel",
    ):
        assert action in data["services"]


def test_manifest() -> None:
    manifest = json.loads((PACKAGE / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "sungrow_ems"
    assert manifest["iot_class"] == "local_polling"
    assert manifest["config_flow"] is True
    assert manifest["requirements"] == ["pymodbus>=3.10.0"]


# -- derived calculators ------------------------------------------------------


def test_spike_filter_rejects_then_rebaselines() -> None:
    f = SpikeFilter(max_jump=50, rebaseline_count=3)
    assert f.update(1000.0) and f.value == 1000.0
    assert f.update(1001.5) and f.value == 1001.5
    assert not f.update(1001.0)  # small step back: ignored, no meter reset
    assert not f.update(0.0)  # at or below min_valid
    assert not f.update(99999.0) and f.rejected == 1  # single spike
    assert f.update(1002.0) and f.value == 1002.0
    assert not f.update(5000.0)
    assert not f.update(5000.5)
    assert f.update(5001.0) and f.value == 5001.0  # 3 consistent readings
    assert f.rebaselines == 1


def test_daily_meter_rolls_and_skips_jumps() -> None:
    m = DailyMeter(max_delta=50)
    day1, day2 = date(2026, 11, 14), date(2026, 11, 15)
    m.update(100.0, day1)
    assert m.update(102.5, day1) and m.value == 2.5
    m.update(500.0, day1)  # implausible step
    assert m.value == 2.5 and m.skipped == 1
    m.update(90.0, day1)  # source reset: re-based, nothing added
    assert m.value == 2.5
    assert m.update(91.0, day2)
    assert m.value == 1.0 and m.period == day2


def test_left_riemann_skips_long_gaps() -> None:
    r = LeftRiemann(max_gap=300)
    r.update(3600.0, 0.0)
    assert r.update(3600.0, 10.0)
    assert r.value == pytest.approx(0.01)  # 3.6 kW for 10 s
    r.update(3600.0, 10_000.0)  # outage: not integrated
    assert r.value == pytest.approx(0.01)


def test_split_pct_always_sums_to_100() -> None:
    assert _split_pct([28.2, 70.4, 1.4], 100.0) == [28, 71, 1]
    assert sum(_split_pct([1, 1, 1], 3)) == 100
    assert _split_pct([1, 2], 0) == [0, 0]


def test_system_status() -> None:
    assert system_status(None)[0] == "Offline / Unavailable"
    label, icon, attrs = system_status(0x0B)
    assert label == "PV & Battery Charging (Active Load)"
    assert icon == "mdi:battery-charging"
    assert attrs["core_code"] == 11
    assert system_status(0x05)[0] == "PV Generating / Battery Discharging"


# -- diagnostics --------------------------------------------------------------


def test_battery_status_prefers_the_power_flow_bits() -> None:
    assert battery_status(0b0010, 500.0) == "Charging"  # bit 1 wins over the sign
    assert battery_status(0b0100, None) == "Discharging"
    assert battery_status(0b1001, -2000.0) == "Idle"
    # Without the bits: sign of the power, with an idle band around zero.
    assert battery_status(None, -300.0) == "Charging"
    assert battery_status(None, 300.0) == "Discharging"
    assert battery_status(None, 20.0) == "Idle"
    assert battery_status(None, None) is None


def test_battery_energy_uses_the_soc_window_and_the_reserve() -> None:
    kwargs = {"min_soc": 5.0, "max_soc": 100.0, "reserve_soc": 6.0}
    on_grid = battery_energy(65.5, 38.4, off_grid=False, **kwargs)
    assert on_grid is not None
    assert on_grid.usable_capacity == pytest.approx(36.48)
    assert on_grid.stored == pytest.approx(36.48 * 0.655)
    assert on_grid.usable == pytest.approx(36.48 * 0.595)
    assert on_grid.to_full == pytest.approx(36.48 * 0.345)
    assert on_grid.floor == "backup_reserve"
    # Off grid the reserve is released.
    off_grid = battery_energy(65.5, 38.4, off_grid=True, **kwargs)
    assert off_grid is not None
    assert off_grid.usable == pytest.approx(off_grid.stored)
    assert off_grid.floor == "min_soc"
    # At or below the reserve nothing is usable on grid.
    low = battery_energy(4.0, 38.4, off_grid=None, **kwargs)
    assert low is not None and low.usable == 0
    # Limits unreadable: full rated capacity, flagged.
    unknown = battery_energy(
        50.0, 38.4, min_soc=None, max_soc=None, reserve_soc=None, off_grid=False
    )
    assert unknown is not None
    assert unknown.usable_capacity == pytest.approx(38.4)
    assert unknown.limits_known is False
    # No capacity or no SoC: nothing is made up.
    assert battery_energy(50.0, None, off_grid=False, **kwargs) is None
    assert battery_energy(None, 38.4, off_grid=False, **kwargs) is None


def _battery(power_w: float, flow: int, **kwargs: object) -> dict[str, object]:
    inv = {
        "mb_battery_soc": 65.5,
        "mb_battery_power": power_w,
        "mb_power_flow_status": flow,
        "mb_min_soc": 5.0,
        "mb_max_soc": 100.0,
        "mb_backup_reserve_soc": 6.0,
    }
    return compute_derived(inv, {}, {}, max_daily=200.0, capacity=38.4, **kwargs)


def test_battery_energy_two_stack_example() -> None:
    """38.6 kWh rated, Min SoC 5 %, Max SoC 100 %, Backup reserve 6 %."""
    limits = {"min_soc": 5.0, "max_soc": 100.0, "reserve_soc": 6.0}
    full = battery_energy(100.0, 38.6, off_grid=False, **limits)
    assert full is not None
    assert full.usable_capacity == pytest.approx(36.67)
    assert full.usable == pytest.approx(34.4698)
    assert full.to_full == 0
    # Off grid the reserve is released.
    backup = battery_energy(100.0, 38.6, off_grid=True, **limits)
    assert backup is not None and backup.usable == pytest.approx(36.67)
    # At the reserve nothing is left for daily use; 94 % of the window to refill.
    low = battery_energy(6.0, 38.6, off_grid=False, **limits)
    assert low is not None and low.usable == 0
    assert low.to_full == pytest.approx(36.67 * 0.94)


#: Live SH10RS + iHM values, 19/Nov/2026 12:25 (diagnostics download).
_LIVE_INV = {
    "mb_daily_pv_generation": 32.9,
    "mb_daily_battery_charge_from_pv": 12.7,
    "mb_daily_battery_charge": 12.7,
    "mb_daily_battery_discharge": 5.6,
    "mb_daily_export_from_pv": 0.0,  # meter is on the iHM: 13005 reads 0
}
_LIVE_METERS = {"daily_import": 0.8, "daily_export": 0.7}


def test_pv_split_uses_ihm_export_behind_an_ihm() -> None:
    out = compute_derived(_LIVE_INV, {}, _LIVE_METERS, max_daily=200.0, capacity=None)
    assert out["daily_export_pct"] == 2
    assert out["battery_charged_from_pv_pct"] == 39
    assert out["daily_consumption_from_pv_pct"] == 59
    assert out["daily_consumption_from_pv"] == 19.5
    # 32.9 + 0.8 - 0.7 - 12.7 + 5.6 (energy balance, no efficiency factor)
    assert out["daily_consumption"] == 25.9  # iSolarCloud: 25 kWh at 12:25
    assert out["self_sufficient"] == 25.1  # PV to home 19.5 + discharge 5.6
    assert out["self_sufficient_pct"] + out["purchased_pct"] == 100


def test_consumption_on_a_grid_charge_day() -> None:
    """20 Nov 2026: 18 kWh went from the grid into the battery.

    iHM load integral 58.39 kWh, iSolarCloud Load 61.3 (DC-side discharge).
    The old formula (only PV charging subtracted, discharge x 0.85) gave 74.89.
    """
    inv = {
        "mb_daily_pv_generation": 23.0,
        "mb_daily_battery_charge_from_pv": 11.8,
        "mb_daily_battery_charge": 29.8,
        "mb_daily_battery_discharge": 16.7,
        "mb_daily_export_from_pv": 0.0,
    }
    meters = {"daily_import": 49.7, "daily_export": 0.2}
    out = compute_derived(inv, {}, meters, max_daily=200.0, capacity=None)
    assert out["daily_battery_charge_from_grid"] == 18.0
    assert out["daily_consumption"] == 59.4
    # Bought for the home = 49.7 - 18.0 = 31.7; the rest is PV and battery.
    assert out["self_sufficient"] == 27.7
    assert out["self_sufficient_pct"] == 47
    assert out["purchased_pct"] == 53


def test_consumption_needs_total_charge() -> None:
    inv = {**_LIVE_INV}
    del inv["mb_daily_battery_charge"]
    out = compute_derived(inv, {}, _LIVE_METERS, max_daily=200.0, capacity=None)
    assert out["daily_consumption"] is None
    # The integrated charge meter is the fallback for 13040.
    out = compute_derived(
        inv,
        {},
        {**_LIVE_METERS, "daily_battery_charge_total": 12.7},
        max_daily=200.0,
        capacity=None,
    )
    assert out["daily_consumption"] == 25.9


def test_pv_split_uses_inverter_counter_without_ihm() -> None:
    inv = {**_LIVE_INV, "mb_daily_export_from_pv": 1.5}
    out = compute_derived(inv, {}, {}, max_daily=200.0, capacity=None)
    # 1.5 of 32.9 kWh PV went to the grid; no consumption without grid meters.
    assert out["daily_export_pct"] == 4  # 4.56 %, largest-remainder rounding
    assert out["daily_consumption_from_pv"] == 18.7
    assert out["daily_consumption"] is None


def test_charging_power_is_never_negative_zero() -> None:
    out = compute_derived(
        {"mb_battery_power": 0.0}, {}, {}, max_daily=200, capacity=None
    )
    assert str(out["battery_charging_power"]) == "0.0"
    assert str(out["battery_discharging_power"]) == "0.0"


def test_battery_time_estimates() -> None:
    charging = _battery(-3000.0, 0b0011)
    assert charging["battery_status"] == "Charging"
    assert charging["battery_usable_energy"] == 21.71
    assert charging["battery_time_to_full"] == 252  # 12.59 kWh at 3 kW
    assert charging["battery_time_to_empty"] is None

    discharging = _battery(2000.0, 0b1100)
    assert discharging["battery_time_to_full"] is None
    assert discharging["battery_time_to_empty"] == 651  # 21.71 kWh at 2 kW
    # Off grid the backup reserve counts as usable.
    off_grid = _battery(2000.0, 0b1100, off_grid=True)
    assert off_grid["battery_time_to_empty"] == 717
    # The smoothed power is used when given.
    smoothed = _battery(2000.0, 0b1100, average_battery_w=1000.0)
    assert smoothed["battery_time_to_empty"] == 1302
    # Too little power for an estimate.
    assert _battery(10.0, 0b0100)["battery_time_to_empty"] is None
    assert _battery(0.0, 0b0001)["battery_status"] == "Idle"


def test_power_averager_keeps_only_the_window() -> None:
    average = PowerAverager(window=120.0)
    assert average.mean is None
    average.update(1000.0, 0.0)
    average.update(3000.0, 60.0)
    assert average.mean == 2000.0
    average.update(None, 100.0)
    assert average.mean == 2000.0
    average.update(5000.0, 130.0)  # the sample at t=0 has left the window
    assert average.mean == 4000.0
    average.clear()
    assert average.mean is None


async def test_diagnostics_are_redacted(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(diag, default=str)
    assert SERIAL not in text
    assert "inverter.test" not in text and "ihm.test" not in text
    assert set(diag["coordinators"]) == {"inverter", "ihm"}
    assert diag["coordinators"]["inverter"]["values"]["mb_battery_soc"] == 65.5
    blocks = diag["coordinators"]["inverter"]["blocks"]
    assert blocks["inv_system"]["age_s"] is not None
    assert blocks["inv_system"]["refresh_interval"] is None
    assert blocks["inv_system"]["fail_streak"] == 0


def test_power_averager_is_time_weighted() -> None:
    """Irregular sample intervals are weighted by elapsed time, not sample count."""
    avg = PowerAverager(window=120.0)
    # 1000 W held for 100 s, then 3000 W burst at t=100 and t=101 (1 s).
    avg.update(1000.0, 0.0)
    avg.update(1000.0, 100.0)
    avg.update(3000.0, 101.0)
    # Trapezoidal integral: 1000*100 + 2000*1 = 102000 / 101 ≈ 1009.9 W
    # (unweighted mean would have been 1666.7 W).
    assert avg.mean is not None
    assert 1000.0 < avg.mean < 1020.0


def test_format_forced_charge_window() -> None:
    assert (
        format_forced_charge_window(11, 0, 14, 0, 100)
        == "11:00\u201314:00 \u2192 100 %"
    )
    assert format_forced_charge_window(0, 0, 0, 0, 0) == "Not set"
    assert format_forced_charge_window(None, 0, 14, 0, 100) is None


async def test_diagnostics_redacts_pvoutput_extended_and_payload(
    hass: HomeAssistant, aioclient_mock
) -> None:
    aioclient_mock.get(
        "https://pvoutput.org/service/r2/getsystem.jsp",
        text="Test,10000,230,1,200,Test,1,10000,Test,N,0,0,0,0,0,1",
        headers={"X-Rate-Limit-Limit": "300", "X-Rate-Limit-Remaining": "299"},
    )
    entry = MockConfigEntry(
        domain="sungrow_ems",
        title="Sungrow SH10RS",
        data={"inverter_host": "inverter.test", "ihm_enabled": False},
        options={
            "pvoutput_enabled": True,
            "pvoutput_api_key": "secret-api-key",
            "pvoutput_system_id": "99999",
            "pvoutput_tier": "donation",
            "pvoutput_v7": "sensor.my_private_entity",
        },
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(diag, default=str)
    assert "secret-api-key" not in text
    assert "sensor.my_private_entity" not in text
    assert diag["pvoutput"]["extended_entities"] == "**REDACTED**"
    assert diag["derived"]


async def test_derived_engine_midnight_clock_skew_failsafe(
    hass: HomeAssistant,
) -> None:
    """±5 min clock skew around midnight does not spike consumption or latch grid charge."""
    from datetime import datetime
    from unittest.mock import patch

    from homeassistant.util import dt as dt_util

    from custom_components.sungrow_ems.derived import (
        DAILY_EXPORT,
        DAILY_IMPORT,
        GRID_EXPORT_SAFE,
        GRID_IMPORT_SAFE,
    )

    tz = dt_util.get_default_time_zone()
    entry = MockConfigEntry(
        domain="sungrow_ems",
        title="Sungrow SH10RS",
        data={
            "inverter_host": "inverter.test",
            "ihm_enabled": True,
            "ihm_host": "ihm.test",
        },
        options={},
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    engine = entry.runtime_data.derived
    inv_coord = entry.runtime_data.inverter

    def _set_inv_daily(pv: float, chg: float, chg_pv: float, dis: float) -> None:
        assert inv_coord.data is not None
        vals = dict(inv_coord.data.values)
        vals["mb_daily_pv_generation"] = pv
        vals["mb_daily_battery_charge"] = chg
        vals["mb_daily_battery_charge_from_pv"] = chg_pv
        vals["mb_daily_battery_discharge"] = dis
        inv_coord.data = type(inv_coord.data)(
            values=vals,
            raw=inv_coord.data.raw,
            updated=inv_coord.data.updated,
            last_success=inv_coord.data.last_success,
            consecutive_failures=inv_coord.data.consecutive_failures,
            last_error=inv_coord.data.last_error,
            stale_blocks=inv_coord.data.stale_blocks,
            last_change=inv_coord.data.last_change,
        )

    # Seed Day 1 at 23:50 with realistic daily totals:
    # PV=40, Import=30, Export=10, BattChg=20 (PV=15 -> grid=5), BattDis=10
    # Daily consumption = 40 + 30 - 10 - 20 + 10 = 50.0 kWh.
    for key in (GRID_IMPORT_SAFE, GRID_EXPORT_SAFE, DAILY_IMPORT, DAILY_EXPORT):
        engine.mark_ready(key)
    day1_late = datetime(2026, 12, 19, 23, 50, 0, tzinfo=tz)
    engine.daily_import.period = day1_late.date()
    engine.daily_import.value = 30.0
    engine.daily_export.period = day1_late.date()
    engine.daily_export.value = 10.0
    _set_inv_daily(pv=40.0, chg=20.0, chg_pv=15.0, dis=10.0)
    with patch(
        "custom_components.sungrow_ems.derived.dt_util.now", return_value=day1_late
    ):
        engine._update()
    assert engine.values["daily_consumption"] == 50.0
    assert engine.values["daily_battery_charge_from_grid"] == 5.0

    # Case 1 (fast inverter): inverter resets to 0.0 at 23:57:52 while HA daily
    # import/export are still 30 / 10. Failsafe holds 50.0 kWh until 00:00.
    day1_skew = datetime(2026, 12, 19, 23, 57, 52, tzinfo=tz)
    _set_inv_daily(pv=0.0, chg=0.0, chg_pv=0.0, dis=0.0)
    with patch(
        "custom_components.sungrow_ems.derived.dt_util.now", return_value=day1_skew
    ):
        engine._update()
    assert engine.values["daily_consumption"] == 50.0
    assert engine.values["daily_battery_charge_from_grid"] == 5.0

    # Case 2 (slow inverter): HA rolls to Day 2 at 00:02:00 (import/export = 0),
    # while inverter still reports yesterday's totals (40, 20, 15, 10).
    # Failsafe zeroes carry-over and prevents _grid_charge_max from latching 5.0.
    day2_skew = datetime(2026, 12, 20, 0, 2, 0, tzinfo=tz)
    _set_inv_daily(pv=40.0, chg=20.0, chg_pv=15.0, dis=10.0)
    with patch(
        "custom_components.sungrow_ems.derived.dt_util.now", return_value=day2_skew
    ):
        engine._update()
    assert engine.values["daily_consumption"] == 0.0
    assert engine.values["daily_battery_charge_from_grid"] == 0.0

    # Once the inverter resets to 0.0 at 00:03:00 (or after 00:05:00), Day 2
    # starts cleanly at 0.0 with no latched grid-charge high-water mark.
    day2_reset = datetime(2026, 12, 20, 0, 3, 0, tzinfo=tz)
    _set_inv_daily(pv=0.0, chg=0.0, chg_pv=0.0, dis=0.0)
    with patch(
        "custom_components.sungrow_ems.derived.dt_util.now", return_value=day2_reset
    ):
        engine._update()
    assert engine.values["daily_consumption"] == 0.0
    assert engine.values["daily_battery_charge_from_grid"] == 0.0

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_battery_energy_scales_with_soh() -> None:
    """Battery State of Health (SoH) scales usable capacity and energy figures."""
    base = battery_energy(
        80.0,
        44.8,
        min_soc=5.0,
        max_soc=100.0,
        reserve_soc=6.0,
        off_grid=False,
    )
    assert base is not None
    assert base.soh is None
    assert base.soh_applied is False
    assert base.usable_capacity == pytest.approx(44.8 * 0.95)

    aged = battery_energy(
        80.0,
        44.8,
        min_soc=5.0,
        max_soc=100.0,
        reserve_soc=6.0,
        off_grid=False,
        soh=95.0,
    )
    assert aged is not None
    assert aged.soh == 95.0
    assert aged.soh_applied is True
    assert aged.usable_capacity == pytest.approx(44.8 * 0.95 * 0.95)
    assert aged.usable == pytest.approx(base.usable * 0.95)
    assert aged.stored == pytest.approx(base.stored * 0.95)
    assert aged.to_full == pytest.approx(base.to_full * 0.95)


def test_derived_mppt_phase_and_conversion_loss() -> None:
    """Derived per-MPPT power, per-phase AC power and inverter conversion loss."""
    out = compute_derived(
        {
            "mb_mppt1_voltage": 167.4,
            "mb_mppt1_current": 11.5,
            "mb_mppt2_voltage": 358.8,
            "mb_mppt2_current": 13.8,
            "mb_mppt3_voltage": 311.1,
            "mb_mppt3_current": 11.7,
            "mb_phase_a_voltage": 244.9,
            "mb_phase_a_current": 4.8,
            "mb_phase_b_voltage": 245.8,
            "mb_phase_b_current": 4.8,
            "mb_phase_c_voltage": 238.0,
            "mb_phase_c_current": 4.7,
            "mb_total_dc_power": 10577,
            "mb_battery_power": -6915,
            "mb_total_active_power": 3443,
            "mb_battery_soc": 98.0,
            "mb_battery_soh": 95.0,
            "mb_min_soc": 5.0,
            "mb_max_soc": 100.0,
            "mb_backup_reserve_soc": 6.0,
        },
        {},
        {},
        max_daily=200.0,
        capacity=44.8,
    )
    assert out["mppt1_power"] == round(167.4 * 11.5)
    assert out["mppt2_power"] == round(358.8 * 13.8)
    assert out["mppt3_power"] == round(311.1 * 11.7)
    assert out["mppt4_power"] is None
    assert out["phase_a_power"] == round(244.9 * 4.8)
    assert out["phase_b_power"] == round(245.8 * 4.8)
    assert out["phase_c_power"] == round(238.0 * 4.7)
    assert out["inverter_conversion_loss"] == 219
    assert out["battery_details"]["battery_usable_energy"]["battery_soh"] == 95.0
    assert out["battery_details"]["battery_usable_energy"]["soh_applied"] is True


def test_backup_phase_house_power_excludes_three_phase_ev() -> None:
    inv = {
        "mb_backup_phase_a_power": 9415,
        "mb_backup_phase_b_power": 2555,
        "mb_backup_phase_c_power": 5016,
    }
    # AC22 3-phase power (7260 W -> 2420 W/phase) is preferred over iHM EV power.
    out = compute_derived(
        inv,
        {"ihm_ev_charger_power": 3000},
        {},
        max_daily=200.0,
        capacity=44.8,
        ac22={"ac22_charging_power": 7260, "ac22_phase_mode": "Three phase"},
    )
    assert out["backup_phase_a_house_power"] == 6995
    assert out["backup_phase_b_house_power"] == 135
    assert out["backup_phase_c_house_power"] == 2596

    # Fallback to iHM EV power when AC22 is absent; clamps at 0.
    out_ihm = compute_derived(
        {"mb_backup_phase_a_power": 500, "mb_backup_phase_b_power": 1500},
        {"ihm_ev_charger_power": 3000},
        {},
        max_daily=200.0,
        capacity=44.8,
    )
    assert out_ihm["backup_phase_a_house_power"] == 0
    assert out_ihm["backup_phase_b_house_power"] == 500
    assert out_ihm["backup_phase_c_house_power"] is None

    # Single-phase AC22 is not subtracted (unknown phase assignment).
    out_single = compute_derived(
        inv,
        {},
        {},
        max_daily=200.0,
        capacity=44.8,
        ac22={"ac22_charging_power": 7260, "ac22_phase_mode": "Single phase"},
    )
    assert out_single["backup_phase_a_house_power"] == 9415
    assert out_single["backup_phase_b_house_power"] == 2555
    assert out_single["backup_phase_c_house_power"] == 5016


def test_backup_phase_energy_descriptions_are_three_phase_total_increasing() -> None:
    from custom_components.sungrow_ems.profiles import THREE_PHASE_KEYS

    by_key = {d.key: d for d in DERIVED_SENSORS}
    for phase in ("a", "b", "c"):
        for key in (
            f"backup_phase_{phase}_energy",
            f"backup_phase_{phase}_house_energy",
            f"daily_backup_phase_{phase}_energy",
        ):
            assert key in THREE_PHASE_KEYS
            desc = by_key[key]
            assert desc.entity_registry_enabled_default is False
            assert desc.device_class is SensorDeviceClass.ENERGY
            assert desc.state_class is SensorStateClass.TOTAL_INCREASING
            assert desc.native_unit_of_measurement == UnitOfEnergy.KILO_WATT_HOUR
        house_key = f"backup_phase_{phase}_house_power"
        assert house_key in THREE_PHASE_KEYS
        assert by_key[house_key].entity_registry_enabled_default is False


def test_backup_phase_house_energy_excludes_three_phase_ev(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from custom_components.sungrow_ems import derived as derived_mod
    from custom_components.sungrow_ems.derived import (
        BACKUP_PHASE_A_ENERGY,
        BACKUP_PHASE_A_HOUSE_ENERGY,
        BACKUP_PHASE_B_ENERGY,
        BACKUP_PHASE_B_HOUSE_ENERGY,
        BACKUP_PHASE_C_ENERGY,
        BACKUP_PHASE_C_HOUSE_ENERGY,
        DerivedEngine,
    )
    from custom_components.sungrow_ems.registers import Device

    clock = {"t": 1000.0}
    monkeypatch.setattr(
        derived_mod, "time", SimpleNamespace(monotonic=lambda: clock["t"])
    )

    def _coord(values: dict[str, object]) -> SimpleNamespace:
        return SimpleNamespace(
            last_update_success=True,
            data=SimpleNamespace(values=values, raw={}, updated={}),
            async_add_listener=lambda _cb: lambda: None,
        )

    inv = _coord(
        {
            "mb_backup_phase_a_power": 5000.0,
            "mb_backup_phase_b_power": 2000.0,
            "mb_backup_phase_c_power": 3000.0,
        }
    )
    ihm = _coord({"ihm_ev_charger_power": 3000.0})
    ac22 = _coord({"ac22_charging_power": 9000.0, "ac22_phase_mode": "Three phase"})
    entry = MockConfigEntry(domain="sungrow_ems", data={}, options={})

    engine = DerivedEngine(hass, entry, inv, ihm, ac22=ac22)  # type: ignore[arg-type]
    for key in (
        BACKUP_PHASE_A_ENERGY,
        BACKUP_PHASE_B_ENERGY,
        BACKUP_PHASE_C_ENERGY,
        BACKUP_PHASE_A_HOUSE_ENERGY,
        BACKUP_PHASE_B_HOUSE_ENERGY,
        BACKUP_PHASE_C_HOUSE_ENERGY,
    ):
        engine.mark_ready(key)

    # First sample establishes baseline; advance 180 s (0.05 h, < 300 s max_gap)
    # with 9 kW 3-phase EV (3 kW/phase).
    clock["t"] += 180.0
    engine._update(trigger=Device.INVERTER)

    # Raw backup energy: A = 0.25 kWh, B = 0.10 kWh, C = 0.15 kWh
    assert engine.meter_value(BACKUP_PHASE_A_ENERGY) == pytest.approx(0.25, abs=1e-4)
    assert engine.meter_value(BACKUP_PHASE_B_ENERGY) == pytest.approx(0.10, abs=1e-4)
    assert engine.meter_value(BACKUP_PHASE_C_ENERGY) == pytest.approx(0.15, abs=1e-4)

    # House energy minus 3 kW/phase: A = (5-3)*0.05 = 0.10 kWh, B = 0.0, C = 0.0
    assert engine.meter_value(BACKUP_PHASE_A_HOUSE_ENERGY) == pytest.approx(
        0.10, abs=1e-4
    )
    assert engine.meter_value(BACKUP_PHASE_B_HOUSE_ENERGY) == pytest.approx(
        0.0, abs=1e-4
    )
    assert engine.meter_value(BACKUP_PHASE_C_HOUSE_ENERGY) == pytest.approx(
        0.0, abs=1e-4
    )

    # Switch AC22 to single-phase: EV is no longer subtracted on next 180 s interval.
    ac22.data.values["ac22_phase_mode"] = "Single phase"
    engine._update(trigger=Device.INVERTER)
    clock["t"] += 180.0
    engine._update(trigger=Device.INVERTER)
    assert engine.meter_value(BACKUP_PHASE_A_HOUSE_ENERGY) == pytest.approx(
        0.35, abs=1e-4
    )
    assert engine.meter_value(BACKUP_PHASE_B_HOUSE_ENERGY) == pytest.approx(
        0.10, abs=1e-4
    )
    assert engine.meter_value(BACKUP_PHASE_C_HOUSE_ENERGY) == pytest.approx(
        0.15, abs=1e-4
    )
