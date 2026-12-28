"""Tests for built-in Lovelace card frontend registration and bundle integrity."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant

from custom_components.sungrow_ems import frontend
from custom_components.sungrow_ems.const import DOMAIN


async def test_frontend_skips_when_http_unavailable(hass: HomeAssistant) -> None:
    """Headless test instances without hass.http skip registration cleanly."""
    hass.http = None  # type: ignore[assignment]
    registered = await frontend.async_register_frontend(hass)
    assert registered is False


async def test_frontend_registers_static_path_and_extra_js_once(
    hass: HomeAssistant,
) -> None:
    """Static path and versioned extra JS URL are registered once per HA run."""
    mock_http = MagicMock()
    mock_http.async_register_static_paths = AsyncMock()
    hass.http = mock_http  # type: ignore[assignment]

    manifest_version = json.loads(
        (Path(frontend.__file__).parent / "manifest.json").read_text(encoding="utf-8")
    )["version"]
    bundle_hash = hashlib.sha256(frontend.CARDS_FILE.read_bytes()).hexdigest()[:8]

    with patch.object(frontend, "add_extra_js_url") as mock_add_js:
        first = await frontend.async_register_frontend(hass)
        second = await frontend.async_register_frontend(hass)

    assert first is True
    assert second is False

    mock_http.async_register_static_paths.assert_awaited_once()
    paths = mock_http.async_register_static_paths.await_args.args[0]
    assert len(paths) == 1
    assert paths[0].url_path == f"/{DOMAIN}/{frontend.CARDS_FILENAME}"
    assert Path(paths[0].path) == frontend.CARDS_FILE
    assert paths[0].cache_headers is True

    mock_add_js.assert_called_once_with(
        hass, f"/{DOMAIN}/{frontend.CARDS_FILENAME}?v={manifest_version}-{bundle_hash}"
    )


def test_cards_bundle_defines_all_cards_and_valid_entity_ids() -> None:
    """The JS bundle exists, registers all ten cards, and references real entities."""
    assert frontend.CARDS_FILE.is_file()
    source = frontend.CARDS_FILE.read_text(encoding="utf-8")

    expected_cards = (
        "sungrow-ems-solar-distribution-card",
        "sungrow-ems-self-sufficiency-card",
        "sungrow-ems-daily-overview-card",
        "sungrow-ems-energy-analysis-card",
        "sungrow-ems-power-flow-card",
        "sungrow-ems-energy-bar-card",
        "sungrow-ems-cost-card",
        "sungrow-ems-planner-card",
        "sungrow-ems-energy-distribution-card",
        "sungrow-ems-free-energy-card",
        "sungrow-ems-phase-loads-card",
    )
    for card_type in expected_cards:
        assert f'type: "{card_type}"' in source

    # Daily Overview exposes optional bottom-row label fields in the visual editor.
    assert 'name: "consumption_tariff_label"' in source
    assert 'name: "feed_in_tariff_label"' in source
    # Self Sufficiency exposes optional free-energy breakdown; Energy Bar Chart exposes EV total.
    assert 'name: "free_energy_entity"' in source
    assert 'name: "ev_entity"' in source
    # Free Energy Window exposes active consumption, grid import and warning threshold.
    assert 'name: "consumption_entity"' in source
    assert 'name: "grid_import_entity"' in source
    assert 'name: "warning_threshold_kwh"' in source
    # Overnight Planner exposes optional export rate and daily net cost fields.
    assert 'name: "export_rate_entity"' in source
    assert 'name: "export_rate"' in source
    assert 'name: "daily_net_cost_entity"' in source
    # Phase Loads exposes optional EV exclusion toggle and custom phase labels.
    assert 'name: "exclude_ev"' in source
    assert 'name: "phase_a_label"' in source
    assert 'name: "phase_b_label"' in source
    assert 'name: "phase_c_label"' in source

    # Donut card colours from card config must be HTML-escaped before innerHTML.
    assert 'stroke="${only.color}"' not in source
    assert 'stroke="${slice.color}"' not in source
    assert 'style="color:${v.color}"' not in source
    assert 'style="background:${v.color}"' not in source
    assert "escapeHtml(only.color)" in source
    assert "escapeHtml(slice.color)" in source
    assert "escapeHtml(v.color)" in source

    # Cross-check every quoted sungrow_ems sensor ID in DEFAULT_ENTITIES against
    # docs/ENTITIES_MAP.md so typos are caught automatically.
    entities_map = (
        Path(__file__).parent.parent / "docs" / "ENTITIES_MAP.md"
    ).read_text(encoding="utf-8")
    referenced = set(re.findall(r"sensor\.sungrow_ems_[a-z0-9_]+", source))
    assert referenced, "Expected default sungrow_ems entity IDs in JS bundle"
    missing = sorted(eid for eid in referenced if eid not in entities_map)
    assert not missing, f"Unknown entity IDs in {frontend.CARDS_FILENAME}: {missing}"
