"""Register built-in Sungrow EMS Lovelace cards with the Home Assistant frontend."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).parent / "frontend"
CARDS_FILENAME = "sungrow-ems-cards.js"
CARDS_FILE = FRONTEND_DIR / CARDS_FILENAME
CARDS_URL_BASE = f"/{DOMAIN}/{CARDS_FILENAME}"

_DATA_REGISTERED = f"{DOMAIN}_frontend_registered"


def _read_manifest_version() -> str:
    """Return the integration version from manifest.json for cache busting."""
    manifest_path = Path(__file__).parent / "manifest.json"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        version = str(data.get("version", "")).strip()
        return version or "0"
    except Exception:
        return "0"


async def async_register_frontend(hass: HomeAssistant) -> bool:
    """Serve the built-in Lovelace cards bundle and register it with HA frontend.

    Returns True when the static path and extra JS URL were registered on this
    call, False when already registered or when the HTTP server is unavailable
    (for example in headless unit tests).
    """
    if hass.data.get(_DATA_REGISTERED):
        return False

    http = getattr(hass, "http", None)
    if http is None:
        _LOGGER.debug(
            "HTTP component not available; skipping Lovelace card registration"
        )
        return False

    if not await hass.async_add_executor_job(CARDS_FILE.is_file):
        _LOGGER.warning("Built-in Lovelace card bundle missing at %s", CARDS_FILE)
        return False

    version = await hass.async_add_executor_job(_read_manifest_version)
    await http.async_register_static_paths(
        [
            StaticPathConfig(
                url_path=CARDS_URL_BASE,
                path=str(CARDS_FILE),
                cache_headers=True,
            )
        ]
    )
    add_extra_js_url(hass, f"{CARDS_URL_BASE}?v={version}")
    hass.data[_DATA_REGISTERED] = True
    _LOGGER.debug(
        "Registered Sungrow EMS Lovelace cards at %s?v=%s", CARDS_URL_BASE, version
    )
    return True
