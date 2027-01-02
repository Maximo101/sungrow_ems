"""Sensor platform for Sungrow EMS: raw register sensors, poll status, derived sensors,
and (only when the PVOutput uploader is enabled) PVOutput last upload and
PVOutput donation status."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorExtraStoredData,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import DOMAIN
from .controller import SungrowController
from .coordinator import SungrowEmsConfigEntry, SungrowEmsCoordinator
from .derived import (
    DailyMeterExtraStoredData,
    _f,
    _parse_date,
    async_build_derived_sensors,
)
from .entity import SungrowEmsEntity, SungrowNamedEntity, make_unique_id
from .force_charge import ForceChargeState
from .free_energy import (
    FREE_ENERGY_REMAINING_KEY,
    FREE_ENERGY_USED_KEY,
    FreeEnergyTracker,
)
from .planner import (
    PLANNER_ESTIMATED_SUNRISE_SOC_KEY,
    PLANNER_EXPORTABLE_SURPLUS_KWH_KEY,
    PLANNER_EXPORTABLE_SURPLUS_SOC_KEY,
    PLANNER_PREDICTED_OVERNIGHT_LOAD_KEY,
    PLANNER_REQUIRED_OVERNIGHT_SOC_KEY,
    PLANNER_SENSOR_KEYS,
    BatteryPlanner,
)
from .pricing import (
    PRICING_CURRENT_FIT_KEY,
    PRICING_CURRENT_IMPORT_PRICE_KEY,
    PRICING_CURRENT_TARIFF_PERIOD_KEY,
    PRICING_DAILY_EXPORT_CREDIT_KEY,
    PRICING_DAILY_IMPORT_COST_KEY,
    PRICING_DAILY_NET_COST_KEY,
    PRICING_SENSOR_KEYS,
    PRICING_TOTAL_ELECTRICITY_COST_KEY,
    PRICING_TOTAL_EXPORT_CREDIT_KEY,
    PRICING_YESTERDAY_NET_COST_KEY,
    TARIFF_PERIOD_LABELS,
    TARIFF_PERIOD_OPTIONS,
    PricingTracker,
)
from .profiles import THREE_PHASE_KEYS
from .pvoutput import PVOutputUploader
from .registers import Device
from .sensor_types import (
    METER_DEPENDENT_KEYS,
    SENSOR_DESCRIPTIONS,
    SungrowSensorEntityDescription,
)

PARALLEL_UPDATES = 0

PVOUTPUT_LAST_UPLOAD_KEY = "pvoutput_last_upload"
PVOUTPUT_DONATION_STATUS_KEY = "pvoutput_donation_status"
PVOUTPUT_SENSOR_KEYS = (PVOUTPUT_LAST_UPLOAD_KEY, PVOUTPUT_DONATION_STATUS_KEY)

#: Home Assistant state strings are limited to 255 characters.
_MAX_STATE_LENGTH = 255


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SungrowEmsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up raw, status and derived sensors."""
    runtime = entry.runtime_data
    entities: list[SensorEntity] = []
    has_ihm = runtime.ihm is not None
    three_phase = runtime.inverter.profile.three_phase

    for description in SENSOR_DESCRIPTIONS:
        coordinator = runtime.coordinator_for(description.device)
        if coordinator is None:
            continue
        if has_ihm and description.key in METER_DEPENDENT_KEYS:
            # The grid meter is on the iHM: these inverter registers read 0.
            description = replace(description, entity_registry_enabled_default=False)
        elif three_phase and description.key in THREE_PHASE_KEYS:
            # Three-phase model (SHxxT): phase B/C carry data.
            description = replace(description, entity_registry_enabled_default=True)
        entities.append(SungrowRegisterSensor(coordinator, description))

    for coordinator in runtime.coordinators:
        entities.append(SungrowPollStatusSensor(coordinator))

    entities.extend(async_build_derived_sensors(hass, entry))

    if runtime.controller is not None:
        entities.append(
            ForceChargeStateSensor(runtime.ihm or runtime.inverter, runtime.controller)
        )

    if runtime.free_energy is not None:
        fe_coord = runtime.ihm or runtime.inverter
        registry = er.async_get(hass)
        fe_anchor_id = registry.async_get_entity_id(
            "sensor", DOMAIN, make_unique_id(entry, FREE_ENERGY_USED_KEY)
        )
        fe_anchor_reg = registry.async_get(fe_anchor_id) if fe_anchor_id else None
        if fe_anchor_reg is not None and fe_anchor_reg.disabled:
            runtime.free_energy.restore(used_kwh=None, last_source=None, period=None)
        entities.append(FreeEnergyUsedSensor(fe_coord, runtime.free_energy))
        entities.append(FreeEnergyRemainingSensor(fe_coord, runtime.free_energy))
    else:
        registry = er.async_get(hass)
        for key in (FREE_ENERGY_USED_KEY, FREE_ENERGY_REMAINING_KEY):
            stale = registry.async_get_entity_id(
                "sensor", DOMAIN, make_unique_id(entry, key)
            )
            if stale is not None:
                registry.async_remove(stale)

    if runtime.pricing is not None:
        pr_coord = runtime.ihm or runtime.inverter
        registry = er.async_get(hass)
        anchor_id = registry.async_get_entity_id(
            "sensor", DOMAIN, make_unique_id(entry, PRICING_DAILY_IMPORT_COST_KEY)
        )
        anchor_reg = registry.async_get(anchor_id) if anchor_id else None
        if anchor_reg is not None and anchor_reg.disabled:
            runtime.pricing.restore(
                daily_import_cost=None,
                daily_export_credit=None,
                yesterday_net_cost=None,
                total_electricity_cost=None,
                total_export_credit=None,
                special_used_kwh=None,
                fit_peak_used_kwh=None,
                last_import_source=None,
                last_export_source=None,
                period=None,
                supply_applied_date=None,
            )
        entities.extend(
            (
                PricingDailyImportCostSensor(pr_coord, runtime.pricing),
                PricingDailyExportCreditSensor(pr_coord, runtime.pricing),
                PricingCurrentImportPriceSensor(pr_coord, runtime.pricing),
                PricingCurrentFitSensor(pr_coord, runtime.pricing),
                PricingCurrentTariffPeriodSensor(pr_coord, runtime.pricing),
                PricingDailyNetCostSensor(pr_coord, runtime.pricing),
                PricingYesterdayNetCostSensor(pr_coord, runtime.pricing),
                PricingTotalElectricityCostSensor(pr_coord, runtime.pricing),
                PricingTotalExportCreditSensor(pr_coord, runtime.pricing),
            )
        )
    else:
        registry = er.async_get(hass)
        for key in PRICING_SENSOR_KEYS:
            stale = registry.async_get_entity_id(
                "sensor", DOMAIN, make_unique_id(entry, key)
            )
            if stale is not None:
                registry.async_remove(stale)

    if runtime.planner is not None:
        pl_coord = runtime.ihm or runtime.inverter
        entities.extend(
            (
                PlannerPredictedOvernightLoadSensor(pl_coord, runtime.planner),
                PlannerRequiredOvernightSocSensor(pl_coord, runtime.planner),
                PlannerExportableSurplusKwhSensor(pl_coord, runtime.planner),
                PlannerExportableSurplusSocSensor(pl_coord, runtime.planner),
                PlannerEstimatedSunriseSocSensor(pl_coord, runtime.planner),
            )
        )
    else:
        registry = er.async_get(hass)
        for key in PLANNER_SENSOR_KEYS:
            stale = registry.async_get_entity_id(
                "sensor", DOMAIN, make_unique_id(entry, key)
            )
            if stale is not None:
                registry.async_remove(stale)

    if runtime.pvoutput is not None:
        entities.append(PVOutputLastUploadSensor(runtime.inverter, runtime.pvoutput))
        entities.append(
            PVOutputDonationStatusSensor(runtime.inverter, runtime.pvoutput)
        )
    else:
        # PVOutput switched off: drop the entities instead of leaving them
        # orphaned.
        registry = er.async_get(hass)
        for key in PVOUTPUT_SENSOR_KEYS:
            stale = registry.async_get_entity_id(
                "sensor", DOMAIN, make_unique_id(entry, key)
            )
            if stale is not None:
                registry.async_remove(stale)

    async_add_entities(entities)


class SungrowRegisterSensor(SungrowEmsEntity, SensorEntity):
    """One register, decoded and sentinel-filtered by the coordinator."""

    entity_description: SungrowSensorEntityDescription

    def __init__(
        self,
        coordinator: SungrowEmsCoordinator,
        description: SungrowSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key, str(description.name))
        self.entity_description = description

    @property
    def available(self) -> bool:
        """Unavailable only when the coordinator is down or the key was dropped
        (rejected by the device, or invalid for ``failure_threshold`` polls)."""
        data = self.coordinator.data
        return super().available and data is not None and self._key in data.values

    @property
    def native_value(self) -> StateType:
        data = self.coordinator.data
        if data is None:
            return None
        value = data.values.get(self._key)
        if value is None:
            return None
        if self.entity_description.value_fn is not None:
            return self.entity_description.value_fn(value, data.raw.get(self._key))
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        data = self.coordinator.data
        if fn is None or data is None or self._key not in data.values:
            return None
        return fn(data.values[self._key], data.raw.get(self._key)) or None


class SungrowPollStatusSensor(SungrowEmsEntity, SensorEntity):
    """Timestamp of the last successful poll, with failure counters.

    Stays available while the device is down so you can see how long it has
    been since the last good read. Disabled by default: it changes on every
    poll, which fills the Activity log and the recorder. The Connection binary
    sensor is the everyday health indicator.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # Counters that change every poll: shown live, kept out of the recorder.
    _unrecorded_attributes = frozenset(
        {
            "seconds_since_value_change",
            "last_poll_duration",
            "last_poll_requests",
            "requests_total",
            "timeouts_total",
            "reconnects_total",
        }
    )

    def __init__(self, coordinator: SungrowEmsCoordinator) -> None:
        name = "Last successful poll"
        super().__init__(coordinator, f"{coordinator.device}_last_poll", name)
        self.entity_description = SensorEntityDescription(
            key=f"{coordinator.device}_last_poll",
            name=name,
            entity_registry_enabled_default=False,
            icon="mdi:lan-connect"
            if coordinator.device is Device.INVERTER
            else "mdi:router-network",
        )

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> datetime | None:
        data = self.coordinator.data
        return data.last_success if data is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        coordinator = self.coordinator
        data = coordinator.data
        last = coordinator.last_read
        stats = coordinator.hub.stats
        last_change = data.last_change if data is not None else None
        return {
            "last_value_change": last_change.isoformat() if last_change else None,
            "seconds_since_value_change": round(data.age_of(last_change))
            if data is not None and last_change is not None
            else None,
            "consecutive_failures": coordinator.consecutive_failures,
            "failure_threshold": coordinator.failure_threshold,
            "last_error": data.last_error if data is not None else None,
            "stale_blocks": list(data.stale_blocks) if data is not None else [],
            "connected": coordinator.hub.connected,
            "last_poll_duration": round(last.duration, 2) if last is not None else None,
            "last_poll_requests": last.requests if last is not None else None,
            "requests_total": stats.requests,
            "timeouts_total": stats.timeouts,
            "reconnects_total": stats.connects,
        }


class PVOutputLastUploadSensor(SungrowNamedEntity, RestoreSensor):
    """Time of the last successful PVOutput upload (diagnostic).

    Only exists while the PVOutput uploader is enabled. The state changes only
    when an upload succeeds; the attributes describe the latest attempt, so a
    failing upload is visible without the state moving. The value survives a
    restart. Lives on the inverter device.
    """

    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:cloud-upload"
    # Change on every attempt: shown live, kept out of the recorder.
    _unrecorded_attributes = frozenset(
        {
            "last_attempt",
            "last_payload",
            "last_response",
            "uploads_ok",
            "uploads_failed",
            "rate_limit_remaining",
        }
    )

    def __init__(
        self, coordinator: SungrowEmsCoordinator, uploader: PVOutputUploader
    ) -> None:
        self._uploader = uploader
        self._attr_unique_id = make_unique_id(
            coordinator.config_entry, PVOUTPUT_LAST_UPLOAD_KEY
        )
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, "PVOutput last upload")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_sensor_data()
        if (
            self._uploader.last_success is None
            and last is not None
            and isinstance(last.native_value, datetime)
        ):
            self._uploader.last_success = last.native_value
        self.async_on_remove(self._uploader.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> datetime | None:
        return self._uploader.last_success

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        uploader = self._uploader
        result = uploader.last_result
        settings = uploader.settings
        return {
            "upload_mode": settings.upload_mode,
            "interval_minutes": uploader.interval if uploader.live else None,
            "daily_time": None if uploader.live else settings.daily_time.isoformat(),
            "tier": settings.tier,
            "last_status": result.status if result else None,
            "last_ok": result.ok if result else None,
            "last_attempt": result.attempted.isoformat() if result else None,
            "last_response": result.message if result else None,
            "last_payload": result.payload if result else None,
            "uploads_ok": uploader.uploads_ok,
            "uploads_failed": uploader.uploads_failed,
            "rate_limit_remaining": uploader.rate_remaining,
            "rate_limited_until": uploader.blocked_until.isoformat()
            if uploader.blocked_until
            else None,
        }


class PVOutputDonationStatusSensor(SungrowNamedEntity, SensorEntity):
    """Whether the PVOutput account is in donation mode (diagnostic).

    State: "Active" or "Not active", from the hourly request limit PVOutput
    returns with every answer (300 = donation, 60 = free). When PVOutput
    refuses donation-only values (v7-v12, b1-b5), for example after a
    donation has expired, the state is PVOutput's own error message until
    donation mode is active again. Unknown until the first answer.

    While donation is configured but not active, the uploader keeps sending
    the standard values without v7-v12 / b1-b5, so no data is lost.
    """

    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({"last_checked"})

    def __init__(
        self, coordinator: SungrowEmsCoordinator, uploader: PVOutputUploader
    ) -> None:
        self._uploader = uploader
        self._attr_unique_id = make_unique_id(
            coordinator.config_entry, PVOUTPUT_DONATION_STATUS_KEY
        )
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, "PVOutput donation status")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._uploader.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str | None:
        status = self._uploader.donation_status
        if status is None:
            return None
        return status[:_MAX_STATE_LENGTH]

    @property
    def icon(self) -> str:
        uploader = self._uploader
        if uploader.donation_error:
            return "mdi:alert-circle-outline"
        if uploader.donation_active:
            return "mdi:hand-heart"
        return "mdi:hand-heart-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        uploader = self._uploader
        settings = uploader.settings
        if not settings.donation:
            extended = "not configured"
        elif uploader.withhold_donation_params:
            extended = "withheld"
        else:
            extended = "sent"
        return {
            "configured_tier": settings.tier,
            "hourly_request_limit": uploader.rate_limit,
            "donation_values": extended,
            "error": uploader.donation_error,
            "last_checked": uploader.donation_checked.isoformat()
            if uploader.donation_checked
            else None,
        }


class ForceChargeStateSensor(SungrowNamedEntity, SensorEntity):
    """State of the forced charge/discharge state machine (control only).

    idle / charging / discharging / target_reached / aborted, with the session
    (direction, method, target, power, previous settings, deadline) and the
    reason it ended in the attributes.
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(
        self, coordinator: SungrowEmsCoordinator, controller: SungrowController
    ) -> None:
        self._controller = controller
        self._attr_unique_id = make_unique_id(
            coordinator.config_entry, "force_charge_state"
        )
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, "Force charge state")
        self._attr_options = [str(s) for s in ForceChargeState]

    @property
    def icon(self) -> str:
        if self._controller.force_charge.state is ForceChargeState.DISCHARGING:
            return "mdi:battery-arrow-down-outline"
        return "mdi:battery-charging-high"

    @property
    def available(self) -> bool:
        """Always available: the state is local, not read from a device."""
        return True

    @property
    def native_value(self) -> str:
        return str(self._controller.force_charge.state)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._controller.force_charge.attributes()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            self._controller.async_add_listener(self.async_write_ha_state)
        )


class FreeEnergyUsedSensor(SungrowNamedEntity, RestoreSensor):
    """Grid import accumulated inside today's free-energy window (kWh)."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:counter"
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"last_source"})

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: FreeEnergyTracker
    ) -> None:
        self._tracker = tracker
        self._attr_unique_id = make_unique_id(
            coordinator.config_entry, FREE_ENERGY_USED_KEY
        )
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, "Free energy used")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        used: float | None = None
        last_source: float | None = None
        period = None
        last_extra = await self.async_get_last_extra_data()
        if last_extra is not None:
            data = last_extra.as_dict()
            sensor_data = SensorExtraStoredData.from_dict(data)
            used = _f(sensor_data.native_value) if sensor_data is not None else None
            last_source = _f(data.get("last_source"))
            period = _parse_date(data.get("period"))
        self._tracker.restore(used_kwh=used, last_source=last_source, period=period)
        self.async_on_remove(self._tracker.add_listener(self.async_write_ha_state))

    @property
    def extra_restore_state_data(self) -> DailyMeterExtraStoredData:
        return DailyMeterExtraStoredData(
            native_value=self.native_value,
            native_unit_of_measurement=self.native_unit_of_measurement,
            last_source=self._tracker.last_source,
            period=self._tracker.period.isoformat() if self._tracker.period else None,
        )

    @property
    def available(self) -> bool:
        return self._tracker.is_ready

    @property
    def last_reset(self) -> datetime:
        return self._tracker.day_start

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return round(self._tracker.used_kwh, 3)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "window_start": self._tracker.settings.start.strftime("%H:%M"),
            "window_end": self._tracker.settings.end.strftime("%H:%M"),
            "last_source": self._tracker.last_source,
        }


class FreeEnergyRemainingSensor(SungrowNamedEntity, SensorEntity):
    """Remaining kWh before the configured free-energy daily cap is reached."""

    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:gauge"
    _attr_should_poll = False

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: FreeEnergyTracker
    ) -> None:
        self._tracker = tracker
        self._attr_unique_id = make_unique_id(
            coordinator.config_entry, FREE_ENERGY_REMAINING_KEY
        )
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, "Free energy remaining")

    @property
    def available(self) -> bool:
        return self._tracker.is_ready and self._tracker.remaining_kwh is not None

    @property
    def native_value(self) -> float | None:
        return self._tracker.remaining_kwh

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "cap_kwh": self._tracker.settings.cap_kwh
            if self._tracker.settings.cap_kwh > 0
            else None,
            "cap_reached": self._tracker.cap_reached,
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._tracker.add_listener(self.async_write_ha_state))


@dataclass
class PricingExtraStoredData(SensorExtraStoredData):
    """Persisted state for PricingTracker so costs and caps survive restarts."""

    daily_export_credit: float | None = None
    yesterday_net_cost: float | None = None
    total_electricity_cost: float | None = None
    total_export_credit: float | None = None
    special_used_kwh: float | None = None
    fit_peak_used_kwh: float | None = None
    last_import_source: float | None = None
    last_export_source: float | None = None
    period: str | None = None
    supply_applied_date: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            **super().as_dict(),
            "daily_export_credit": self.daily_export_credit,
            "yesterday_net_cost": self.yesterday_net_cost,
            "total_electricity_cost": self.total_electricity_cost,
            "total_export_credit": self.total_export_credit,
            "special_used_kwh": self.special_used_kwh,
            "fit_peak_used_kwh": self.fit_peak_used_kwh,
            "last_import_source": self.last_import_source,
            "last_export_source": self.last_export_source,
            "period": self.period,
            "supply_applied_date": self.supply_applied_date,
        }


class _PricingSensorBase(SungrowNamedEntity, RestoreSensor):
    """Shared base for electricity pricing & cost sensors."""

    _attr_should_poll = False

    def __init__(
        self,
        coordinator: SungrowEmsCoordinator,
        tracker: PricingTracker,
        key: str,
        name: str,
    ) -> None:
        self._tracker = tracker
        self._attr_unique_id = make_unique_id(coordinator.config_entry, key)
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, name)

    @property
    def available(self) -> bool:
        return self._tracker.is_ready

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._tracker.add_listener(self.async_write_ha_state))


class PricingCurrentImportPriceSensor(_PricingSensorBase):
    """Live electricity import price (currency/kWh) for the HA Energy dashboard."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 4
    _attr_icon = "mdi:currency-usd"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_CURRENT_IMPORT_PRICE_KEY,
            "Current electricity price",
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return f"{self._tracker.currency}/kWh"

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return self._tracker.current_import_price

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "tariff_period": self._tracker.current_import_period,
            "daily_supply_charge": self._tracker.settings.daily_supply_charge,
            "special_used_kwh": round(self._tracker.special_used_kwh, 3),
        }


class PricingCurrentFitSensor(_PricingSensorBase):
    """Live feed-in tariff rate (currency/kWh) for the HA Energy dashboard."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 4
    _attr_icon = "mdi:solar-power"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_CURRENT_FIT_KEY,
            "Current feed-in tariff",
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return f"{self._tracker.currency}/kWh"

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return self._tracker.current_fit_rate

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self._tracker.settings
        attrs: dict[str, Any] = {
            "tariff_period": self._tracker.current_fit_period,
            "fit_default_rate": round(s.fit_default_rate, 4),
            "fit_peak_used_kwh": round(self._tracker.fit_peak_used_kwh, 3),
        }
        if s.fit_peak_start != s.fit_peak_end and s.fit_peak_rate > 0:
            attrs["fit_peak_rate"] = round(s.fit_peak_rate, 4)
            attrs["fit_peak_cap_kwh"] = round(s.fit_peak_cap_kwh, 3)
            attrs["fit_peak_window"] = (
                f"{s.fit_peak_start.strftime('%H:%M')}-{s.fit_peak_end.strftime('%H:%M')}"
            )
        return attrs


class PricingCurrentTariffPeriodSensor(_PricingSensorBase):
    """Active electricity import tariff period (enum, logs transitions in Activity)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_icon = "mdi:clock-outline"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        self._attr_options = list(TARIFF_PERIOD_OPTIONS)
        super().__init__(
            coordinator,
            tracker,
            PRICING_CURRENT_TARIFF_PERIOD_KEY,
            "Current tariff period",
        )

    @property
    def native_value(self) -> str | None:
        if not self._tracker.is_ready:
            return None
        period = self._tracker.current_import_period
        return TARIFF_PERIOD_LABELS.get(period, "Shoulder")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "period_code": self._tracker.current_import_period,
            "import_price": self._tracker.current_import_price,
            "feed_in_tariff": self._tracker.current_fit_rate,
            "fit_period": self._tracker.current_fit_period,
        }


class PricingDailyImportCostSensor(_PricingSensorBase):
    """Today's electricity import cost (resets at local midnight); anchors restore."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:transmission-tower-import"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_DAILY_IMPORT_COST_KEY,
            "Daily import cost",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        daily_import: float | None = None
        daily_export: float | None = None
        yesterday_net: float | None = None
        total_cost: float | None = None
        total_credit: float | None = None
        special_used: float | None = None
        fit_peak_used: float | None = None
        last_import: float | None = None
        last_export: float | None = None
        period = None
        supply_date = None
        last_extra = await self.async_get_last_extra_data()
        if last_extra is not None:
            data = last_extra.as_dict()
            sensor_data = SensorExtraStoredData.from_dict(data)
            daily_import = (
                _f(sensor_data.native_value) if sensor_data is not None else None
            )
            daily_export = _f(data.get("daily_export_credit"))
            yesterday_net = _f(data.get("yesterday_net_cost"))
            total_cost = _f(data.get("total_electricity_cost"))
            total_credit = _f(data.get("total_export_credit"))
            special_used = _f(data.get("special_used_kwh"))
            fit_peak_used = _f(data.get("fit_peak_used_kwh"))
            last_import = _f(data.get("last_import_source"))
            last_export = _f(data.get("last_export_source"))
            period = _parse_date(data.get("period"))
            supply_date = _parse_date(data.get("supply_applied_date"))
        self._tracker.restore(
            daily_import_cost=daily_import,
            daily_export_credit=daily_export,
            yesterday_net_cost=yesterday_net,
            total_electricity_cost=total_cost,
            total_export_credit=total_credit,
            special_used_kwh=special_used,
            fit_peak_used_kwh=fit_peak_used,
            last_import_source=last_import,
            last_export_source=last_export,
            period=period,
            supply_applied_date=supply_date,
        )

    @property
    def extra_restore_state_data(self) -> PricingExtraStoredData:
        t = self._tracker
        return PricingExtraStoredData(
            native_value=self.native_value,
            native_unit_of_measurement=self.native_unit_of_measurement,
            daily_export_credit=round(t.daily_export_credit, 6),
            yesterday_net_cost=round(t.yesterday_net_cost, 6)
            if t.yesterday_net_cost is not None
            else None,
            total_electricity_cost=round(t.total_electricity_cost, 6),
            total_export_credit=round(t.total_export_credit, 6),
            special_used_kwh=round(t.special_used_kwh, 6),
            fit_peak_used_kwh=round(t.fit_peak_used_kwh, 6),
            last_import_source=t.last_import_source,
            last_export_source=t.last_export_source,
            period=t.period.isoformat() if t.period else None,
            supply_applied_date=t.supply_applied_date.isoformat()
            if t.supply_applied_date
            else None,
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return self._tracker.currency

    @property
    def last_reset(self) -> datetime:
        return self._tracker.day_start

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return round(self._tracker.daily_import_cost, 4)


class PricingDailyExportCreditSensor(_PricingSensorBase):
    """Today's electricity export credit (resets at local midnight)."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:transmission-tower-export"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_DAILY_EXPORT_CREDIT_KEY,
            "Daily export credit",
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return self._tracker.currency

    @property
    def last_reset(self) -> datetime:
        return self._tracker.day_start

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return round(self._tracker.daily_export_credit, 4)


class PricingDailyNetCostSensor(_PricingSensorBase):
    """Today's net electricity cost (supply + import - export; negative on credit days)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:cash-multiple"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_DAILY_NET_COST_KEY,
            "Daily net cost",
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return self._tracker.currency

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return round(self._tracker.daily_net_cost, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "daily_supply_charge": round(self._tracker.settings.daily_supply_charge, 4),
            "daily_import_cost": round(self._tracker.daily_import_cost, 2),
            "daily_export_credit": round(self._tracker.daily_export_credit, 2),
        }


class PricingYesterdayNetCostSensor(_PricingSensorBase):
    """Yesterday's final net electricity cost, captured at local midnight."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:calendar-today"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_YESTERDAY_NET_COST_KEY,
            "Yesterday net cost",
        )

    @property
    def available(self) -> bool:
        return self._tracker.is_ready and self._tracker.yesterday_net_cost is not None

    @property
    def native_unit_of_measurement(self) -> str:
        return self._tracker.currency

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready or self._tracker.yesterday_net_cost is None:
            return None
        return round(self._tracker.yesterday_net_cost, 2)


class PricingTotalElectricityCostSensor(_PricingSensorBase):
    """Cumulative electricity cost (daily supply + import) for long-term statistics."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:cash-minus"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_TOTAL_ELECTRICITY_COST_KEY,
            "Total electricity cost",
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return self._tracker.currency

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return round(self._tracker.total_electricity_cost, 4)


class PricingTotalExportCreditSensor(_PricingSensorBase):
    """Cumulative electricity export credit for long-term statistics."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:cash-plus"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, tracker: PricingTracker
    ) -> None:
        super().__init__(
            coordinator,
            tracker,
            PRICING_TOTAL_EXPORT_CREDIT_KEY,
            "Total export credit",
        )

    @property
    def native_unit_of_measurement(self) -> str:
        return self._tracker.currency

    @property
    def native_value(self) -> float | None:
        if not self._tracker.is_ready:
            return None
        return round(self._tracker.total_export_credit, 4)


# ---------------------------------------------------------------------------
# Battery & overnight load planner sensors (opt-in, purely local, read-only)
# ---------------------------------------------------------------------------


class _PlannerSensorBase(SungrowNamedEntity, SensorEntity):
    """Shared base for the optional overnight load planner sensors."""

    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset(
        {
            "hours_to_refill",
            "next_refill_time",
            "learned_hours",
            "learned_days",
            "weekend_split",
            "safety_buffer_soc",
            "usable_capacity_kwh",
            "forecast_today_kwh",
            "forecast_tomorrow_kwh",
            "forecast_remaining_today_kwh",
            "battery_soh",
            "calibration_enabled",
            "calibration_ratio",
            "calibration_samples",
        }
    )

    def __init__(
        self,
        coordinator: SungrowEmsCoordinator,
        planner: BatteryPlanner,
        key: str,
        name: str,
    ) -> None:
        self._planner = planner
        self._attr_unique_id = make_unique_id(coordinator.config_entry, key)
        self._attr_device_info = coordinator.device_info
        self._set_names(coordinator.device, name)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._planner.add_listener(self._async_planner_updated))

    @callback
    def _async_planner_updated(self) -> None:
        self.async_write_ha_state()


class PlannerPredictedOvernightLoadSensor(_PlannerSensorBase):
    """Expected household consumption (kWh) from now until the next refill."""

    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:home-lightning-bolt-outline"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, planner: BatteryPlanner
    ) -> None:
        super().__init__(
            coordinator,
            planner,
            PLANNER_PREDICTED_OVERNIGHT_LOAD_KEY,
            "Predicted overnight load",
        )

    @property
    def available(self) -> bool:
        return self._planner.metrics is not None

    @property
    def native_value(self) -> float | None:
        metrics = self._planner.metrics
        return None if metrics is None else metrics.predicted_overnight_load_kwh

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._planner.common_attributes()


class PlannerRequiredOvernightSocSensor(_PlannerSensorBase):
    """Minimum battery SoC (%) needed to cover overnight load plus safety buffer."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:battery-lock"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, planner: BatteryPlanner
    ) -> None:
        super().__init__(
            coordinator,
            planner,
            PLANNER_REQUIRED_OVERNIGHT_SOC_KEY,
            "Required overnight SoC",
        )

    @property
    def available(self) -> bool:
        metrics = self._planner.metrics
        return metrics is not None and metrics.required_overnight_soc is not None

    @property
    def native_value(self) -> float | None:
        metrics = self._planner.metrics
        return None if metrics is None else metrics.required_overnight_soc

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        metrics = self._planner.metrics
        return {
            **self._planner.common_attributes(),
            "backup_reserve_soc": (
                metrics.backup_reserve_soc if metrics is not None else None
            ),
            "max_soc": metrics.max_soc if metrics is not None else None,
        }


class PlannerExportableSurplusKwhSensor(_PlannerSensorBase):
    """Usable battery energy (kWh) safely above Required overnight SoC."""

    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:battery-arrow-up"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, planner: BatteryPlanner
    ) -> None:
        super().__init__(
            coordinator,
            planner,
            PLANNER_EXPORTABLE_SURPLUS_KWH_KEY,
            "Exportable battery surplus",
        )

    @property
    def available(self) -> bool:
        metrics = self._planner.metrics
        return (
            metrics is not None and metrics.exportable_battery_surplus_kwh is not None
        )

    @property
    def native_value(self) -> float | None:
        metrics = self._planner.metrics
        return None if metrics is None else metrics.exportable_battery_surplus_kwh

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        metrics = self._planner.metrics
        return {
            "required_overnight_soc": (
                metrics.required_overnight_soc if metrics is not None else None
            ),
            "exportable_surplus_soc": (
                metrics.exportable_surplus_soc if metrics is not None else None
            ),
            "usable_capacity_kwh": (
                metrics.usable_capacity_kwh if metrics is not None else None
            ),
        }


class PlannerExportableSurplusSocSensor(_PlannerSensorBase):
    """Battery SoC (%) safely above Required overnight SoC."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:battery-high"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, planner: BatteryPlanner
    ) -> None:
        super().__init__(
            coordinator,
            planner,
            PLANNER_EXPORTABLE_SURPLUS_SOC_KEY,
            "Exportable surplus SoC",
        )

    @property
    def available(self) -> bool:
        metrics = self._planner.metrics
        return metrics is not None and metrics.exportable_surplus_soc is not None

    @property
    def native_value(self) -> float | None:
        metrics = self._planner.metrics
        return None if metrics is None else metrics.exportable_surplus_soc


class PlannerEstimatedSunriseSocSensor(_PlannerSensorBase):
    """Projected battery SoC (%) at the next refill time."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:weather-sunset-up"

    def __init__(
        self, coordinator: SungrowEmsCoordinator, planner: BatteryPlanner
    ) -> None:
        super().__init__(
            coordinator,
            planner,
            PLANNER_ESTIMATED_SUNRISE_SOC_KEY,
            "Estimated sunrise SoC",
        )

    @property
    def available(self) -> bool:
        metrics = self._planner.metrics
        return metrics is not None and metrics.estimated_sunrise_soc is not None

    @property
    def native_value(self) -> float | None:
        metrics = self._planner.metrics
        return None if metrics is None else metrics.estimated_sunrise_soc

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._planner.common_attributes()
