"""Tests for the optional electricity pricing & cost tracker."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import patch

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)

from custom_components.sungrow_ems.config_flow import _OPTION_DEFAULTS
from custom_components.sungrow_ems.const import (
    CONF_CONTROL_ENABLED,
    CONF_FREE_ENERGY_ENABLED,
    CONF_PRICING_DAILY_SUPPLY,
    CONF_PRICING_ENABLED,
    CONF_PRICING_FIT_DEFAULT,
    CONF_PRICING_FIT_PEAK_CAP,
    CONF_PRICING_FIT_PEAK_END,
    CONF_PRICING_FIT_PEAK_RATE,
    CONF_PRICING_FIT_PEAK_START,
    CONF_PRICING_OFFPEAK_END,
    CONF_PRICING_OFFPEAK_RATE,
    CONF_PRICING_OFFPEAK_START,
    CONF_PRICING_PEAK_END,
    CONF_PRICING_PEAK_RATE,
    CONF_PRICING_PEAK_START,
    CONF_PRICING_PEAK_WEEKDAYS_ONLY,
    CONF_PRICING_SHOULDER_RATE,
    CONF_PRICING_SPECIAL_CAP,
    CONF_PRICING_SPECIAL_END,
    CONF_PRICING_SPECIAL_RATE,
    CONF_PRICING_SPECIAL_START,
    CONF_PVOUTPUT_ENABLED,
    DOMAIN,
)
from custom_components.sungrow_ems.pricing import PricingSettings

from .conftest import ENTRY_DATA, SERIAL, FakeDevice

PRICE_ID = "sensor.sungrow_ems_ihomemanager_current_electricity_price"
FIT_ID = "sensor.sungrow_ems_ihomemanager_current_feed_in_tariff"
DAILY_IMPORT_ID = "sensor.sungrow_ems_ihomemanager_daily_import_cost"
DAILY_EXPORT_ID = "sensor.sungrow_ems_ihomemanager_daily_export_credit"
DAILY_NET_ID = "sensor.sungrow_ems_ihomemanager_daily_net_cost"
YESTERDAY_NET_ID = "sensor.sungrow_ems_ihomemanager_yesterday_net_cost"
TOTAL_COST_ID = "sensor.sungrow_ems_ihomemanager_total_electricity_cost"
TOTAL_CREDIT_ID = "sensor.sungrow_ems_ihomemanager_total_export_credit"

ALL_PRICING_IDS = (
    PRICE_ID,
    FIT_ID,
    DAILY_IMPORT_ID,
    DAILY_EXPORT_ID,
    DAILY_NET_ID,
    YESTERDAY_NET_ID,
    TOTAL_COST_ID,
    TOTAL_CREDIT_ID,
)


def _pricing_options(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        CONF_PRICING_ENABLED: True,
        CONF_PRICING_DAILY_SUPPLY: 1.00,
        CONF_PRICING_SHOULDER_RATE: 0.30,
        CONF_PRICING_PEAK_START: "16:00:00",
        CONF_PRICING_PEAK_END: "21:00:00",
        CONF_PRICING_PEAK_RATE: 0.50,
        CONF_PRICING_PEAK_WEEKDAYS_ONLY: True,
        CONF_PRICING_OFFPEAK_START: "22:00:00",
        CONF_PRICING_OFFPEAK_END: "07:00:00",
        CONF_PRICING_OFFPEAK_RATE: 0.15,
        CONF_PRICING_SPECIAL_START: "12:00:00",
        CONF_PRICING_SPECIAL_END: "14:00:00",
        CONF_PRICING_SPECIAL_RATE: 0.00,
        CONF_PRICING_SPECIAL_CAP: 10.0,
        CONF_PRICING_FIT_DEFAULT: 0.05,
        CONF_PRICING_FIT_PEAK_START: "17:00:00",
        CONF_PRICING_FIT_PEAK_END: "20:00:00",
        CONF_PRICING_FIT_PEAK_RATE: 0.12,
        CONF_PRICING_FIT_PEAK_CAP: 5.0,
    }
    base.update(overrides)
    return base


def _pricing_entry(**overrides: object) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data=dict(ENTRY_DATA),
        options=_pricing_options(**overrides),
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )


def test_tariff_boundaries_overnight_and_weekdays() -> None:
    """Verify window boundaries, overnight off-peak, weekday-only peak and caps."""
    settings = PricingSettings.from_options(_pricing_options())
    tz = dt_util.get_default_time_zone()

    # Monday (weekday): 2026-12-14 is a Monday.
    mon = lambda h, m, s=0: datetime(2026, 12, 14, h, m, s, tzinfo=tz)  # noqa: E731
    # Saturday (weekend): 2026-12-12 is a Saturday.
    sat = lambda h, m, s=0: datetime(2026, 12, 12, h, m, s, tzinfo=tz)  # noqa: E731

    # Overnight off-peak 22:00 -> 07:00.
    assert settings.import_rate_at(mon(21, 59, 59)) == (0.30, "shoulder")
    assert settings.import_rate_at(mon(22, 0, 0)) == (0.15, "off_peak")
    assert settings.import_rate_at(mon(2, 30, 0)) == (0.15, "off_peak")
    assert settings.import_rate_at(mon(6, 59, 59)) == (0.15, "off_peak")
    assert settings.import_rate_at(mon(7, 0, 0)) == (0.30, "shoulder")

    # Special/free window 12:00 -> 14:00 (under cap vs exceeded -> shoulder).
    assert settings.import_rate_at(mon(11, 59, 59), 0.0) == (0.30, "shoulder")
    assert settings.import_rate_at(mon(12, 0, 0), 0.0) == (0.00, "special")
    assert settings.import_rate_at(mon(13, 0, 0), 9.9) == (0.00, "special")
    assert settings.import_rate_at(mon(13, 0, 0), 10.0) == (0.30, "shoulder")
    assert settings.import_rate_at(mon(14, 0, 0), 0.0) == (0.30, "shoulder")

    # Peak window 16:00 -> 21:00 weekdays only.
    assert settings.import_rate_at(mon(15, 59, 59)) == (0.30, "shoulder")
    assert settings.import_rate_at(mon(16, 0, 0)) == (0.50, "peak")
    assert settings.import_rate_at(mon(20, 59, 59)) == (0.50, "peak")
    assert settings.import_rate_at(mon(21, 0, 0)) == (0.30, "shoulder")
    # Same time on Saturday falls through to shoulder.
    assert settings.import_rate_at(sat(18, 0, 0)) == (0.30, "shoulder")

    # Peak FiT 17:00 -> 20:00 (under cap vs exceeded -> default FiT).
    assert settings.export_rate_at(mon(16, 59, 59), 0.0) == (0.05, "default_fit")
    assert settings.export_rate_at(mon(17, 0, 0), 0.0) == (0.12, "peak_fit")
    assert settings.export_rate_at(mon(18, 0, 0), 4.9) == (0.12, "peak_fit")
    assert settings.export_rate_at(mon(18, 0, 0), 5.0) == (0.05, "default_fit")
    assert settings.export_rate_at(mon(20, 0, 0), 0.0) == (0.05, "default_fit")


async def test_pricing_capped_windows_and_midnight_rollover(
    hass: HomeAssistant, ihm: FakeDevice
) -> None:
    """Capped special/FiT windows split across cap, revert to default, and roll over at midnight."""
    hass.config.currency = "AUD"
    entry = _pricing_entry()
    entry.add_to_hass(hass)
    tz = dt_util.get_default_time_zone()

    # Day 1 at 12:30 (Monday, inside Special 12:00-14:00, rate 0.00, cap 10 kWh).
    t_special = datetime(2026, 12, 14, 12, 30, 0, tzinfo=tz)
    with patch(
        "custom_components.sungrow_ems.pricing.dt_util.now", return_value=t_special
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert hass.states.get(PRICE_ID).state == "0.0"
        assert hass.states.get(PRICE_ID).attributes["unit_of_measurement"] == "AUD/kWh"
        fit_state = hass.states.get(FIT_ID)
        assert fit_state.state == "0.05"
        assert fit_state.attributes["fit_default_rate"] == pytest.approx(0.05)
        assert fit_state.attributes["fit_peak_rate"] == pytest.approx(0.12)
        assert fit_state.attributes["fit_peak_cap_kwh"] == pytest.approx(5.0)
        assert fit_state.attributes["fit_peak_window"] == "17:00-20:00"
        assert float(hass.states.get(DAILY_NET_ID).state) == pytest.approx(1.00)
        assert float(hass.states.get(TOTAL_COST_ID).state) == pytest.approx(1.00)
        assert hass.states.get(YESTERDAY_NET_ID).state == STATE_UNAVAILABLE

        # Import 12.0 kWh inside special window (cap 10 kWh):
        # 10 kWh @ 0.00 + 2 kWh @ 0.30 (shoulder) = $0.60; rate reverts to 0.30.
        ihm.set("ihm_grid_import_energy", 123576)  # +12.0 kWh from 12345.6
        await entry.runtime_data.ihm.async_refresh()
        await hass.async_block_till_done()

        assert float(hass.states.get(PRICE_ID).state) == pytest.approx(0.30)
        assert (
            hass.states.get(
                "sensor.sungrow_ems_ihomemanager_current_tariff_period"
            ).state
            == "Shoulder"
        )
        assert float(hass.states.get(DAILY_IMPORT_ID).state) == pytest.approx(0.60)
        assert float(hass.states.get(DAILY_NET_ID).state) == pytest.approx(1.60)
        assert float(hass.states.get(TOTAL_COST_ID).state) == pytest.approx(1.60)

    # Day 1 at 18:00 (Monday, inside Peak FiT 17:00-20:00, rate 0.12, cap 5 kWh).
    t_peak_fit = datetime(2026, 12, 14, 18, 0, 0, tzinfo=tz)
    with patch(
        "custom_components.sungrow_ems.pricing.dt_util.now", return_value=t_peak_fit
    ):
        # Export 7.0 kWh (cap 5 kWh):
        # 5 kWh @ 0.12 ($0.60) + 2 kWh @ 0.05 ($0.10) = $0.70; FiT reverts to 0.05.
        ihm.set("ihm_grid_export_energy", 65502)  # +7.0 kWh from 6543.2
        await entry.runtime_data.ihm.async_refresh()
        await hass.async_block_till_done()

        assert float(hass.states.get(FIT_ID).state) == pytest.approx(0.05)
        assert (
            hass.states.get(
                "sensor.sungrow_ems_ihomemanager_current_tariff_period"
            ).state
            == "Peak"
        )
        assert float(hass.states.get(DAILY_EXPORT_ID).state) == pytest.approx(0.70)
        # Daily net = 1.00 supply + 0.60 import - 0.70 export = 0.90.
        assert float(hass.states.get(DAILY_NET_ID).state) == pytest.approx(0.90)
        assert float(hass.states.get(TOTAL_CREDIT_ID).state) == pytest.approx(0.70)

    # Day 2 at 00:01 (local midnight rollover).
    t_next_day = datetime(2026, 12, 15, 0, 1, 0, tzinfo=tz)
    with patch(
        "custom_components.sungrow_ems.pricing.dt_util.now", return_value=t_next_day
    ):
        entry.runtime_data.pricing._async_time_trigger(t_next_day)
        await hass.async_block_till_done()

        # Yesterday captured as $0.90; today resets to supply charge ($1.00).
        assert (
            hass.states.get(
                "sensor.sungrow_ems_ihomemanager_current_tariff_period"
            ).state
            == "Off-peak"
        )
        assert float(hass.states.get(YESTERDAY_NET_ID).state) == pytest.approx(0.90)
        assert float(hass.states.get(DAILY_IMPORT_ID).state) == pytest.approx(0.00)
        assert float(hass.states.get(DAILY_EXPORT_ID).state) == pytest.approx(0.00)
        assert float(hass.states.get(DAILY_NET_ID).state) == pytest.approx(1.00)
        # Cumulative total electricity cost added Day 2's $1.00 supply once -> $2.60.
        assert float(hass.states.get(TOTAL_COST_ID).state) == pytest.approx(2.60)
        assert float(hass.states.get(TOTAL_CREDIT_ID).state) == pytest.approx(0.70)


async def test_pricing_restore_across_restart(hass: HomeAssistant) -> None:
    """Persisted daily, yesterday, cumulative costs and caps survive an HA restart."""
    hass.config.currency = "AUD"
    tz = dt_util.get_default_time_zone()
    t_now = datetime(2026, 12, 14, 13, 0, 0, tzinfo=tz)

    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(DAILY_IMPORT_ID, "2.40"),
                {
                    "native_value": 2.40,
                    "native_unit_of_measurement": "AUD",
                    "daily_export_credit": 0.80,
                    "yesterday_net_cost": -0.45,
                    "total_electricity_cost": 15.40,
                    "total_export_credit": 4.20,
                    "special_used_kwh": 6.5,
                    "fit_peak_used_kwh": 1.2,
                    "last_import_source": 12345.6,
                    "last_export_source": 2345.6,
                    "period": "2026-12-14",
                    "supply_applied_date": "2026-12-14",
                },
            )
        ],
    )

    entry = _pricing_entry()
    entry.add_to_hass(hass)
    with patch("custom_components.sungrow_ems.pricing.dt_util.now", return_value=t_now):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert float(hass.states.get(DAILY_IMPORT_ID).state) == pytest.approx(2.40)
        assert float(hass.states.get(DAILY_EXPORT_ID).state) == pytest.approx(0.80)
        # Daily net = 1.00 supply + 2.40 - 0.80 = 2.60
        assert float(hass.states.get(DAILY_NET_ID).state) == pytest.approx(2.60)
        assert float(hass.states.get(YESTERDAY_NET_ID).state) == pytest.approx(-0.45)
        # Supply charge was already applied for 2026-12-14 -> not double-added!
        assert float(hass.states.get(TOTAL_COST_ID).state) == pytest.approx(15.40)
        assert float(hass.states.get(TOTAL_CREDIT_ID).state) == pytest.approx(4.20)


async def test_pricing_cleanup_when_disabled(hass: HomeAssistant) -> None:
    """Turning electricity pricing off removes all 8 entities from the registry."""
    entry = _pricing_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    reg = er.async_get(hass)
    for eid in ALL_PRICING_IDS:
        assert reg.async_get(eid) is not None

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRICING_ENABLED: False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    for eid in ALL_PRICING_IDS:
        assert reg.async_get(eid) is None


async def test_pricing_options_flow(hass: HomeAssistant) -> None:
    """Options flow shows the pricing step when enabled and persists all tariff fields."""
    entry = _pricing_entry(pricing_enabled=False)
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
            CONF_FREE_ENERGY_ENABLED: False,
            CONF_PRICING_ENABLED: True,
            CONF_CONTROL_ENABLED: False,
            CONF_PVOUTPUT_ENABLED: False,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "pricing"

    done = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {k: v for k, v in _pricing_options().items() if k != CONF_PRICING_ENABLED},
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["data"][CONF_PRICING_ENABLED] is True
    assert done["data"][CONF_PRICING_DAILY_SUPPLY] == 1.00
    assert done["data"][CONF_PRICING_PEAK_WEEKDAYS_ONLY] is True
    assert done["data"][CONF_PRICING_FIT_PEAK_CAP] == 5.0
