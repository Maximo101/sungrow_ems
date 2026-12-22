"""The README must describe entities that really exist and say control is opt-in."""

from __future__ import annotations

from pathlib import Path
import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sungrow_ems.const import (
    CONF_AC22_DEVICE_ID,
    CONF_AC22_ENABLED,
    CONF_AC22_HOST,
    CONF_AC22_PORT,
    CONF_AC22_USE_TLS,
    DEFAULT_AC22_DEVICE_ID,
    DOMAIN,
)

from .conftest import AC22_PORT, ENTRY_DATA, SERIAL, FakeDevice

README = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")


async def test_readme_entities_exist(hass: HomeAssistant, ac22: FakeDevice) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sungrow SH10RS",
        data={
            **ENTRY_DATA,
            CONF_AC22_ENABLED: True,
            CONF_AC22_HOST: "ac22.test",
            CONF_AC22_PORT: AC22_PORT,
            CONF_AC22_DEVICE_ID: DEFAULT_AC22_DEVICE_ID,
            CONF_AC22_USE_TLS: True,
        },
        unique_id=SERIAL,
        version=1,
        minor_version=4,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity_ids = {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    full = set(re.findall(r"`((?:binary_)?sensor\.sungrow_ems_\w+)`", README))
    short = set(re.findall(r"`…((?:inverter|ihomemanager|ev_charger)_\w+)`", README))
    assert full and short
    assert full <= entity_ids, sorted(full - entity_ids)
    suffixes = {e.split(".sungrow_ems_", 1)[1] for e in entity_ids}
    assert short <= suffixes, sorted(short - suffixes)


def test_readme_states_the_scope_and_keeps_its_images() -> None:
    assert "## Read-only by default\n" in README
    assert "does not write" in README
    assert "## Control (opt-in, advanced)\n" in README
    assert "Phase 2" not in README
    assert "brand/logo.png" in README
    assert (
        Path(__file__).parent.parent / "custom_components/sungrow_ems/brand/logo.png"
    ).is_file()
    for image in ("marketplace.png", "ha1.png"):
        assert f"docs/{image}" in README
        assert (Path(__file__).parent.parent / "docs" / image).is_file()
