"""The bundled blueprints must load, and every input they use must exist."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from homeassistant.components.automation.config import (
    AUTOMATION_BLUEPRINT_SCHEMA,
    PLATFORM_SCHEMA,
)
from homeassistant.components.blueprint import models
from homeassistant.util import yaml as yaml_util
import pytest

BLUEPRINTS = sorted(
    (Path(__file__).parent.parent / "blueprints/automation/sungrow_ems").glob("*.yaml")
)


def test_five_blueprints_are_shipped() -> None:
    assert [p.name for p in BLUEPRINTS] == [
        "battery_soc_alert.yaml",
        "ev_charger_fault_alert.yaml",
        "free_energy_auto_charge.yaml",
        "grid_outage_alert.yaml",
        "peak_fit_surplus_export.yaml",
    ]


@pytest.mark.parametrize("path", BLUEPRINTS, ids=lambda p: p.stem)
def test_blueprint_is_valid(path: Path) -> None:
    data: Any = yaml_util.load_yaml_dict(str(path))
    blueprint = models.Blueprint(
        data,
        path=path.name,
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    assert blueprint.name.startswith("Sungrow EMS: ")
    used = yaml_util.extract_inputs(data)
    assert used, path.name
    assert used <= set(blueprint.inputs), sorted(used - set(blueprint.inputs))
    # Every input is used, and every input except the entity has a default.
    assert set(blueprint.inputs) <= used, sorted(set(blueprint.inputs) - used)
    for name, spec in blueprint.inputs.items():
        if not name.endswith("_sensor"):
            assert "default" in spec, name
    assert path.name in data["blueprint"]["source_url"]
    # Old entity IDs and the old integration must never appear.
    text = path.read_text(encoding="utf-8")
    assert "sungrow_inverter_modbus" not in text
    assert "mark_phone" not in text


@pytest.mark.parametrize("path", BLUEPRINTS, ids=lambda p: p.stem)
def test_blueprint_renders_to_a_valid_automation(path: Path) -> None:
    data: Any = yaml_util.load_yaml_dict(str(path))
    blueprint = models.Blueprint(
        data,
        path=path.name,
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    entity = (
        "sensor.battery_soc"
        if "soc" in path.stem or "peak_fit" in path.stem
        else "binary_sensor.some_sensor"
    )
    inputs = {name: entity for name in blueprint.inputs if name.endswith("_sensor")}
    rendered = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": path.name, "input": inputs}}
    )
    rendered.validate()
    config = rendered.async_substitute()
    config["alias"] = path.stem
    PLATFORM_SCHEMA(config)


@pytest.mark.parametrize(
    ("filename", "alert_id", "clear_id"),
    [
        ("grid_outage_alert.yaml", "outage", "restore"),
        ("ev_charger_fault_alert.yaml", "fault", "clear"),
    ],
)
def test_alert_blueprints_catch_unavailable_to_on(
    filename: str, alert_id: str, clear_id: str
) -> None:
    """Alert triggers must fire on unavailable->on (restart during fault/outage),
    while restore/clear must still require from: on."""
    path = Path(__file__).parent.parent / "blueprints/automation/sungrow_ems" / filename
    data: Any = yaml_util.load_yaml_dict(str(path))
    by_id = {t["id"]: t for t in data["triggers"]}
    assert by_id[alert_id]["to"] == "on"
    assert "from" not in by_id[alert_id]
    assert by_id[clear_id]["from"] == "on"
    assert by_id[clear_id]["to"] == "off"


def test_battery_soc_blueprint_supports_boundary_levels() -> None:
    """Inclusive <= / >= ensures 100 % ('full') and 0 % alerts can fire."""
    path = (
        Path(__file__).parent.parent
        / "blueprints/automation/sungrow_ems/battery_soc_alert.yaml"
    )
    data: Any = yaml_util.load_yaml_dict(str(path))
    template = data["triggers"][0]["value_template"]
    assert "value <= level" in template
    assert "value >= level" in template


def test_peak_fit_blueprint_supports_optional_enable_toggle() -> None:
    """Peak FiT blueprint validates with an optional enable toggle and auto-reset."""
    path = (
        Path(__file__).parent.parent
        / "blueprints/automation/sungrow_ems/peak_fit_surplus_export.yaml"
    )
    data: Any = yaml_util.load_yaml_dict(str(path))
    blueprint = models.Blueprint(
        data,
        path=path.name,
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    inputs: dict[str, Any] = {
        name: "sensor.battery_soc"
        for name in blueprint.inputs
        if name.endswith("_sensor")
    }
    inputs["enable_toggle"] = "input_boolean.peak_fit_export_enabled"
    inputs["auto_reset_toggle"] = True
    rendered = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": path.name, "input": inputs}}
    )
    rendered.validate()
    config = rendered.async_substitute()
    config["alias"] = "peak_fit_with_toggle"
    PLATFORM_SCHEMA(config)

    trigger_ids = {t["id"] for t in config["triggers"]}
    assert {"start", "toggle_off", "throttle_check", "cutoff"} <= trigger_ids
    assert (
        config["trigger_variables"]["enable_toggle_entity"]
        == "input_boolean.peak_fit_export_enabled"
    )


def test_peak_fit_blueprint_supports_dynamic_load_throttle() -> None:
    """Peak FiT blueprint validates with dynamic load-based export throttling."""
    path = (
        Path(__file__).parent.parent
        / "blueprints/automation/sungrow_ems/peak_fit_surplus_export.yaml"
    )
    data: Any = yaml_util.load_yaml_dict(str(path))
    blueprint = models.Blueprint(
        data,
        path=path.name,
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    inputs: dict[str, Any] = {
        name: "sensor.battery_soc"
        for name in blueprint.inputs
        if name.endswith("_sensor")
    }
    inputs.update(
        {
            "dynamic_load_throttle": True,
            "load_power_sensor": "sensor.sungrow_ems_ihomemanager_load_power",
            "max_discharge_power_kw": 10.0,
            "min_discharge_power_kw": 2.0,
            "load_threshold_w": 1500,
            "power_step_kw": 1.0,
        }
    )
    rendered = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": path.name, "input": inputs}}
    )
    rendered.validate()
    config = rendered.async_substitute()
    config["alias"] = "peak_fit_dynamic_throttle"
    PLATFORM_SCHEMA(config)

    assert "sungrow_ems.force_charge_set_power" in path.read_text(encoding="utf-8")

    # Top-level condition must filter out idle 3-minute throttle ticks so
    # last_triggered and traces are not polluted when not actively throttling.
    conditions = config.get("conditions") or []
    assert len(conditions) == 1
    cond_tpl = conditions[0]["value_template"]
    assert "throttle_check" in cond_tpl
    assert "dynamic_load_throttle" in cond_tpl
    assert "discharging" in cond_tpl

    # Throttling must never set battery discharge below current house load
    # (preventing accidental peak-tariff grid import during heavy AC load).
    from jinja2 import Template

    throttle_branch = config["actions"][0]["choose"][2]
    target_tpl = Template(throttle_branch["sequence"][0]["variables"]["target_kw"])
    ctx = {
        "load_power_entity": "sensor.sungrow_ems_ihomemanager_load_power",
        "load_threshold_w": 1500,
        "max_discharge_power_kw": 14.0,
        "min_discharge_power_kw": 2.0,
    }
    for load_w, expected_kw in [
        (800, 14.0),  # below threshold -> max discharge
        (4500, 11.0),  # moderate load -> export trimmed, 0 import
        (8000, 8.0),  # heavy load -> floor matches load, 0 import
        (12200, 12.5),  # AC spike -> rounded up to 0.5 kW above load, 0 import
        (15000, 14.0),  # capped at max_discharge_power_kw
    ]:
        rendered_kw = float(
            target_tpl.render(states=lambda _e, v=load_w: str(v), **ctx).strip()
        )
        assert rendered_kw == expected_kw, (load_w, rendered_kw, expected_kw)
