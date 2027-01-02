"""Diagnostics for Sungrow EMS (Settings > Devices & services > Download diagnostics)."""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import (
    CONF_AC22_HOST,
    CONF_IHM_HOST,
    CONF_INVERTER_HOST,
    CONF_PLANNER_FORECAST_REMAINING_TODAY,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PRICING_FIT_ENTITY,
    CONF_PRICING_IMPORT_PRICE_ENTITY,
    CONF_PVOUTPUT_API_KEY,
    CONF_PVOUTPUT_SYSTEM_ID,
    DOMAIN,
)
from .coordinator import SungrowEmsConfigEntry, SungrowEmsCoordinator
from .registers import Device

TO_REDACT = {
    CONF_INVERTER_HOST,
    CONF_IHM_HOST,
    CONF_AC22_HOST,
    "host",
    "unique_id",
    "mb_serial_number",
    CONF_PVOUTPUT_API_KEY,
    CONF_PVOUTPUT_SYSTEM_ID,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PLANNER_FORECAST_REMAINING_TODAY,
    CONF_PRICING_IMPORT_PRICE_ENTITY,
    CONF_PRICING_FIT_ENTITY,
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


def _opt_float(values: Mapping[str, Any], key: str) -> float | None:
    raw = values.get(key)
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _compare_w(
    expected_w: float,
    actual_w: float,
    *,
    min_power_w: float,
    tol_pct: float = 15.0,
    tol_abs_w: float = 150.0,
) -> dict[str, Any]:
    """Compare two instantaneous power figures and classify ok / mismatch / idle."""
    ref = max(abs(expected_w), abs(actual_w))
    if ref < min_power_w:
        return {
            "status": "idle",
            "expected_w": round(expected_w),
            "actual_w": round(actual_w),
        }
    diff_w = abs(actual_w - expected_w)
    diff_pct = (diff_w / ref) * 100.0
    ok = diff_pct <= tol_pct or diff_w <= tol_abs_w
    return {
        "status": "ok" if ok else "mismatch",
        "expected_w": round(expected_w),
        "actual_w": round(actual_w),
        "diff_w": round(diff_w),
        "diff_pct": round(diff_pct, 1),
    }


def compute_plausibility_checks(
    inv: Mapping[str, Any],
    ihm: Mapping[str, Any] | None,
    ac22: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Passive, read-only cross-checks over the latest live snapshot.

    Helps spot CT clamp wiring errors, sign inversions, or model-specific
    register quirks in downloaded diagnostics without sending any writes or
    creating extra Home Assistant entities.
    """
    checks: dict[str, dict[str, Any]] = {}

    # 1. Battery V * |I| vs |battery_power|
    batt_v = _opt_float(inv, "mb_battery_voltage")
    batt_i = _opt_float(inv, "mb_battery_current")
    batt_w = _opt_float(inv, "mb_battery_power")
    if None in (batt_v, batt_i, batt_w):
        checks["battery_v_times_i"] = {"status": "missing"}
    else:
        assert batt_v is not None and batt_i is not None and batt_w is not None
        checks["battery_v_times_i"] = _compare_w(
            abs(batt_v * batt_i), abs(batt_w), min_power_w=300.0
        )

    # 2. Sum of MPPT V * I vs total PV DC power
    dc_w = _opt_float(inv, "mb_total_dc_power")
    mppt_sum = 0.0
    mppt_count = 0
    for idx in (1, 2, 3, 4):
        v = _opt_float(inv, f"mb_mppt{idx}_voltage")
        c = _opt_float(inv, f"mb_mppt{idx}_current")
        if v is not None and c is not None:
            mppt_sum += v * c
            mppt_count += 1
    if dc_w is None or mppt_count == 0:
        checks["mppt_sum_vs_dc_power"] = {"status": "missing"}
    else:
        checks["mppt_sum_vs_dc_power"] = _compare_w(mppt_sum, dc_w, min_power_w=300.0)

    # 3. Sum of phase V * |I| (apparent VA) vs |total_active_power|
    ac_w = _opt_float(inv, "mb_total_active_power")
    phase_va = 0.0
    phase_count = 0
    for phase in ("a", "b", "c"):
        v = _opt_float(inv, f"mb_phase_{phase}_voltage")
        c = _opt_float(inv, f"mb_phase_{phase}_current")
        if v is not None and c is not None:
            phase_va += abs(v * c)
            phase_count += 1
    if ac_w is None or phase_count == 0:
        checks["phase_va_vs_active_power"] = {"status": "missing"}
    else:
        checks["phase_va_vs_active_power"] = _compare_w(
            phase_va, abs(ac_w), min_power_w=1000.0, tol_pct=20.0
        )

    # iHM cross-checks (only when an iHomeManager is configured)
    if ihm is not None:
        # 4. Sum of iHM meter phase powers vs iHM grid active power
        ihm_grid_kw = _opt_float(ihm, "ihm_grid_active_power")
        pa = _opt_float(ihm, "ihm_meter_phase_a_power")
        pb = _opt_float(ihm, "ihm_meter_phase_b_power")
        pc = _opt_float(ihm, "ihm_meter_phase_c_power")
        if ihm_grid_kw is None or pa is None:
            checks["ihm_meter_phases_vs_grid"] = {"status": "missing"}
        else:
            phase_sum = pa + (pb or 0.0) + (pc or 0.0)
            checks["ihm_meter_phases_vs_grid"] = _compare_w(
                phase_sum, ihm_grid_kw * 1000.0, min_power_w=300.0
            )

        # 5. iHM inverter active power vs inverter active power
        ihm_inv_kw = _opt_float(ihm, "ihm_inverter_active_power")
        if ihm_inv_kw is None or ac_w is None:
            checks["ihm_vs_inverter_active_power"] = {"status": "missing"}
        else:
            checks["ihm_vs_inverter_active_power"] = _compare_w(
                ac_w, ihm_inv_kw * 1000.0, min_power_w=500.0
            )

        # 6. iHM Battery SoC vs inverter Battery SoC (within 2 %)
        inv_soc = _opt_float(inv, "mb_battery_soc")
        ihm_soc = _opt_float(ihm, "ihm_battery_soc")
        if inv_soc is None or ihm_soc is None:
            checks["ihm_vs_inverter_soc"] = {"status": "missing"}
        else:
            diff_soc = round(abs(inv_soc - ihm_soc), 1)
            checks["ihm_vs_inverter_soc"] = {
                "status": "ok" if diff_soc <= 2.0 else "mismatch",
                "inverter_soc": inv_soc,
                "ihm_soc": ihm_soc,
                "diff_pct": diff_soc,
            }

        # 7. AC power balance: inverter active + grid active ≈ iHM load
        ihm_load_kw = _opt_float(ihm, "ihm_total_load_power")
        if None in (ac_w, ihm_grid_kw, ihm_load_kw):
            checks["ac_power_balance"] = {"status": "missing"}
        else:
            assert ac_w is not None and ihm_grid_kw is not None
            assert ihm_load_kw is not None
            checks["ac_power_balance"] = _compare_w(
                ac_w + ihm_grid_kw * 1000.0,
                ihm_load_kw * 1000.0,
                min_power_w=500.0,
                tol_pct=15.0,
                tol_abs_w=300.0,
            )

        # 8. Direct AC22E-01 charging power vs iHM EV charger power
        if ac22 is not None:
            ac22_w = _opt_float(ac22, "ac22_charging_power")
            ihm_ev_w = _opt_float(ihm, "ihm_ev_charger_power")
            if ac22_w is None or ihm_ev_w is None:
                checks["ac22_vs_ihm_ev_power"] = {"status": "missing"}
            else:
                checks["ac22_vs_ihm_ev_power"] = _compare_w(
                    ac22_w, ihm_ev_w, min_power_w=500.0
                )

    summary = {
        "ok": sum(1 for c in checks.values() if c["status"] == "ok"),
        "mismatch": sum(1 for c in checks.values() if c["status"] == "mismatch"),
        "idle": sum(1 for c in checks.values() if c["status"] == "idle"),
        "missing": sum(1 for c in checks.values() if c["status"] == "missing"),
    }
    return {"summary": summary, "checks": checks}


def _coordinator_payload(coordinator: SungrowEmsCoordinator) -> dict[str, Any]:
    data = coordinator.data
    return {
        **coordinator.diagnostics(),
        "values": dict(data.values) if data is not None else {},
        "raw": dict(data.raw) if data is not None else {},
    }


_PRIVATE_IPV4_RE = re.compile(
    r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)


def _scrub_hosts(obj: Any, hosts: tuple[str, ...]) -> Any:
    """Replace configured hostnames/IPs (and private IPv4 literals) in strings."""
    if isinstance(obj, str):
        for host in hosts:
            if host in obj:
                obj = obj.replace(host, "**REDACTED**")
        return _PRIVATE_IPV4_RE.sub("**REDACTED**", obj)
    if isinstance(obj, dict):
        return {k: _scrub_hosts(v, hosts) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_scrub_hosts(v, hosts) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_scrub_hosts(v, hosts) for v in obj)
    return obj


def _entry_hosts(entry: SungrowEmsConfigEntry) -> tuple[str, ...]:
    # Sort longest-first so longer host/IP prefixes are redacted before shorter ones.
    seen = {
        str(v)
        for k in (CONF_INVERTER_HOST, CONF_IHM_HOST, CONF_AC22_HOST)
        if (v := entry.data.get(k))
    }
    return tuple(sorted(seen, key=len, reverse=True))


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
    inv_values = (
        dict(runtime.inverter.data.values) if runtime.inverter.data is not None else {}
    )
    ihm_values = (
        dict(runtime.ihm.data.values)
        if runtime.ihm is not None and runtime.ihm.data is not None
        else None
    )
    ac22_values = (
        dict(runtime.ac22.data.values)
        if runtime.ac22 is not None and runtime.ac22.data is not None
        else None
    )
    payload = {
        "entry": _entry_payload(entry),
        "coordinators": coordinators,
        "plausibility": compute_plausibility_checks(
            inv_values, ihm_values, ac22_values
        ),
        "derived": dict(runtime.derived.values) if runtime.derived else {},
        "free_energy": runtime.free_energy.diagnostics()
        if runtime.free_energy
        else None,
        "pricing": runtime.pricing.diagnostics() if runtime.pricing else None,
        "planner": runtime.planner.diagnostics() if runtime.planner else None,
        "pvoutput": runtime.pvoutput.diagnostics() if runtime.pvoutput else None,
        "control": runtime.controller.diagnostics() if runtime.controller else None,
    }
    return _scrub_hosts(async_redact_data(payload, TO_REDACT), _entry_hosts(entry))


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: SungrowEmsConfigEntry, device: DeviceEntry
) -> dict[str, Any]:
    """Per-device diagnostics so inverter, iHM and AC22E-01 download separate files."""
    runtime = entry.runtime_data
    is_ihm = any(
        domain == DOMAIN and ident.endswith("_ihm")
        for domain, ident in device.identifiers
    )
    is_ac22 = any(
        domain == DOMAIN and ident.endswith("_ac22")
        for domain, ident in device.identifiers
    )
    is_battery_2 = any(
        domain == DOMAIN and ident.endswith("_battery_2")
        for domain, ident in device.identifiers
    )
    is_battery = any(
        domain == DOMAIN and ident.endswith("_battery")
        for domain, ident in device.identifiers
    )
    if is_ac22:
        target = Device.AC22
    elif is_battery_2:
        target = Device.BATTERY_2
    elif is_battery:
        target = Device.BATTERY
    elif is_ihm:
        target = Device.IHM
    else:
        target = Device.INVERTER
    coordinator = runtime.coordinator_for(target)

    model = device.model
    if isinstance(model, str) and " @ " in model:
        model = f"{model.split(' @ ', 1)[0]} @ **REDACTED**"

    inv_values = (
        dict(runtime.inverter.data.values) if runtime.inverter.data is not None else {}
    )
    ihm_values = (
        dict(runtime.ihm.data.values)
        if runtime.ihm is not None and runtime.ihm.data is not None
        else None
    )
    ac22_values = (
        dict(runtime.ac22.data.values)
        if runtime.ac22 is not None and runtime.ac22.data is not None
        else None
    )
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
        "plausibility": compute_plausibility_checks(
            inv_values, ihm_values, ac22_values
        ),
    }
    if target is Device.AC22:
        payload["control"] = (
            runtime.controller.diagnostics() if runtime.controller else None
        )
    elif target in (Device.BATTERY, Device.BATTERY_2):
        pass
    elif target is Device.IHM:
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
    return _scrub_hosts(async_redact_data(payload, TO_REDACT), _entry_hosts(entry))
