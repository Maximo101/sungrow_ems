"""Config flow for Sungrow EMS (local Modbus TCP; control is opt-in in the options).

Optional PVOutput.org upload: a toggle on the first form (setup) and on the
options form. When it is on, three more steps follow: account, schedule and
(live mode) parameter mapping. Settings are stored in the entry options.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import logging
from typing import Any, Final, Literal

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)
import voluptuous as vol

from .const import (
    AC22_REQUEST_INTERVAL,
    CONF_AC22_DEVICE_ID,
    CONF_AC22_ENABLED,
    CONF_AC22_HOST,
    CONF_AC22_PORT,
    CONF_AC22_USE_TLS,
    CONF_BATTERY_2_UNIT,
    CONF_BATTERY_CAPACITY,
    CONF_BATTERY_UNIT,
    CONF_CONTROL_ENABLED,
    CONF_FAILURE_THRESHOLD,
    CONF_FORCE_CHARGE_TIMEOUT,
    CONF_FREE_ENERGY_CAP,
    CONF_FREE_ENERGY_ENABLED,
    CONF_FREE_ENERGY_END,
    CONF_FREE_ENERGY_START,
    CONF_IHM_DEVICE_ID,
    CONF_IHM_ENABLED,
    CONF_IHM_HOST,
    CONF_IHM_PORT,
    CONF_IHM_REQUEST_INTERVAL,
    CONF_IHM_SCAN_INTERVAL,
    CONF_INVERTER_DEVICE_ID,
    CONF_INVERTER_HOST,
    CONF_INVERTER_PORT,
    CONF_INVERTER_SCAN_INTERVAL,
    CONF_PLANNER_CALIBRATION_ENABLED,
    CONF_PLANNER_ENABLED,
    CONF_PLANNER_FALLBACK_LOAD_KW,
    CONF_PLANNER_FORECAST_REMAINING_TODAY,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PLANNER_LEARNING_DAYS,
    CONF_PLANNER_LOW_SOLAR_KWH,
    CONF_PLANNER_SAFETY_BUFFER_SOC,
    CONF_PLANNER_SOLAR_START,
    CONF_PLANNER_WEEKEND_SPLIT,
    CONF_PRICING_DAILY_SUPPLY,
    CONF_PRICING_ENABLED,
    CONF_PRICING_FIT_DEFAULT,
    CONF_PRICING_FIT_ENTITY,
    CONF_PRICING_FIT_PEAK_CAP,
    CONF_PRICING_FIT_PEAK_END,
    CONF_PRICING_FIT_PEAK_RATE,
    CONF_PRICING_FIT_PEAK_START,
    CONF_PRICING_IMPORT_PRICE_ENTITY,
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
    CONF_PVOUTPUT_API_KEY,
    CONF_PVOUTPUT_CUMULATIVE,
    CONF_PVOUTPUT_DAILY_TIME,
    CONF_PVOUTPUT_ENABLED,
    CONF_PVOUTPUT_INTERVAL_MODE,
    CONF_PVOUTPUT_SEND_VALUES,
    CONF_PVOUTPUT_STATUS_INTERVAL,
    CONF_PVOUTPUT_SYSTEM_ID,
    CONF_PVOUTPUT_TIER,
    CONF_PVOUTPUT_UPLOAD_MODE,
    CONF_RETRIES,
    CONF_SPIKE_MAX_DAILY,
    CONF_SPIKE_MAX_JUMP,
    CONF_SPIKE_REBASELINE_COUNT,
    CONF_TIMEOUT,
    DEFAULT_AC22_DEVICE_ID,
    DEFAULT_AC22_PORT,
    DEFAULT_AC22_USE_TLS,
    DEFAULT_BATTERY_2_UNIT,
    DEFAULT_BATTERY_CAPACITY_OPTION,
    DEFAULT_BATTERY_UNIT,
    DEFAULT_FAILURE_THRESHOLD,
    DEFAULT_FORCE_CHARGE_TIMEOUT,
    DEFAULT_FREE_ENERGY_CAP,
    DEFAULT_FREE_ENERGY_END,
    DEFAULT_FREE_ENERGY_START,
    DEFAULT_IHM_DEVICE_ID,
    DEFAULT_IHM_PORT,
    DEFAULT_IHM_REQUEST_INTERVAL,
    DEFAULT_IHM_SCAN_INTERVAL,
    DEFAULT_INVERTER_DEVICE_ID,
    DEFAULT_INVERTER_PORT,
    DEFAULT_INVERTER_SCAN_INTERVAL,
    DEFAULT_PLANNER_CALIBRATION_ENABLED,
    DEFAULT_PLANNER_FALLBACK_LOAD_KW,
    DEFAULT_PLANNER_LEARNING_DAYS,
    DEFAULT_PLANNER_LOW_SOLAR_KWH,
    DEFAULT_PLANNER_SAFETY_BUFFER_SOC,
    DEFAULT_PLANNER_SOLAR_START,
    DEFAULT_PLANNER_WEEKEND_SPLIT,
    DEFAULT_PRICING_DAILY_SUPPLY,
    DEFAULT_PRICING_FIT_DEFAULT,
    DEFAULT_PRICING_FIT_PEAK_CAP,
    DEFAULT_PRICING_FIT_PEAK_END,
    DEFAULT_PRICING_FIT_PEAK_RATE,
    DEFAULT_PRICING_FIT_PEAK_START,
    DEFAULT_PRICING_OFFPEAK_END,
    DEFAULT_PRICING_OFFPEAK_RATE,
    DEFAULT_PRICING_OFFPEAK_START,
    DEFAULT_PRICING_PEAK_END,
    DEFAULT_PRICING_PEAK_RATE,
    DEFAULT_PRICING_PEAK_START,
    DEFAULT_PRICING_PEAK_WEEKDAYS_ONLY,
    DEFAULT_PRICING_SHOULDER_RATE,
    DEFAULT_PRICING_SPECIAL_CAP,
    DEFAULT_PRICING_SPECIAL_END,
    DEFAULT_PRICING_SPECIAL_RATE,
    DEFAULT_PRICING_SPECIAL_START,
    DEFAULT_PVOUTPUT_DAILY_TIME,
    DEFAULT_PVOUTPUT_SEND_VALUES,
    DEFAULT_PVOUTPUT_STATUS_INTERVAL,
    DEFAULT_PVOUTPUT_TIER,
    DEFAULT_PVOUTPUT_UPLOAD_MODE,
    DEFAULT_RETRIES,
    DEFAULT_SPIKE_MAX_DAILY,
    DEFAULT_SPIKE_MAX_JUMP,
    DEFAULT_SPIKE_REBASELINE_COUNT,
    DEFAULT_TIMEOUT,
    DOMAIN,
    MAX_BATTERY_CAPACITY,
    MAX_FAILURE_THRESHOLD,
    MAX_FORCE_CHARGE_TIMEOUT,
    MAX_FREE_ENERGY_CAP,
    MAX_IHM_REQUEST_INTERVAL,
    MAX_PLANNER_FALLBACK_LOAD_KW,
    MAX_PLANNER_LEARNING_DAYS,
    MAX_PLANNER_LOW_SOLAR_KWH,
    MAX_PLANNER_SAFETY_BUFFER_SOC,
    MAX_PRICING_CAP,
    MAX_PRICING_DAILY_SUPPLY,
    MAX_PRICING_RATE,
    MAX_RETRIES,
    MAX_SCAN_INTERVAL,
    MAX_SPIKE_REBASELINE_COUNT,
    MAX_TIMEOUT,
    MIN_FAILURE_THRESHOLD,
    MIN_FORCE_CHARGE_TIMEOUT,
    MIN_IHM_REQUEST_INTERVAL,
    MIN_PLANNER_FALLBACK_LOAD_KW,
    MIN_PLANNER_LEARNING_DAYS,
    MIN_PLANNER_SAFETY_BUFFER_SOC,
    MIN_PRICING_RATE,
    MIN_SCAN_INTERVAL,
    MIN_SPIKE_REBASELINE_COUNT,
    MIN_TIMEOUT,
    PVOUTPUT_BATTERY_PARAMS,
    PVOUTPUT_ENERGY_PARAMS,
    PVOUTPUT_EXTENDED_PARAMS,
    PVOUTPUT_INTERVAL_AUTO,
    PVOUTPUT_INTERVALS,
    PVOUTPUT_MODE_DAILY,
    PVOUTPUT_MODE_LIVE,
    PVOUTPUT_POWER_PARAMS,
    PVOUTPUT_SEND_ENERGY,
    PVOUTPUT_SEND_POWER,
    PVOUTPUT_SOURCE_AUTO,
    PVOUTPUT_SOURCE_NONE,
    PVOUTPUT_STANDARD_PARAMS,
    PVOUTPUT_TIER_DONATION,
    PVOUTPUT_TIER_FREE,
)
from .modbus import SungrowConnectionError, SungrowModbusError, SungrowModbusHub
from .pvoutput import (
    PVOUTPUT_SOURCES,
    PVOutputAuthError,
    PVOutputBadRequestError,
    PVOutputError,
    PVOutputRateLimitError,
    async_validate_credentials,
    is_entity_id,
    option_key,
)
from .registers import IHM_DEVICE_TYPE_CODE, REGISTERS_BY_KEY

_LOGGER = logging.getLogger(__name__)

#: Probes use a short timeout so the form answers quickly.
_PROBE_TIMEOUT = 5.0
_PROBE_RETRIES = 1

_INT_KEYS = (
    CONF_INVERTER_PORT,
    CONF_INVERTER_DEVICE_ID,
    CONF_IHM_PORT,
    CONF_IHM_DEVICE_ID,
    CONF_AC22_PORT,
    CONF_AC22_DEVICE_ID,
)


class _ProbeError(Exception):
    """Validation failed; ``args[0]`` is the translation key for the error."""


@dataclass(slots=True)
class _ProbeInfo:
    serial: str
    model: str
    ihm_found: bool
    ac22_found: bool = False


def _number(
    minimum: float,
    maximum: float,
    step: float | Literal["any"] = 1,
    unit: str | None = None,
) -> NumberSelector:
    config = NumberSelectorConfig(
        min=minimum, max=maximum, step=step, mode=NumberSelectorMode.BOX
    )
    if unit is not None:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _connection_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    ihm_host = defaults.get(CONF_IHM_HOST) or ""
    ac22_host = defaults.get(CONF_AC22_HOST) or ""
    return vol.Schema(
        {
            vol.Required(
                CONF_INVERTER_HOST, default=defaults.get(CONF_INVERTER_HOST, "")
            ): TextSelector(),
            vol.Required(
                CONF_INVERTER_PORT,
                default=defaults.get(CONF_INVERTER_PORT, DEFAULT_INVERTER_PORT),
            ): _number(1, 65535),
            vol.Required(
                CONF_INVERTER_DEVICE_ID,
                default=defaults.get(
                    CONF_INVERTER_DEVICE_ID, DEFAULT_INVERTER_DEVICE_ID
                ),
            ): _number(1, 247),
            vol.Required(
                CONF_IHM_ENABLED, default=defaults.get(CONF_IHM_ENABLED, True)
            ): BooleanSelector(),
            vol.Optional(
                CONF_IHM_HOST, description={"suggested_value": ihm_host}
            ): TextSelector(),
            vol.Required(
                CONF_IHM_PORT, default=defaults.get(CONF_IHM_PORT, DEFAULT_IHM_PORT)
            ): _number(1, 65535),
            vol.Required(
                CONF_IHM_DEVICE_ID,
                default=defaults.get(CONF_IHM_DEVICE_ID, DEFAULT_IHM_DEVICE_ID),
            ): _number(1, 247),
            vol.Required(
                CONF_AC22_ENABLED, default=defaults.get(CONF_AC22_ENABLED, False)
            ): BooleanSelector(),
            vol.Optional(
                CONF_AC22_HOST, description={"suggested_value": ac22_host}
            ): TextSelector(),
            vol.Required(
                CONF_AC22_PORT,
                default=defaults.get(CONF_AC22_PORT, DEFAULT_AC22_PORT),
            ): _number(1, 65535),
            vol.Required(
                CONF_AC22_DEVICE_ID,
                default=defaults.get(CONF_AC22_DEVICE_ID, DEFAULT_AC22_DEVICE_ID),
            ): _number(1, 248),
            vol.Required(
                CONF_AC22_USE_TLS,
                default=defaults.get(CONF_AC22_USE_TLS, DEFAULT_AC22_USE_TLS),
            ): BooleanSelector(),
        }
    )


def _normalise(user_input: Mapping[str, Any]) -> dict[str, Any]:
    data = dict(user_input)
    data[CONF_INVERTER_HOST] = str(data[CONF_INVERTER_HOST]).strip()
    host = str(data.get(CONF_IHM_HOST) or "").strip()
    if host:
        data[CONF_IHM_HOST] = host
    else:
        data.pop(CONF_IHM_HOST, None)
    ac22_host = str(data.get(CONF_AC22_HOST) or "").strip()
    if ac22_host:
        data[CONF_AC22_HOST] = ac22_host
    else:
        data.pop(CONF_AC22_HOST, None)
    for key in _INT_KEYS:
        if key in data:
            data[key] = int(data[key])
    data[CONF_IHM_ENABLED] = bool(data.get(CONF_IHM_ENABLED))
    data[CONF_AC22_ENABLED] = bool(data.get(CONF_AC22_ENABLED))
    if CONF_AC22_USE_TLS in data:
        data[CONF_AC22_USE_TLS] = bool(data[CONF_AC22_USE_TLS])
    data.pop(CONF_PVOUTPUT_ENABLED, None)  # an option, not connection data
    return data


#: Entry data keys set by the connection form; anything else in entry.data
#: (such as the three-phase flag) is kept by a reconfigure.
_CONNECTION_KEYS: Final = frozenset(
    {
        CONF_INVERTER_HOST,
        CONF_INVERTER_PORT,
        CONF_INVERTER_DEVICE_ID,
        CONF_IHM_ENABLED,
        CONF_IHM_HOST,
        CONF_IHM_PORT,
        CONF_IHM_DEVICE_ID,
        CONF_AC22_ENABLED,
        CONF_AC22_HOST,
        CONF_AC22_PORT,
        CONF_AC22_DEVICE_ID,
        CONF_AC22_USE_TLS,
    }
)


def _reconfigured_data(
    entry: ConfigEntry, user_input: Mapping[str, Any]
) -> dict[str, Any]:
    """New entry data: the form's connection settings plus the entry's flags."""
    kept = {k: v for k, v in entry.data.items() if k not in _CONNECTION_KEYS}
    return {**kept, **_normalise(user_input)}


def _running_hub(
    entry: ConfigEntry | None, name: str, host: str, port: int
) -> SungrowModbusHub | None:
    """The loaded entry's hub for this exact host/port, if any.

    The iHM accepts one TCP connection per port, so a reconfigure that keeps
    the same host/port must probe through the existing socket (passing the
    requested unit ID per call).
    """
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        return None
    runtime = getattr(entry, "runtime_data", None)
    for hub in getattr(runtime, "hubs", ()) or ():
        if hub.name == name and hub.host == host and hub.port == port:
            return hub
    return None


async def _async_probe(
    data: Mapping[str, Any], entry: ConfigEntry | None = None
) -> _ProbeInfo:
    """Connect to the inverter (and iHM if enabled) and read identity registers."""
    host = data[CONF_INVERTER_HOST]
    if not host:
        raise _ProbeError("cannot_connect")
    port = int(data[CONF_INVERTER_PORT])
    unit = int(data[CONF_INVERTER_DEVICE_ID])
    existing = _running_hub(entry, "inverter", host, port)
    hub = existing or SungrowModbusHub(
        host=host,
        port=port,
        device_id=unit,
        name="inverter-probe",
        timeout=_PROBE_TIMEOUT,
        retries=_PROBE_RETRIES,
    )
    try:
        decoded = await hub.async_read_registers(
            [
                REGISTERS_BY_KEY["mb_serial_number"],
                REGISTERS_BY_KEY["mb_device_type_code"],
            ],
            device_id=unit,
        )
    except SungrowConnectionError as err:
        _LOGGER.debug("Inverter probe failed: %s", err)
        raise _ProbeError("cannot_connect") from err
    except SungrowModbusError as err:
        _LOGGER.debug("Inverter probe rejected: %s", err)
        raise _ProbeError("not_sungrow") from err
    finally:
        if existing is None:
            await hub.async_close()

    serial = decoded.values.get("mb_serial_number")
    if not serial:
        raise _ProbeError("no_serial")
    code = decoded.raw.get("mb_device_type_code")
    model = (
        REGISTERS_BY_KEY["mb_device_type_code"].label(code)
        if code is not None
        else None
    )

    ihm_found = False
    if data.get(CONF_IHM_ENABLED):
        ihm_host = data.get(CONF_IHM_HOST)
        if not ihm_host:
            raise _ProbeError("ihm_host_required")
        ihm_port = int(data[CONF_IHM_PORT])
        ihm_unit = int(data[CONF_IHM_DEVICE_ID])
        existing_ihm = _running_hub(entry, "ihm", ihm_host, ihm_port)
        ihm_hub = existing_ihm or SungrowModbusHub(
            host=ihm_host,
            port=ihm_port,
            device_id=ihm_unit,
            name="ihm-probe",
            timeout=_PROBE_TIMEOUT,
            retries=_PROBE_RETRIES,
            min_request_interval=MIN_IHM_REQUEST_INTERVAL,
        )
        try:
            ihm_decoded = await ihm_hub.async_read_registers(
                [REGISTERS_BY_KEY["ihm_device_type_code"]],
                device_id=ihm_unit,
            )
        except SungrowModbusError as err:
            _LOGGER.debug("iHM probe failed: %s", err)
            raise _ProbeError("ihm_cannot_connect") from err
        finally:
            if existing_ihm is None:
                await ihm_hub.async_close()
        if ihm_decoded.raw.get("ihm_device_type_code") != IHM_DEVICE_TYPE_CODE:
            raise _ProbeError("not_ihm")
        ihm_found = True

    ac22_found = False
    if data.get(CONF_AC22_ENABLED):
        ac22_host = data.get(CONF_AC22_HOST)
        if not ac22_host:
            raise _ProbeError("ac22_host_required")
        ac22_port = int(data.get(CONF_AC22_PORT, DEFAULT_AC22_PORT))
        ac22_unit = int(data.get(CONF_AC22_DEVICE_ID, DEFAULT_AC22_DEVICE_ID))
        ac22_tls = bool(data.get(CONF_AC22_USE_TLS, DEFAULT_AC22_USE_TLS))
        existing_ac22 = _running_hub(entry, "ac22", ac22_host, ac22_port)
        if existing_ac22 is not None and existing_ac22.use_tls != ac22_tls:
            existing_ac22 = None
        ac22_hub = existing_ac22 or SungrowModbusHub(
            host=ac22_host,
            port=ac22_port,
            device_id=ac22_unit,
            name="ac22-probe",
            timeout=_PROBE_TIMEOUT,
            retries=_PROBE_RETRIES,
            min_request_interval=AC22_REQUEST_INTERVAL,
            use_tls=ac22_tls,
        )
        try:
            await ac22_hub.async_read_registers(
                [REGISTERS_BY_KEY["ac22_device_type_code"]],
                device_id=ac22_unit,
            )
        except SungrowModbusError as err:
            _LOGGER.debug("AC22 probe failed: %s", err)
            raise _ProbeError("ac22_cannot_connect") from err
        finally:
            if existing_ac22 is None:
                await ac22_hub.async_close()
        ac22_found = True

    return _ProbeInfo(
        serial=str(serial),
        model=model or "Hybrid inverter",
        ihm_found=ihm_found,
        ac22_found=ac22_found,
    )


# ---------------------------------------------------------------------------
# PVOutput steps (shared by the config flow and the options flow)
# ---------------------------------------------------------------------------

#: Every option the PVOutput steps own (copied as a block between flows).
PVOUTPUT_OPTION_KEYS: tuple[str, ...] = (
    CONF_PVOUTPUT_ENABLED,
    CONF_PVOUTPUT_API_KEY,
    CONF_PVOUTPUT_SYSTEM_ID,
    CONF_PVOUTPUT_TIER,
    CONF_PVOUTPUT_UPLOAD_MODE,
    CONF_PVOUTPUT_INTERVAL_MODE,
    CONF_PVOUTPUT_STATUS_INTERVAL,
    CONF_PVOUTPUT_DAILY_TIME,
    CONF_PVOUTPUT_CUMULATIVE,
    CONF_PVOUTPUT_SEND_VALUES,
    *(
        option_key(p)
        for p in (
            *PVOUTPUT_STANDARD_PARAMS,
            *PVOUTPUT_EXTENDED_PARAMS,
            *PVOUTPUT_BATTERY_PARAMS,
        )
    ),
)

_PV_DEFAULTS: dict[str, Any] = {
    CONF_PVOUTPUT_TIER: DEFAULT_PVOUTPUT_TIER,
    CONF_PVOUTPUT_UPLOAD_MODE: DEFAULT_PVOUTPUT_UPLOAD_MODE,
    CONF_PVOUTPUT_INTERVAL_MODE: PVOUTPUT_INTERVAL_AUTO,
    CONF_PVOUTPUT_STATUS_INTERVAL: DEFAULT_PVOUTPUT_STATUS_INTERVAL,
    CONF_PVOUTPUT_DAILY_TIME: DEFAULT_PVOUTPUT_DAILY_TIME,
    CONF_PVOUTPUT_CUMULATIVE: False,
    CONF_PVOUTPUT_SEND_VALUES: DEFAULT_PVOUTPUT_SEND_VALUES,
    **{option_key(p): PVOUTPUT_SOURCE_AUTO for p in PVOUTPUT_STANDARD_PARAMS},
    # Battery values default to auto; v7-v12 have no default (do not send).
    **{option_key(p): PVOUTPUT_SOURCE_AUTO for p in PVOUTPUT_BATTERY_PARAMS},
}


def _select(options: list[str], translation_key: str) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=options,
            translation_key=translation_key,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


def pvoutput_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The PVOutput part of an options mapping."""
    return {k: options[k] for k in PVOUTPUT_OPTION_KEYS if k in options}


class _PVOutputSteps:
    """Account -> schedule -> mapping. The host flow implements the finish."""

    hass: HomeAssistant
    _pv: dict[str, Any]
    _pv_system_name: str | None

    def _pv_init(self, current: Mapping[str, Any] | None = None) -> None:
        self._pv = {**_PV_DEFAULTS, **pvoutput_options(current or {})}
        self._pv[CONF_PVOUTPUT_ENABLED] = True
        # v7-v12 now hold entity IDs. Older versions stored internal source
        # keys there; drop those so the field starts as "do not send".
        for param in PVOUTPUT_EXTENDED_PARAMS:
            key = option_key(param)
            if not is_entity_id(self._pv.get(key)):
                self._pv.pop(key, None)
        self._pv_system_name = None

    async def _async_pvoutput_finish(self) -> ConfigFlowResult:
        raise NotImplementedError

    async def async_step_pvoutput_account(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """API key, system ID, account tier and upload mode (validated online)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = str(user_input[CONF_PVOUTPUT_API_KEY]).strip()
            system_id = str(user_input[CONF_PVOUTPUT_SYSTEM_ID]).strip()
            try:
                system = await async_validate_credentials(self.hass, api_key, system_id)
            except PVOutputAuthError:
                errors["base"] = "invalid_auth"
            except PVOutputRateLimitError:
                errors["base"] = "pvoutput_rate_limited"
            except PVOutputBadRequestError:
                errors["base"] = "pvoutput_invalid_system"
            except PVOutputError as err:
                _LOGGER.debug("PVOutput validation failed: %s", err)
                errors["base"] = "pvoutput_cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error validating PVOutput")
                errors["base"] = "unknown"
            else:
                if (
                    user_input[CONF_PVOUTPUT_TIER] == PVOUTPUT_TIER_DONATION
                    and system.donation is False
                ):
                    # PVOutput reports the free hourly limit for this key.
                    errors["base"] = "pvoutput_donation_not_active"
                else:
                    self._pv.update(
                        {
                            CONF_PVOUTPUT_API_KEY: api_key,
                            CONF_PVOUTPUT_SYSTEM_ID: system_id,
                            CONF_PVOUTPUT_TIER: user_input[CONF_PVOUTPUT_TIER],
                            CONF_PVOUTPUT_UPLOAD_MODE: user_input[
                                CONF_PVOUTPUT_UPLOAD_MODE
                            ],
                        }
                    )
                    if system.status_interval is not None:
                        self._pv[CONF_PVOUTPUT_STATUS_INTERVAL] = system.status_interval
                    self._pv_system_name = system.name
                    return await self.async_step_pvoutput_schedule()

        schema = vol.Schema(
            {
                vol.Required(CONF_PVOUTPUT_API_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Required(CONF_PVOUTPUT_SYSTEM_ID): TextSelector(),
                vol.Required(CONF_PVOUTPUT_TIER): _select(
                    [PVOUTPUT_TIER_FREE, PVOUTPUT_TIER_DONATION], "pvoutput_tier"
                ),
                vol.Required(CONF_PVOUTPUT_UPLOAD_MODE): _select(
                    [PVOUTPUT_MODE_LIVE, PVOUTPUT_MODE_DAILY], "pvoutput_upload_mode"
                ),
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined, no-any-return]
            step_id="pvoutput_account",
            data_schema=self.add_suggested_values_to_schema(  # type: ignore[attr-defined]
                schema, {**self._pv, **(user_input or {})}
            ),
            errors=errors,
        )

    async def async_step_pvoutput_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Route to the live or daily schedule step."""
        if self._pv[CONF_PVOUTPUT_UPLOAD_MODE] == PVOUTPUT_MODE_DAILY:
            return await self.async_step_pvoutput_daily()
        return await self.async_step_pvoutput_live()

    async def async_step_pvoutput_live(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Live status: interval (auto from the PVOutput profile, or manual)."""
        if user_input is not None:
            self._pv[CONF_PVOUTPUT_INTERVAL_MODE] = str(
                user_input[CONF_PVOUTPUT_INTERVAL_MODE]
            )
            self._pv[CONF_PVOUTPUT_SEND_VALUES] = str(
                user_input.get(CONF_PVOUTPUT_SEND_VALUES, DEFAULT_PVOUTPUT_SEND_VALUES)
            )
            self._pv[CONF_PVOUTPUT_CUMULATIVE] = bool(
                user_input.get(CONF_PVOUTPUT_CUMULATIVE, False)
            )
            return await self.async_step_pvoutput_mapping()

        schema = vol.Schema(
            {
                vol.Required(CONF_PVOUTPUT_INTERVAL_MODE): _select(
                    [PVOUTPUT_INTERVAL_AUTO, *(str(i) for i in PVOUTPUT_INTERVALS)],
                    "pvoutput_interval_mode",
                ),
                vol.Required(CONF_PVOUTPUT_SEND_VALUES): _select(
                    [PVOUTPUT_SEND_POWER, PVOUTPUT_SEND_ENERGY],
                    "pvoutput_send_values",
                ),
                vol.Required(CONF_PVOUTPUT_CUMULATIVE): BooleanSelector(),
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined, no-any-return]
            step_id="pvoutput_live",
            data_schema=self.add_suggested_values_to_schema(  # type: ignore[attr-defined]
                schema, self._pv
            ),
            description_placeholders=self._pv_placeholders(),
        )

    async def async_step_pvoutput_daily(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Daily output: local time of the once-a-day upload."""
        if user_input is not None:
            self._pv[CONF_PVOUTPUT_DAILY_TIME] = str(
                user_input[CONF_PVOUTPUT_DAILY_TIME]
            )
            return await self._async_pvoutput_finish()

        schema = vol.Schema({vol.Required(CONF_PVOUTPUT_DAILY_TIME): TimeSelector()})
        return self.async_show_form(  # type: ignore[attr-defined, no-any-return]
            step_id="pvoutput_daily",
            data_schema=self.add_suggested_values_to_schema(  # type: ignore[attr-defined]
                schema, self._pv
            ),
            description_placeholders=self._pv_placeholders(),
        )

    def _pv_placeholders(self) -> dict[str, str]:
        return {
            "system": self._pv_system_name or str(self._pv[CONF_PVOUTPUT_SYSTEM_ID]),
            "interval": str(self._pv[CONF_PVOUTPUT_STATUS_INTERVAL]),
        }

    async def async_step_pvoutput_mapping(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Which value feeds each parameter.

        Standard: v2 + v4 (power) or v1 + v3 (energy), plus v5 and v6, from
        Sungrow EMS values. Donation accounts also get b1-b5 (battery, auto by
        default) and v7-v12, each fed from any Home Assistant entity (empty =
        do not send).
        """
        donation = self._pv[CONF_PVOUTPUT_TIER] == PVOUTPUT_TIER_DONATION
        standard = (
            PVOUTPUT_ENERGY_PARAMS
            if self._pv.get(CONF_PVOUTPUT_SEND_VALUES) == PVOUTPUT_SEND_ENERGY
            else PVOUTPUT_POWER_PARAMS
        )
        if user_input is not None:
            selects = standard + (PVOUTPUT_BATTERY_PARAMS if donation else ())
            for param in selects:
                key = option_key(param)
                if key in user_input:
                    self._pv[key] = str(user_input[key])
            if donation:
                for param in PVOUTPUT_EXTENDED_PARAMS:
                    key = option_key(param)
                    value = user_input.get(key)
                    if is_entity_id(value):
                        self._pv[key] = str(value)
                    else:  # cleared: do not send
                        self._pv.pop(key, None)
            return await self._async_pvoutput_finish()

        sources = list(PVOUTPUT_SOURCES)
        fields: dict[Any, Any] = {}
        for param in standard:
            fields[vol.Required(option_key(param))] = _select(
                [PVOUTPUT_SOURCE_AUTO, *sources, PVOUTPUT_SOURCE_NONE],
                "pvoutput_source",
            )
        if donation:
            for param in PVOUTPUT_BATTERY_PARAMS:
                fields[vol.Required(option_key(param))] = _select(
                    [PVOUTPUT_SOURCE_AUTO, PVOUTPUT_SOURCE_NONE, *sources],
                    "pvoutput_source",
                )
            for param in PVOUTPUT_EXTENDED_PARAMS:
                fields[vol.Optional(option_key(param))] = EntitySelector(
                    EntitySelectorConfig()
                )
        return self.async_show_form(  # type: ignore[attr-defined, no-any-return]
            step_id="pvoutput_mapping",
            data_schema=self.add_suggested_values_to_schema(  # type: ignore[attr-defined]
                vol.Schema(fields), self._pv
            ),
        )


class SungrowEmsConfigFlow(_PVOutputSteps, ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Sungrow EMS."""

    VERSION = 1
    MINOR_VERSION = 5

    def __init__(self) -> None:
        super().__init__()
        self._data: dict[str, Any] = {}
        self._title = ""
        #: Probe result of a reconfigure that found a different serial.
        self._replacement: _ProbeInfo | None = None
        self._pv_init()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Initial setup: inverter (required) and iHomeManager (optional)."""
        errors: dict[str, str] = {}
        defaults: Mapping[str, Any] = user_input or {}
        if user_input is not None:
            pvoutput = bool(user_input.get(CONF_PVOUTPUT_ENABLED, False))
            data = _normalise(user_input)
            try:
                info = await _async_probe(data)
            except _ProbeError as err:
                errors["base"] = str(err.args[0])
            except Exception:
                _LOGGER.exception("Unexpected error during Sungrow EMS setup")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info.serial)
                self._abort_if_unique_id_configured()
                self._data = data
                self._title = f"Sungrow {info.model}"
                if pvoutput:
                    return await self.async_step_pvoutput_account()
                return self.async_create_entry(title=self._title, data=data)

        schema = _connection_schema(defaults).extend(
            {
                vol.Required(
                    CONF_PVOUTPUT_ENABLED,
                    default=bool(defaults.get(CONF_PVOUTPUT_ENABLED, False)),
                ): BooleanSelector()
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def _async_pvoutput_finish(self) -> ConfigFlowResult:
        return self.async_create_entry(
            title=self._title, data=self._data, options=dict(self._pv)
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change hosts, ports or unit IDs of an existing entry.

        A different serial number means the inverter was replaced. That goes
        through ``reconfigure_replaced`` for an explicit confirmation.
        """
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        defaults: Mapping[str, Any] = user_input or entry.data
        if user_input is not None:
            data = _reconfigured_data(entry, user_input)
            try:
                info = await _async_probe(data, entry)
            except _ProbeError as err:
                errors["base"] = str(err.args[0])
            except Exception:
                _LOGGER.exception("Unexpected error during Sungrow EMS reconfigure")
                errors["base"] = "unknown"
            else:
                known_serials = {
                    s
                    for s in (entry.unique_id, entry.data.get("replaced_serial"))
                    if s is not None
                }
                if not known_serials or info.serial in known_serials:
                    return self.async_update_reload_and_abort(entry, data=data)
                if self._serial_used_elsewhere(info.serial, entry):
                    return self.async_abort(reason="already_configured")
                self._data = data
                self._replacement = info
                return await self.async_step_reconfigure_replaced()

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_connection_schema(defaults),
            errors=errors,
        )

    async def async_step_reconfigure_replaced(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm that the inverter was replaced (new serial number).

        The entry keeps its unique ID (the first inverter's serial), so the
        device and every entity keep their identity, history and statistics.
        The device page shows the new model and serial after the reload.
        """
        entry = self._get_reconfigure_entry()
        info = self._replacement
        assert info is not None
        if user_input is not None:
            _LOGGER.info(
                "Inverter replaced: serial %s -> %s (%s); entities are kept",
                entry.unique_id,
                info.serial,
                info.model,
            )
            updated = {**self._data, "replaced_serial": info.serial}
            return self.async_update_reload_and_abort(
                entry, data=updated, title=f"Sungrow {info.model}"
            )
        return self.async_show_form(
            step_id="reconfigure_replaced",
            data_schema=vol.Schema({}),
            description_placeholders={
                "old_serial": str(entry.data.get("replaced_serial") or entry.unique_id),
                "new_serial": info.serial,
                "model": info.model,
            },
        )

    def _serial_used_elsewhere(self, serial: str, entry: ConfigEntry) -> bool:
        """True when another entry already owns this inverter."""
        return any(
            serial in (other.unique_id, other.data.get("replaced_serial"))
            for other in self._async_current_entries(include_ignore=False)
            if other.entry_id != entry.entry_id
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SungrowEmsOptionsFlow:
        """Options: polling, reliability and energy model."""
        return SungrowEmsOptionsFlow()


class SungrowEmsOptionsFlow(_PVOutputSteps, OptionsFlowWithReload):
    """Polling intervals, failure threshold, battery capacity, spike
    filter, opt-in control, and the optional PVOutput upload.

    The entry reloads automatically when the options actually change, so a new
    PVOutput schedule, tier or mapping takes effect without a restart.
    """

    def __init__(self) -> None:
        super().__init__()
        self._general: dict[str, Any] = {}
        self._control: dict[str, Any] = {}
        self._free_energy_enabled = False
        self._free_energy: dict[str, Any] = {}
        self._pricing_enabled = False
        self._pricing: dict[str, Any] = {}
        self._planner_enabled = False
        self._planner: dict[str, Any] = {}
        self._pv_enabled = False
        self._pv = {}
        self._pv_system_name = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            inv_unit = int(
                self.config_entry.data.get(
                    CONF_INVERTER_DEVICE_ID, DEFAULT_INVERTER_DEVICE_ID
                )
            )
            bat1 = int(user_input.get(CONF_BATTERY_UNIT, 0))
            bat2 = int(user_input.get(CONF_BATTERY_2_UNIT, 0))
            if (
                (bat1 and bat1 == inv_unit)
                or (bat2 and bat2 == inv_unit)
                or (bat1 and bat2 and bat1 == bat2)
            ):
                errors["base"] = "battery_unit_conflict"
            else:
                self._general = _normalise_options(user_input)
                self._free_energy_enabled = bool(
                    user_input.get(CONF_FREE_ENERGY_ENABLED)
                )
                self._pricing_enabled = bool(user_input.get(CONF_PRICING_ENABLED))
                self._planner_enabled = bool(user_input.get(CONF_PLANNER_ENABLED))
                self._pv_enabled = bool(user_input.get(CONF_PVOUTPUT_ENABLED))
                if user_input.get(CONF_CONTROL_ENABLED):
                    return await self.async_step_control()
                # Off: keep the stored control settings so turning it back on
                # later starts from them.
                self._control = {
                    **control_options(self.config_entry.options),
                    CONF_CONTROL_ENABLED: False,
                }
                return await self._async_after_control()

        current = {
            **_OPTION_DEFAULTS,
            CONF_FREE_ENERGY_ENABLED: False,
            CONF_PRICING_ENABLED: False,
            CONF_PLANNER_ENABLED: False,
            CONF_PVOUTPUT_ENABLED: False,
            CONF_CONTROL_ENABLED: False,
            **self.config_entry.options,
            **(user_input or {}),
        }
        schema = vol.Schema(
            {
                vol.Required(CONF_INVERTER_SCAN_INTERVAL): _number(
                    MIN_SCAN_INTERVAL, MAX_SCAN_INTERVAL, 1, "s"
                ),
                vol.Required(CONF_IHM_SCAN_INTERVAL): _number(
                    MIN_SCAN_INTERVAL, MAX_SCAN_INTERVAL, 1, "s"
                ),
                vol.Required(CONF_TIMEOUT): _number(MIN_TIMEOUT, MAX_TIMEOUT, 0.5, "s"),
                vol.Required(CONF_RETRIES): _number(0, MAX_RETRIES, 1),
                vol.Required(CONF_IHM_REQUEST_INTERVAL): _number(
                    MIN_IHM_REQUEST_INTERVAL, MAX_IHM_REQUEST_INTERVAL, 0.1, "s"
                ),
                vol.Required(CONF_FAILURE_THRESHOLD): _number(
                    MIN_FAILURE_THRESHOLD, MAX_FAILURE_THRESHOLD, 1
                ),
                vol.Required(CONF_BATTERY_CAPACITY): _number(
                    0, MAX_BATTERY_CAPACITY, 0.01, "kWh"
                ),
                vol.Required(CONF_BATTERY_UNIT): _number(0, 247, 1),
                vol.Required(CONF_BATTERY_2_UNIT): _number(0, 247, 1),
                vol.Required(CONF_SPIKE_MAX_JUMP): _number(1, 1000, 1, "kWh"),
                vol.Required(CONF_SPIKE_MAX_DAILY): _number(10, 2000, 1, "kWh"),
                vol.Required(CONF_SPIKE_REBASELINE_COUNT): _number(
                    MIN_SPIKE_REBASELINE_COUNT, MAX_SPIKE_REBASELINE_COUNT, 1
                ),
                vol.Required(CONF_FREE_ENERGY_ENABLED): BooleanSelector(),
                vol.Required(CONF_PRICING_ENABLED, default=False): BooleanSelector(),
                vol.Required(CONF_PLANNER_ENABLED, default=False): BooleanSelector(),
                vol.Required(CONF_CONTROL_ENABLED): BooleanSelector(),
                vol.Required(CONF_PVOUTPUT_ENABLED): BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            errors=errors,
        )

    async def async_step_control(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Control settings (only shown when control is being turned on)."""
        if user_input is not None:
            self._control = {
                CONF_CONTROL_ENABLED: True,
                CONF_FORCE_CHARGE_TIMEOUT: int(
                    user_input.get(
                        CONF_FORCE_CHARGE_TIMEOUT, DEFAULT_FORCE_CHARGE_TIMEOUT
                    )
                ),
            }
            return await self._async_after_control()
        current = {
            CONF_FORCE_CHARGE_TIMEOUT: DEFAULT_FORCE_CHARGE_TIMEOUT,
            **control_options(self.config_entry.options),
        }
        schema = vol.Schema(
            {
                vol.Required(CONF_FORCE_CHARGE_TIMEOUT): _number(
                    MIN_FORCE_CHARGE_TIMEOUT, MAX_FORCE_CHARGE_TIMEOUT, 5, "min"
                ),
            }
        )
        return self.async_show_form(
            step_id="control",
            data_schema=self.add_suggested_values_to_schema(schema, current),
        )

    async def _async_after_control(self) -> ConfigFlowResult:
        if self._free_energy_enabled:
            return await self.async_step_free_energy()
        self._free_energy = {
            **free_energy_options(self.config_entry.options),
            CONF_FREE_ENERGY_ENABLED: False,
        }
        return await self._async_after_free_energy()

    async def async_step_free_energy(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Free-energy window start, end and optional daily import cap."""
        errors: dict[str, str] = {}
        if user_input is not None:
            start = str(
                user_input.get(CONF_FREE_ENERGY_START, DEFAULT_FREE_ENERGY_START)
            )
            end = str(user_input.get(CONF_FREE_ENERGY_END, DEFAULT_FREE_ENERGY_END))
            cap = float(user_input.get(CONF_FREE_ENERGY_CAP, DEFAULT_FREE_ENERGY_CAP))
            if start == end:
                errors["base"] = "free_energy_same_time"
            else:
                self._free_energy = {
                    CONF_FREE_ENERGY_ENABLED: True,
                    CONF_FREE_ENERGY_START: start,
                    CONF_FREE_ENERGY_END: end,
                    CONF_FREE_ENERGY_CAP: cap,
                }
                return await self._async_after_free_energy()

        current = {
            CONF_FREE_ENERGY_START: DEFAULT_FREE_ENERGY_START,
            CONF_FREE_ENERGY_END: DEFAULT_FREE_ENERGY_END,
            CONF_FREE_ENERGY_CAP: DEFAULT_FREE_ENERGY_CAP,
            **free_energy_options(self.config_entry.options),
            **(user_input or {}),
        }
        schema = vol.Schema(
            {
                vol.Required(CONF_FREE_ENERGY_START): TimeSelector(),
                vol.Required(CONF_FREE_ENERGY_END): TimeSelector(),
                vol.Required(CONF_FREE_ENERGY_CAP): _number(
                    0, MAX_FREE_ENERGY_CAP, 0.5, "kWh"
                ),
            }
        )
        return self.async_show_form(
            step_id="free_energy",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            errors=errors,
        )

    async def _async_after_free_energy(self) -> ConfigFlowResult:
        if self._pricing_enabled:
            return await self.async_step_pricing()
        self._pricing = {
            **pricing_options(self.config_entry.options),
            CONF_PRICING_ENABLED: False,
        }
        return await self._async_after_pricing()

    async def async_step_pricing(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Electricity import & feed-in tariff schedule (purely local, read-only)."""
        if user_input is not None:
            self._pricing = {
                CONF_PRICING_ENABLED: True,
                CONF_PRICING_DAILY_SUPPLY: float(
                    user_input.get(
                        CONF_PRICING_DAILY_SUPPLY, DEFAULT_PRICING_DAILY_SUPPLY
                    )
                ),
                CONF_PRICING_SHOULDER_RATE: float(
                    user_input.get(
                        CONF_PRICING_SHOULDER_RATE, DEFAULT_PRICING_SHOULDER_RATE
                    )
                ),
                CONF_PRICING_PEAK_START: str(
                    user_input.get(CONF_PRICING_PEAK_START, DEFAULT_PRICING_PEAK_START)
                ),
                CONF_PRICING_PEAK_END: str(
                    user_input.get(CONF_PRICING_PEAK_END, DEFAULT_PRICING_PEAK_END)
                ),
                CONF_PRICING_PEAK_RATE: float(
                    user_input.get(CONF_PRICING_PEAK_RATE, DEFAULT_PRICING_PEAK_RATE)
                ),
                CONF_PRICING_PEAK_WEEKDAYS_ONLY: bool(
                    user_input.get(
                        CONF_PRICING_PEAK_WEEKDAYS_ONLY,
                        DEFAULT_PRICING_PEAK_WEEKDAYS_ONLY,
                    )
                ),
                CONF_PRICING_OFFPEAK_START: str(
                    user_input.get(
                        CONF_PRICING_OFFPEAK_START, DEFAULT_PRICING_OFFPEAK_START
                    )
                ),
                CONF_PRICING_OFFPEAK_END: str(
                    user_input.get(
                        CONF_PRICING_OFFPEAK_END, DEFAULT_PRICING_OFFPEAK_END
                    )
                ),
                CONF_PRICING_OFFPEAK_RATE: float(
                    user_input.get(
                        CONF_PRICING_OFFPEAK_RATE, DEFAULT_PRICING_OFFPEAK_RATE
                    )
                ),
                CONF_PRICING_SPECIAL_START: str(
                    user_input.get(
                        CONF_PRICING_SPECIAL_START, DEFAULT_PRICING_SPECIAL_START
                    )
                ),
                CONF_PRICING_SPECIAL_END: str(
                    user_input.get(
                        CONF_PRICING_SPECIAL_END, DEFAULT_PRICING_SPECIAL_END
                    )
                ),
                CONF_PRICING_SPECIAL_RATE: float(
                    user_input.get(
                        CONF_PRICING_SPECIAL_RATE, DEFAULT_PRICING_SPECIAL_RATE
                    )
                ),
                CONF_PRICING_SPECIAL_CAP: float(
                    user_input.get(
                        CONF_PRICING_SPECIAL_CAP, DEFAULT_PRICING_SPECIAL_CAP
                    )
                ),
                CONF_PRICING_FIT_DEFAULT: float(
                    user_input.get(
                        CONF_PRICING_FIT_DEFAULT, DEFAULT_PRICING_FIT_DEFAULT
                    )
                ),
                CONF_PRICING_FIT_PEAK_START: str(
                    user_input.get(
                        CONF_PRICING_FIT_PEAK_START, DEFAULT_PRICING_FIT_PEAK_START
                    )
                ),
                CONF_PRICING_FIT_PEAK_END: str(
                    user_input.get(
                        CONF_PRICING_FIT_PEAK_END, DEFAULT_PRICING_FIT_PEAK_END
                    )
                ),
                CONF_PRICING_FIT_PEAK_RATE: float(
                    user_input.get(
                        CONF_PRICING_FIT_PEAK_RATE, DEFAULT_PRICING_FIT_PEAK_RATE
                    )
                ),
                CONF_PRICING_FIT_PEAK_CAP: float(
                    user_input.get(
                        CONF_PRICING_FIT_PEAK_CAP, DEFAULT_PRICING_FIT_PEAK_CAP
                    )
                ),
            }
            for key in (CONF_PRICING_IMPORT_PRICE_ENTITY, CONF_PRICING_FIT_ENTITY):
                raw = user_input.get(key)
                if raw is not None and str(raw).strip():
                    self._pricing[key] = str(raw).strip()
            return await self._async_after_pricing()

        currency = self.hass.config.currency or "$"
        rate_unit = f"{currency}/kWh"
        day_unit = f"{currency}/day"
        stored_pricing = {
            k: v
            for k, v in pricing_options(self.config_entry.options).items()
            if k not in (CONF_PRICING_IMPORT_PRICE_ENTITY, CONF_PRICING_FIT_ENTITY)
            or (isinstance(v, str) and v.strip())
        }
        current = {
            CONF_PRICING_DAILY_SUPPLY: DEFAULT_PRICING_DAILY_SUPPLY,
            CONF_PRICING_SHOULDER_RATE: DEFAULT_PRICING_SHOULDER_RATE,
            CONF_PRICING_PEAK_START: DEFAULT_PRICING_PEAK_START,
            CONF_PRICING_PEAK_END: DEFAULT_PRICING_PEAK_END,
            CONF_PRICING_PEAK_RATE: DEFAULT_PRICING_PEAK_RATE,
            CONF_PRICING_PEAK_WEEKDAYS_ONLY: DEFAULT_PRICING_PEAK_WEEKDAYS_ONLY,
            CONF_PRICING_OFFPEAK_START: DEFAULT_PRICING_OFFPEAK_START,
            CONF_PRICING_OFFPEAK_END: DEFAULT_PRICING_OFFPEAK_END,
            CONF_PRICING_OFFPEAK_RATE: DEFAULT_PRICING_OFFPEAK_RATE,
            CONF_PRICING_SPECIAL_START: DEFAULT_PRICING_SPECIAL_START,
            CONF_PRICING_SPECIAL_END: DEFAULT_PRICING_SPECIAL_END,
            CONF_PRICING_SPECIAL_RATE: DEFAULT_PRICING_SPECIAL_RATE,
            CONF_PRICING_SPECIAL_CAP: DEFAULT_PRICING_SPECIAL_CAP,
            CONF_PRICING_FIT_DEFAULT: DEFAULT_PRICING_FIT_DEFAULT,
            CONF_PRICING_FIT_PEAK_START: DEFAULT_PRICING_FIT_PEAK_START,
            CONF_PRICING_FIT_PEAK_END: DEFAULT_PRICING_FIT_PEAK_END,
            CONF_PRICING_FIT_PEAK_RATE: DEFAULT_PRICING_FIT_PEAK_RATE,
            CONF_PRICING_FIT_PEAK_CAP: DEFAULT_PRICING_FIT_PEAK_CAP,
            **stored_pricing,
        }
        schema = vol.Schema(
            {
                vol.Required(CONF_PRICING_DAILY_SUPPLY): _number(
                    0, MAX_PRICING_DAILY_SUPPLY, "any", day_unit
                ),
                vol.Optional(CONF_PRICING_IMPORT_PRICE_ENTITY): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_PRICING_FIT_ENTITY): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(CONF_PRICING_SHOULDER_RATE): _number(
                    MIN_PRICING_RATE, MAX_PRICING_RATE, "any", rate_unit
                ),
                vol.Required(CONF_PRICING_PEAK_START): TimeSelector(),
                vol.Required(CONF_PRICING_PEAK_END): TimeSelector(),
                vol.Required(CONF_PRICING_PEAK_RATE): _number(
                    MIN_PRICING_RATE, MAX_PRICING_RATE, "any", rate_unit
                ),
                vol.Required(CONF_PRICING_PEAK_WEEKDAYS_ONLY): BooleanSelector(),
                vol.Required(CONF_PRICING_OFFPEAK_START): TimeSelector(),
                vol.Required(CONF_PRICING_OFFPEAK_END): TimeSelector(),
                vol.Required(CONF_PRICING_OFFPEAK_RATE): _number(
                    MIN_PRICING_RATE, MAX_PRICING_RATE, "any", rate_unit
                ),
                vol.Required(CONF_PRICING_SPECIAL_START): TimeSelector(),
                vol.Required(CONF_PRICING_SPECIAL_END): TimeSelector(),
                vol.Required(CONF_PRICING_SPECIAL_RATE): _number(
                    MIN_PRICING_RATE, MAX_PRICING_RATE, "any", rate_unit
                ),
                vol.Required(CONF_PRICING_SPECIAL_CAP): _number(
                    0, MAX_PRICING_CAP, 0.5, "kWh"
                ),
                vol.Required(CONF_PRICING_FIT_DEFAULT): _number(
                    MIN_PRICING_RATE, MAX_PRICING_RATE, "any", rate_unit
                ),
                vol.Required(CONF_PRICING_FIT_PEAK_START): TimeSelector(),
                vol.Required(CONF_PRICING_FIT_PEAK_END): TimeSelector(),
                vol.Required(CONF_PRICING_FIT_PEAK_RATE): _number(
                    MIN_PRICING_RATE, MAX_PRICING_RATE, "any", rate_unit
                ),
                vol.Required(CONF_PRICING_FIT_PEAK_CAP): _number(
                    0, MAX_PRICING_CAP, 0.5, "kWh"
                ),
            }
        )
        return self.async_show_form(
            step_id="pricing",
            data_schema=self.add_suggested_values_to_schema(schema, current),
        )

    async def _async_after_pricing(self) -> ConfigFlowResult:
        if self._planner_enabled:
            return await self.async_step_planner()
        self._planner = {
            **planner_options(self.config_entry.options),
            CONF_PLANNER_ENABLED: False,
        }
        return await self._async_after_planner()

    async def async_step_planner(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Battery & overnight load planner settings (purely local, read-only)."""
        if user_input is not None:
            planner_data: dict[str, Any] = {
                CONF_PLANNER_ENABLED: True,
                CONF_PLANNER_SOLAR_START: str(
                    user_input.get(
                        CONF_PLANNER_SOLAR_START, DEFAULT_PLANNER_SOLAR_START
                    )
                ),
                CONF_PLANNER_SAFETY_BUFFER_SOC: float(
                    user_input.get(
                        CONF_PLANNER_SAFETY_BUFFER_SOC,
                        DEFAULT_PLANNER_SAFETY_BUFFER_SOC,
                    )
                ),
                CONF_PLANNER_FALLBACK_LOAD_KW: float(
                    user_input.get(
                        CONF_PLANNER_FALLBACK_LOAD_KW,
                        DEFAULT_PLANNER_FALLBACK_LOAD_KW,
                    )
                ),
                CONF_PLANNER_LEARNING_DAYS: int(
                    user_input.get(
                        CONF_PLANNER_LEARNING_DAYS, DEFAULT_PLANNER_LEARNING_DAYS
                    )
                ),
                CONF_PLANNER_WEEKEND_SPLIT: bool(
                    user_input.get(
                        CONF_PLANNER_WEEKEND_SPLIT, DEFAULT_PLANNER_WEEKEND_SPLIT
                    )
                ),
                CONF_PLANNER_LOW_SOLAR_KWH: float(
                    user_input.get(
                        CONF_PLANNER_LOW_SOLAR_KWH, DEFAULT_PLANNER_LOW_SOLAR_KWH
                    )
                ),
                CONF_PLANNER_CALIBRATION_ENABLED: bool(
                    user_input.get(
                        CONF_PLANNER_CALIBRATION_ENABLED,
                        DEFAULT_PLANNER_CALIBRATION_ENABLED,
                    )
                ),
            }
            for key in (
                CONF_PLANNER_FORECAST_TODAY,
                CONF_PLANNER_FORECAST_TOMORROW,
                CONF_PLANNER_FORECAST_REMAINING_TODAY,
            ):
                raw = user_input.get(key)
                if raw is not None and str(raw).strip():
                    planner_data[key] = str(raw).strip()
            self._planner = planner_data
            return await self._async_after_planner()

        stored = {
            k: v
            for k, v in planner_options(self.config_entry.options).items()
            if k
            not in (
                CONF_PLANNER_FORECAST_TODAY,
                CONF_PLANNER_FORECAST_TOMORROW,
                CONF_PLANNER_FORECAST_REMAINING_TODAY,
            )
            or (isinstance(v, str) and v.strip())
        }
        current = {
            CONF_PLANNER_SOLAR_START: DEFAULT_PLANNER_SOLAR_START,
            CONF_PLANNER_SAFETY_BUFFER_SOC: DEFAULT_PLANNER_SAFETY_BUFFER_SOC,
            CONF_PLANNER_FALLBACK_LOAD_KW: DEFAULT_PLANNER_FALLBACK_LOAD_KW,
            CONF_PLANNER_LEARNING_DAYS: DEFAULT_PLANNER_LEARNING_DAYS,
            CONF_PLANNER_WEEKEND_SPLIT: DEFAULT_PLANNER_WEEKEND_SPLIT,
            CONF_PLANNER_LOW_SOLAR_KWH: DEFAULT_PLANNER_LOW_SOLAR_KWH,
            CONF_PLANNER_CALIBRATION_ENABLED: DEFAULT_PLANNER_CALIBRATION_ENABLED,
            **stored,
        }
        schema = vol.Schema(
            {
                vol.Required(CONF_PLANNER_SOLAR_START): TimeSelector(),
                vol.Required(CONF_PLANNER_SAFETY_BUFFER_SOC): _number(
                    MIN_PLANNER_SAFETY_BUFFER_SOC,
                    MAX_PLANNER_SAFETY_BUFFER_SOC,
                    1,
                    "%",
                ),
                vol.Required(CONF_PLANNER_FALLBACK_LOAD_KW): _number(
                    MIN_PLANNER_FALLBACK_LOAD_KW,
                    MAX_PLANNER_FALLBACK_LOAD_KW,
                    0.05,
                    "kW",
                ),
                vol.Required(CONF_PLANNER_LEARNING_DAYS): _number(
                    MIN_PLANNER_LEARNING_DAYS,
                    MAX_PLANNER_LEARNING_DAYS,
                    1,
                    "days",
                ),
                vol.Required(CONF_PLANNER_WEEKEND_SPLIT): BooleanSelector(),
                vol.Optional(CONF_PLANNER_FORECAST_TODAY): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_PLANNER_FORECAST_TOMORROW): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_PLANNER_FORECAST_REMAINING_TODAY): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(CONF_PLANNER_LOW_SOLAR_KWH): _number(
                    0, MAX_PLANNER_LOW_SOLAR_KWH, 0.5, "kWh"
                ),
                vol.Required(CONF_PLANNER_CALIBRATION_ENABLED): BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="planner",
            data_schema=self.add_suggested_values_to_schema(schema, current),
        )

    async def _async_after_planner(self) -> ConfigFlowResult:
        if self._pv_enabled:
            self._pv_init(self.config_entry.options)
            return await self.async_step_pvoutput_account()
        # Off: keep the stored PVOutput settings so turning it back on later
        # starts from them.
        return self.async_create_entry(
            data={
                **self._general,
                **pvoutput_options(self.config_entry.options),
                **self._control,
                **self._free_energy,
                **self._pricing,
                **self._planner,
                CONF_PVOUTPUT_ENABLED: False,
            }
        )

    async def _async_pvoutput_finish(self) -> ConfigFlowResult:
        return self.async_create_entry(
            data={
                **self._general,
                **self._control,
                **self._free_energy,
                **self._pricing,
                **self._planner,
                **self._pv,
            }
        )


CONTROL_OPTION_KEYS: tuple[str, ...] = (
    CONF_CONTROL_ENABLED,
    CONF_FORCE_CHARGE_TIMEOUT,
)


def control_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The control settings stored in an options mapping."""
    return {k: options[k] for k in CONTROL_OPTION_KEYS if k in options}


FREE_ENERGY_OPTION_KEYS: tuple[str, ...] = (
    CONF_FREE_ENERGY_ENABLED,
    CONF_FREE_ENERGY_START,
    CONF_FREE_ENERGY_END,
    CONF_FREE_ENERGY_CAP,
)


def free_energy_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The free-energy window settings stored in an options mapping."""
    return {k: options[k] for k in FREE_ENERGY_OPTION_KEYS if k in options}


PRICING_OPTION_KEYS: tuple[str, ...] = (
    CONF_PRICING_ENABLED,
    CONF_PRICING_DAILY_SUPPLY,
    CONF_PRICING_SHOULDER_RATE,
    CONF_PRICING_PEAK_START,
    CONF_PRICING_PEAK_END,
    CONF_PRICING_PEAK_RATE,
    CONF_PRICING_PEAK_WEEKDAYS_ONLY,
    CONF_PRICING_OFFPEAK_START,
    CONF_PRICING_OFFPEAK_END,
    CONF_PRICING_OFFPEAK_RATE,
    CONF_PRICING_SPECIAL_START,
    CONF_PRICING_SPECIAL_END,
    CONF_PRICING_SPECIAL_RATE,
    CONF_PRICING_SPECIAL_CAP,
    CONF_PRICING_FIT_DEFAULT,
    CONF_PRICING_FIT_PEAK_START,
    CONF_PRICING_FIT_PEAK_END,
    CONF_PRICING_FIT_PEAK_RATE,
    CONF_PRICING_FIT_PEAK_CAP,
    CONF_PRICING_IMPORT_PRICE_ENTITY,
    CONF_PRICING_FIT_ENTITY,
)


def pricing_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The electricity pricing settings stored in an options mapping."""
    return {k: options[k] for k in PRICING_OPTION_KEYS if k in options}


PLANNER_OPTION_KEYS: tuple[str, ...] = (
    CONF_PLANNER_ENABLED,
    CONF_PLANNER_SOLAR_START,
    CONF_PLANNER_SAFETY_BUFFER_SOC,
    CONF_PLANNER_FALLBACK_LOAD_KW,
    CONF_PLANNER_LEARNING_DAYS,
    CONF_PLANNER_WEEKEND_SPLIT,
    CONF_PLANNER_FORECAST_TODAY,
    CONF_PLANNER_FORECAST_TOMORROW,
    CONF_PLANNER_FORECAST_REMAINING_TODAY,
    CONF_PLANNER_LOW_SOLAR_KWH,
    CONF_PLANNER_CALIBRATION_ENABLED,
)


def planner_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The overnight planner settings stored in an options mapping."""
    return {k: options[k] for k in PLANNER_OPTION_KEYS if k in options}


_OPTION_DEFAULTS: dict[str, Any] = {
    CONF_INVERTER_SCAN_INTERVAL: DEFAULT_INVERTER_SCAN_INTERVAL,
    CONF_IHM_SCAN_INTERVAL: DEFAULT_IHM_SCAN_INTERVAL,
    CONF_TIMEOUT: DEFAULT_TIMEOUT,
    CONF_RETRIES: DEFAULT_RETRIES,
    CONF_IHM_REQUEST_INTERVAL: DEFAULT_IHM_REQUEST_INTERVAL,
    CONF_FAILURE_THRESHOLD: DEFAULT_FAILURE_THRESHOLD,
    CONF_BATTERY_CAPACITY: DEFAULT_BATTERY_CAPACITY_OPTION,
    CONF_BATTERY_UNIT: DEFAULT_BATTERY_UNIT,
    CONF_BATTERY_2_UNIT: DEFAULT_BATTERY_2_UNIT,
    CONF_SPIKE_MAX_JUMP: DEFAULT_SPIKE_MAX_JUMP,
    CONF_SPIKE_MAX_DAILY: DEFAULT_SPIKE_MAX_DAILY,
    CONF_SPIKE_REBASELINE_COUNT: DEFAULT_SPIKE_REBASELINE_COUNT,
}

_OPTION_INTS = (
    CONF_INVERTER_SCAN_INTERVAL,
    CONF_IHM_SCAN_INTERVAL,
    CONF_RETRIES,
    CONF_FAILURE_THRESHOLD,
    CONF_BATTERY_UNIT,
    CONF_BATTERY_2_UNIT,
    CONF_SPIKE_REBASELINE_COUNT,
)


def _normalise_options(user_input: Mapping[str, Any]) -> dict[str, Any]:
    options: dict[str, Any] = {}
    for key, default in _OPTION_DEFAULTS.items():
        value = user_input.get(key, default)
        options[key] = int(value) if key in _OPTION_INTS else float(value)
    return options
