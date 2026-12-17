"""Diagnostics for Sungrow EMS (Settings > Devices & services > Download diagnostics)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import (
    CONF_IHM_HOST,
    CONF_INVERTER_HOST,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PVOUTPUT_API_KEY,
    CONF_PVOUTPUT_SYSTEM_ID,
    DOMAIN,
)
from .coordinator import SungrowEmsConfigEntry, SungrowEmsCoordinator
from .registers import Device

TO_REDACT = {
    CONF_INVERTER_HOST,
    CONF_IHM_HOST,
    "host",
    "unique_id",
    "mb_serial_number",
    CONF_PVOUTPUT_API_KEY,
    CONF_PVOUTPUT_SYSTEM_ID,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    "extended_entities",
    "payload",
    "pvoutput_v7",
    "pvoutput_v8",
    "pvoutput_v9",
    "pvoutput_v10",
    "pvoutput_v11",
    "pvoutput_v12",
    "v7",
    "v8",
    "v9",
    "v10",
    "v11",
    "v12",
}


def _coordinator_payload(coordinator: SungrowEmsCoordinator) -> dict[str, Any]:
    data = coordinator.data
    return {
        **coordinator.diagnostics(),
        "values": dict(data.values) if data is not None else {},
        "raw": dict(data.raw) if data is not None else {},
    }


def _entry_payload(entry: SungrowEmsConfigEntry) -> dict[str, Any]:
    return {
        "version": f"{entry.version}.{entry.minor_version}",
        "unique_id": entry.unique_id,
        "data": dict(entry.data),
        "options": dict(entry.options),
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SungrowEmsConfigEntry
) -> dict[str, Any]:
    """Entry settings, poll health and the latest decoded values, redacted."""
    runtime = entry.runtime_data
    coordinators: dict[str, Any] = {
        str(coordinator.device): _coordinator_payload(coordinator)
        for coordinator in runtime.coordinators
    }
    payload = {
        "entry": _entry_payload(entry),
        "coordinators": coordinators,
        "derived": dict(runtime.derived.values) if runtime.derived else {},
        "free_energy": runtime.free_energy.diagnostics()
        if runtime.free_energy
        else None,
        "pricing": runtime.pricing.diagnostics() if runtime.pricing else None,
        "planner": runtime.planner.diagnostics() if runtime.planner else None,
        "pvoutput": runtime.pvoutput.diagnostics() if runtime.pvoutput else None,
        "control": runtime.controller.diagnostics() if runtime.controller else None,
    }
    return async_redact_data(payload, TO_REDACT)


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: SungrowEmsConfigEntry, device: DeviceEntry
) -> dict[str, Any]:
    """Per-device diagnostics so inverter and iHM download separate, clearly named files."""
    runtime = entry.runtime_data
    is_ihm = any(
        domain == DOMAIN and ident.endswith("_ihm")
        for domain, ident in device.identifiers
    )
    target = Device.IHM if is_ihm else Device.INVERTER
    coordinator = runtime.coordinator_for(target)

    model = device.model
    if isinstance(model, str) and " @ " in model:
        model = f"{model.split(' @ ', 1)[0]} @ **REDACTED**"

    payload: dict[str, Any] = {
        "device": {
            "role": str(target),
            "name": device.name,
            "model": model,
            "model_id": device.model_id,
            "sw_version": device.sw_version,
        },
        "entry": _entry_payload(entry),
        "coordinator": _coordinator_payload(coordinator) if coordinator else None,
    }
    if target is Device.IHM:
        payload["free_energy"] = (
            runtime.free_energy.diagnostics() if runtime.free_energy else None
        )
        payload["pricing"] = runtime.pricing.diagnostics() if runtime.pricing else None
        payload["planner"] = runtime.planner.diagnostics() if runtime.planner else None
        payload["control"] = (
            runtime.controller.diagnostics() if runtime.controller else None
        )
    else:
        payload["derived"] = dict(runtime.derived.values) if runtime.derived else {}
        payload["pvoutput"] = (
            runtime.pvoutput.diagnostics() if runtime.pvoutput else None
        )
        payload["control"] = (
            runtime.controller.diagnostics() if runtime.controller else None
        )
        if runtime.ihm is None:
            payload["free_energy"] = (
                runtime.free_energy.diagnostics() if runtime.free_energy else None
            )
            payload["pricing"] = (
                runtime.pricing.diagnostics() if runtime.pricing else None
            )
            payload["planner"] = (
                runtime.planner.diagnostics() if runtime.planner else None
            )
    return async_redact_data(payload, TO_REDACT)
