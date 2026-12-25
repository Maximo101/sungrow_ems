"""Constants for the Sungrow EMS integration (local Modbus TCP telemetry and opt-in control)."""

from __future__ import annotations

from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "sungrow_ems"
MANUFACTURER: Final = "Sungrow"

#: Appended to every entity unique_id so this integration can run beside the
#: original ``sungrow`` integration without registry collisions.
UNIQUE_ID_SUFFIX: Final = "_ems"

#: Device names. The inverter is named after its model as read from the
#: device type code (e.g. "SH10RS"); DEVICE_NAME_INVERTER is only used until
#: the model is known or when the code is not in the protocol's table.
#: Home Assistant shows entities as "<device name> <entity name>", e.g.
#: "SH10RS Daily PV generation" and "iHM Battery SoC".
DEVICE_NAME_INVERTER: Final = "Inverter"
DEVICE_NAME_IHM: Final = "iHM"
DEVICE_NAME_AC22: Final = "AC22E-01"
DEVICE_NAME_BATTERY: Final = "Battery"
DEVICE_NAME_BATTERY_2: Final = "Battery 2"

#: Entity ID prefix per device. Entity IDs are set from these rather than
#: derived from the device name, so they stay
#: ``sensor.sungrow_ems_inverter_*`` / ``sensor.sungrow_ems_ihomemanager_*`` /
#: ``sensor.sungrow_ems_ev_charger_*`` / ``sensor.sungrow_ems_battery_*`` /
#: ``sensor.sungrow_ems_battery_2_*``
#: (as in every earlier version) whatever the devices are called and
#: whichever area they are in. Existing installs keep the entity IDs stored
#: in the entity registry in any case.
ENTITY_ID_PREFIX_INVERTER: Final = "sungrow_ems_inverter"
ENTITY_ID_PREFIX_IHM: Final = "sungrow_ems_ihomemanager"
ENTITY_ID_PREFIX_AC22: Final = "sungrow_ems_ev_charger"
ENTITY_ID_PREFIX_BATTERY: Final = "sungrow_ems_battery"
ENTITY_ID_PREFIX_BATTERY_2: Final = "sungrow_ems_battery_2"

#: Platforms set up by __init__.py. NUMBER and SELECT only create entities
#: when "Enable control" is on in the options; otherwise they add nothing and
#: the integration stays read-only.
PLATFORMS: Final[list[Platform]] = [
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
]

# ---------------------------------------------------------------------------
# Config entry data: connection settings (config flow / reconfigure)
# ---------------------------------------------------------------------------
CONF_INVERTER_HOST: Final = "inverter_host"
CONF_INVERTER_PORT: Final = "inverter_port"
CONF_INVERTER_DEVICE_ID: Final = "inverter_device_id"

CONF_IHM_ENABLED: Final = "ihm_enabled"
CONF_IHM_HOST: Final = "ihm_host"
CONF_IHM_PORT: Final = "ihm_port"
CONF_IHM_DEVICE_ID: Final = "ihm_device_id"

CONF_AC22_ENABLED: Final = "ac22_enabled"
CONF_AC22_HOST: Final = "ac22_host"
CONF_AC22_PORT: Final = "ac22_port"
CONF_AC22_DEVICE_ID: Final = "ac22_device_id"
CONF_AC22_USE_TLS: Final = "ac22_use_tls"

DEFAULT_INVERTER_PORT: Final = 502
DEFAULT_INVERTER_DEVICE_ID: Final = 1

#: iHM listens on 502, 503 and 504, one TCP connection per port ([IHM] 1.2).
#: 503 by default; set 504 while another client still holds 503.
DEFAULT_IHM_PORT: Final = 503
#: [IHM] 1: "The iHM Communication Address is 247" (not changeable).
DEFAULT_IHM_DEVICE_ID: Final = 247

#: Sungrow AC22E-01 EV charger defaults to Modbus TCP over TLS 1.2 on port 516
#: (self-signed certificate, standard MBAP framing, unit ID 248).
DEFAULT_AC22_PORT: Final = 516
DEFAULT_AC22_DEVICE_ID: Final = 248
DEFAULT_AC22_USE_TLS: Final = True
DEFAULT_AC22_SCAN_INTERVAL: Final = 10
AC22_REQUEST_INTERVAL: Final = 0.2

# ---------------------------------------------------------------------------
# Options flow
# ---------------------------------------------------------------------------
CONF_INVERTER_SCAN_INTERVAL: Final = "inverter_scan_interval"
CONF_IHM_SCAN_INTERVAL: Final = "ihm_scan_interval"
CONF_TIMEOUT: Final = "timeout"
CONF_RETRIES: Final = "retries"
CONF_IHM_REQUEST_INTERVAL: Final = "ihm_request_interval"
CONF_FAILURE_THRESHOLD: Final = "failure_threshold"
CONF_BATTERY_CAPACITY: Final = "battery_capacity"
#: Optional Modbus unit ID of an SBR battery stack behind the inverter's
#: WiNet-S socket (typically 2). 0 = disabled. Never opens a second connection.
CONF_BATTERY_UNIT: Final = "battery_unit"
DEFAULT_BATTERY_UNIT: Final = 0
CONF_BATTERY_2_UNIT: Final = "battery_2_unit"
DEFAULT_BATTERY_2_UNIT: Final = 0
#: Retired in 0.2.0 (config entry 1.4): removed from stored options.
CONF_DISCHARGE_EFFICIENCY: Final = "discharge_efficiency"
CONF_SPIKE_MAX_JUMP: Final = "spike_max_jump"
CONF_SPIKE_MAX_DAILY: Final = "spike_max_daily"
CONF_SPIKE_REBASELINE_COUNT: Final = "spike_rebaseline_count"

# Poll intervals, seconds. The iHM needs >= 1 s per request and does about
# 3 requests per fast poll, so 10 s is the realistic floor there.
DEFAULT_INVERTER_SCAN_INTERVAL: Final = 10
DEFAULT_IHM_SCAN_INTERVAL: Final = 10
MIN_SCAN_INTERVAL: Final = 5
MAX_SCAN_INTERVAL: Final = 300

#: Per-request response timeout, seconds.
DEFAULT_TIMEOUT: Final = 3.0
MIN_TIMEOUT: Final = 1.0
MAX_TIMEOUT: Final = 10.0

#: Extra attempts per request after the first (timeouts, dropped sockets,
#: busy/gateway exception codes).
DEFAULT_RETRIES: Final = 2
MAX_RETRIES: Final = 5

#: Minimum gap between iHM requests, seconds ([IHM] 1.2 item 6: 1000 ms).
DEFAULT_IHM_REQUEST_INTERVAL: Final = 1.0
MIN_IHM_REQUEST_INTERVAL: Final = 1.0
MAX_IHM_REQUEST_INTERVAL: Final = 5.0

#: The inverter (via WiNet-S) has no documented pacing requirement.
INVERTER_REQUEST_INTERVAL: Final = 0.0

#: Consecutive failed polls before a coordinator raises UpdateFailed and
#: entities go unavailable. Until then, last-known-good values are kept.
DEFAULT_FAILURE_THRESHOLD: Final = 6
MIN_FAILURE_THRESHOLD: Final = 1
MAX_FAILURE_THRESHOLD: Final = 60

# ---------------------------------------------------------------------------
# Energy model defaults (ported from configuration.yaml)
# ---------------------------------------------------------------------------
#: Option value. 0 = auto: use what the hardware reports (iHM 8147, then
#: inverter 13039, then inverter 5639). There is deliberately no hard-coded
#: capacity: if nothing reports one, Battery usable energy is unavailable.
DEFAULT_BATTERY_CAPACITY_OPTION: Final = 0.0
MAX_BATTERY_CAPACITY: Final = 200.0


#: Grid Import/Export Safe: reject a single jump on a cumulative meter larger
#: than this (kWh).
DEFAULT_SPIKE_MAX_JUMP: Final = 50.0
#: Reject a daily total above this (kWh).
DEFAULT_SPIKE_MAX_DAILY: Final = 200.0
#: Accept a new baseline after this many consecutive, mutually consistent
#: readings (prevents the YAML version's permanent latch).
DEFAULT_SPIKE_REBASELINE_COUNT: Final = 3
MIN_SPIKE_REBASELINE_COUNT: Final = 2
MAX_SPIKE_REBASELINE_COUNT: Final = 30

#: Riemann integration (Total Battery Charge Cumulative): an interval longer
#: than this between samples is skipped rather than integrated, so a restart
#: or outage never adds "last power x downtime".
INTEGRATION_MAX_GAP_SECONDS: Final = 300.0

#: Battery time estimates average the battery power over this many seconds, so
#: a kettle or a passing cloud does not make the estimate jump on every poll.
BATTERY_POWER_AVERAGE_SECONDS: Final = 120.0
#: Below this average power (W) no time estimate is given (it would run to
#: hundreds of hours). Also the idle band for Battery status when the
#: inverter's power-flow bits (13001) are not available.
BATTERY_IDLE_POWER_W: Final = 50.0
#: Grace window (minutes) either side of local midnight so clock drift of up to
#: ±5 minutes between the inverter and Home Assistant never poisons daily PV
#: calibration or causes midnight spikes in daily energy balance sensors.
MIDNIGHT_CLOCK_SKEW_MINUTES: Final = 5

# ---------------------------------------------------------------------------
# Hub internals
# ---------------------------------------------------------------------------
#: Seconds before retrying a register span that the device rejected.
UNSUPPORTED_RETRY_SECONDS: Final = 3600.0
#: Seconds before throwing away a learned block split and trying the full
#: block again (recovers from a transient rejection).
PLAN_RESET_SECONDS: Final = 6 * 3600.0
#: Ceiling for the exponential reconnect backoff, seconds.
RECONNECT_BACKOFF_MAX: Final = 60.0

# ---------------------------------------------------------------------------
# PVOutput.org uploader (optional, off by default). Stored in entry.options.
# This is the only part of the integration that talks to the internet; it
# only reads coordinator data and never touches the Modbus devices.
# ---------------------------------------------------------------------------
CONF_PVOUTPUT_ENABLED: Final = "pvoutput_enabled"
CONF_PVOUTPUT_API_KEY: Final = "pvoutput_api_key"
CONF_PVOUTPUT_SYSTEM_ID: Final = "pvoutput_system_id"
CONF_PVOUTPUT_TIER: Final = "pvoutput_tier"
CONF_PVOUTPUT_UPLOAD_MODE: Final = "pvoutput_upload_mode"
CONF_PVOUTPUT_INTERVAL_MODE: Final = "pvoutput_interval_mode"
#: Status Interval read from the PVOutput system profile (getsystem.jsp).
CONF_PVOUTPUT_STATUS_INTERVAL: Final = "pvoutput_status_interval"
CONF_PVOUTPUT_DAILY_TIME: Final = "pvoutput_daily_time"
#: Send v1 as the lifetime PV counter with c1=2 instead of today's total.
CONF_PVOUTPUT_CUMULATIVE: Final = "pvoutput_cumulative"
#: Source mapping per PVOutput parameter: "pvoutput_v1" ... "pvoutput_v12",
#: "pvoutput_b1" ... "pvoutput_b5".
CONF_PVOUTPUT_V_PREFIX: Final = "pvoutput_"
#: Live status sends either power (v2 + v4, recommended) or energy (v1 + v3).
CONF_PVOUTPUT_SEND_VALUES: Final = "pvoutput_send_values"

PVOUTPUT_TIER_FREE: Final = "free"
PVOUTPUT_TIER_DONATION: Final = "donation"
PVOUTPUT_MODE_LIVE: Final = "live"
PVOUTPUT_MODE_DAILY: Final = "daily"
PVOUTPUT_INTERVAL_AUTO: Final = "auto"
PVOUTPUT_INTERVALS: Final[tuple[int, ...]] = (5, 10, 15)
PVOUTPUT_SEND_POWER: Final = "power"
PVOUTPUT_SEND_ENERGY: Final = "energy"

DEFAULT_PVOUTPUT_TIER: Final = PVOUTPUT_TIER_FREE
DEFAULT_PVOUTPUT_UPLOAD_MODE: Final = PVOUTPUT_MODE_LIVE
DEFAULT_PVOUTPUT_STATUS_INTERVAL: Final = 5
DEFAULT_PVOUTPUT_DAILY_TIME: Final = "23:55:00"
DEFAULT_PVOUTPUT_SEND_VALUES: Final = PVOUTPUT_SEND_POWER

#: Standard parameters (every account) and extended ones (donation only).
PVOUTPUT_STANDARD_PARAMS: Final[tuple[str, ...]] = ("v1", "v2", "v3", "v4", "v5", "v6")
#: Standard parameters sent per "send values" choice. PVOutput derives the
#: other pair itself, so only one of v1+v3 / v2+v4 is sent.
PVOUTPUT_POWER_PARAMS: Final[tuple[str, ...]] = ("v2", "v4", "v5", "v6")
PVOUTPUT_ENERGY_PARAMS: Final[tuple[str, ...]] = ("v1", "v3", "v5", "v6")
#: Donation only. v7-v12 are fed from any Home Assistant entity the user
#: picks (none by default); b1-b5 are battery values (auto by default).
PVOUTPUT_EXTENDED_PARAMS: Final[tuple[str, ...]] = (
    "v7",
    "v8",
    "v9",
    "v10",
    "v11",
    "v12",
)
PVOUTPUT_BATTERY_PARAMS: Final[tuple[str, ...]] = ("b1", "b2", "b3", "b4", "b5")
#: Mapping choices besides a source key.
PVOUTPUT_SOURCE_AUTO: Final = "auto"
PVOUTPUT_SOURCE_NONE: Final = "none"

#: X-Rate-Limit-Limit at or above this means the account is in donation mode
#: (60 requests/hour free, 300 donation).
PVOUTPUT_DONATION_RATE_LIMIT: Final = 300

PVOUTPUT_BASE_URL: Final = "https://pvoutput.org/service/r2"
PVOUTPUT_TIMEOUT: Final = 15.0

SERVICE_PVOUTPUT_PUSH_NOW: Final = "pvoutput_push_now"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"

# ---------------------------------------------------------------------------
# Control (opt-in, off by default). Stored in entry.options.
# ---------------------------------------------------------------------------
CONF_CONTROL_ENABLED: Final = "control_enabled"
#: Also allow write targets / values that only come from community maps or
#: are not confirmed on hardware (AC22 current, EV charger "Time plan").
CONF_CONTROL_ALLOW_UNVERIFIED: Final = "control_allow_unverified"
#: Unit ID of the AC22 behind the inverter's WiNet-S (see the WiNet-S web
#: device list). 0 = no AC22 current control.
CONF_AC22_UNIT: Final = "ac22_unit"
#: Longest forced charge before it is stopped and settings are restored.
CONF_FORCE_CHARGE_TIMEOUT: Final = "force_charge_timeout"

DEFAULT_AC22_UNIT: Final = 0
DEFAULT_FORCE_CHARGE_TIMEOUT: Final = 240  # minutes
MIN_FORCE_CHARGE_TIMEOUT: Final = 10
MAX_FORCE_CHARGE_TIMEOUT: Final = 720

SERVICE_SET_BACKUP_RESERVE: Final = "set_backup_reserve"
SERVICE_SET_EXPORT_LIMIT: Final = "set_export_limit"
SERVICE_FORCE_CHARGE_START: Final = "force_charge_start"
SERVICE_FORCE_CHARGE_CANCEL: Final = "force_charge_cancel"
SERVICE_FORCE_CHARGE_SET_POWER: Final = "force_charge_set_power"
SERVICE_FORCE_DISCHARGE_START: Final = "force_discharge_start"
SERVICE_FORCE_DISCHARGE_CANCEL: Final = "force_discharge_cancel"
SERVICE_PLANNER_RESET_PROFILE: Final = "planner_reset_profile"
ATTR_PERCENT: Final = "percent"
ATTR_ENABLED: Final = "enabled"
ATTR_RATIO_PERCENT: Final = "ratio_percent"
ATTR_ZERO_EXPORT: Final = "zero_export"
ATTR_TARGET_SOC: Final = "target_soc"
ATTR_POWER_KW: Final = "power_kw"
ATTR_TIMEOUT_MINUTES: Final = "timeout_minutes"
ATTR_METHOD: Final = "method"
ATTR_RESET_CALIBRATION: Final = "reset_calibration"

#: Entry data flag: phase B/C sensors were enabled once for a three-phase
#: inverter (re-disabling them afterwards is respected).
DATA_THREE_PHASE_ENABLED: Final = "three_phase_entities_enabled"

# ---------------------------------------------------------------------------
# Free-energy / capped off-peak window (optional, off by default).
# Stored in entry.options. Purely local & read-only.
# ---------------------------------------------------------------------------
CONF_FREE_ENERGY_ENABLED: Final = "free_energy_enabled"
CONF_FREE_ENERGY_START: Final = "free_energy_start"
CONF_FREE_ENERGY_END: Final = "free_energy_end"
CONF_FREE_ENERGY_CAP: Final = "free_energy_cap"

DEFAULT_FREE_ENERGY_START: Final = "11:00:00"
DEFAULT_FREE_ENERGY_END: Final = "14:00:00"
DEFAULT_FREE_ENERGY_CAP: Final = 0.0  # 0 = no cap (time window only)
MAX_FREE_ENERGY_CAP: Final = 500.0

# ---------------------------------------------------------------------------
# Electricity pricing & cost tracker (optional, off by default).
# Stored in entry.options. Purely local & read-only.
# ---------------------------------------------------------------------------
CONF_PRICING_ENABLED: Final = "pricing_enabled"
CONF_PRICING_DAILY_SUPPLY: Final = "pricing_daily_supply"
CONF_PRICING_SHOULDER_RATE: Final = "pricing_shoulder_rate"

CONF_PRICING_PEAK_START: Final = "pricing_peak_start"
CONF_PRICING_PEAK_END: Final = "pricing_peak_end"
CONF_PRICING_PEAK_RATE: Final = "pricing_peak_rate"
CONF_PRICING_PEAK_WEEKDAYS_ONLY: Final = "pricing_peak_weekdays_only"

CONF_PRICING_OFFPEAK_START: Final = "pricing_offpeak_start"
CONF_PRICING_OFFPEAK_END: Final = "pricing_offpeak_end"
CONF_PRICING_OFFPEAK_RATE: Final = "pricing_offpeak_rate"

CONF_PRICING_SPECIAL_START: Final = "pricing_special_start"
CONF_PRICING_SPECIAL_END: Final = "pricing_special_end"
CONF_PRICING_SPECIAL_RATE: Final = "pricing_special_rate"
CONF_PRICING_SPECIAL_CAP: Final = "pricing_special_cap"

CONF_PRICING_FIT_DEFAULT: Final = "pricing_fit_default"
CONF_PRICING_FIT_PEAK_START: Final = "pricing_fit_peak_start"
CONF_PRICING_FIT_PEAK_END: Final = "pricing_fit_peak_end"
CONF_PRICING_FIT_PEAK_RATE: Final = "pricing_fit_peak_rate"
CONF_PRICING_FIT_PEAK_CAP: Final = "pricing_fit_peak_cap"
CONF_PRICING_IMPORT_PRICE_ENTITY: Final = "pricing_import_price_entity"
CONF_PRICING_FIT_ENTITY: Final = "pricing_fit_entity"

DEFAULT_PRICING_DAILY_SUPPLY: Final = 0.0
DEFAULT_PRICING_SHOULDER_RATE: Final = 0.30
DEFAULT_PRICING_PEAK_START: Final = "00:00:00"
DEFAULT_PRICING_PEAK_END: Final = "00:00:00"
DEFAULT_PRICING_PEAK_RATE: Final = 0.0
DEFAULT_PRICING_PEAK_WEEKDAYS_ONLY: Final = False
DEFAULT_PRICING_OFFPEAK_START: Final = "00:00:00"
DEFAULT_PRICING_OFFPEAK_END: Final = "00:00:00"
DEFAULT_PRICING_OFFPEAK_RATE: Final = 0.0
DEFAULT_PRICING_SPECIAL_START: Final = "00:00:00"
DEFAULT_PRICING_SPECIAL_END: Final = "00:00:00"
DEFAULT_PRICING_SPECIAL_RATE: Final = 0.0
DEFAULT_PRICING_SPECIAL_CAP: Final = 0.0
DEFAULT_PRICING_FIT_DEFAULT: Final = 0.05
DEFAULT_PRICING_FIT_PEAK_START: Final = "00:00:00"
DEFAULT_PRICING_FIT_PEAK_END: Final = "00:00:00"
DEFAULT_PRICING_FIT_PEAK_RATE: Final = 0.0
DEFAULT_PRICING_FIT_PEAK_CAP: Final = 0.0

MIN_PRICING_RATE: Final = -50.0
MAX_PRICING_RATE: Final = 50.0
MAX_PRICING_DAILY_SUPPLY: Final = 100.0
MAX_PRICING_CAP: Final = 500.0

# ---------------------------------------------------------------------------
# Battery & overnight load planner (optional, off by default).
# Stored in entry.options. Purely local & read-only.
# ---------------------------------------------------------------------------
CONF_PLANNER_ENABLED: Final = "planner_enabled"
CONF_PLANNER_SOLAR_START: Final = "planner_solar_start"
CONF_PLANNER_SAFETY_BUFFER_SOC: Final = "planner_safety_buffer_soc"
CONF_PLANNER_FALLBACK_LOAD_KW: Final = "planner_fallback_load_kw"
CONF_PLANNER_LEARNING_DAYS: Final = "planner_learning_days"
CONF_PLANNER_WEEKEND_SPLIT: Final = "planner_weekend_split"
CONF_PLANNER_FORECAST_TODAY: Final = "planner_forecast_today"
CONF_PLANNER_FORECAST_TOMORROW: Final = "planner_forecast_tomorrow"
CONF_PLANNER_FORECAST_REMAINING_TODAY: Final = "planner_forecast_remaining_today"
CONF_PLANNER_LOW_SOLAR_KWH: Final = "planner_low_solar_kwh"
CONF_PLANNER_CALIBRATION_ENABLED: Final = "planner_calibration_enabled"

DEFAULT_PLANNER_SOLAR_START: Final = "07:30:00"
DEFAULT_PLANNER_SAFETY_BUFFER_SOC: Final = 10.0
DEFAULT_PLANNER_FALLBACK_LOAD_KW: Final = 0.8
DEFAULT_PLANNER_LEARNING_DAYS: Final = 21
DEFAULT_PLANNER_WEEKEND_SPLIT: Final = True
DEFAULT_PLANNER_LOW_SOLAR_KWH: Final = 15.0
DEFAULT_PLANNER_CALIBRATION_ENABLED: Final = False

MIN_PLANNER_SAFETY_BUFFER_SOC: Final = 0.0
MAX_PLANNER_SAFETY_BUFFER_SOC: Final = 50.0
MIN_PLANNER_FALLBACK_LOAD_KW: Final = 0.05
MAX_PLANNER_FALLBACK_LOAD_KW: Final = 20.0
MIN_PLANNER_LEARNING_DAYS: Final = 7
MAX_PLANNER_LEARNING_DAYS: Final = 60
MAX_PLANNER_LOW_SOLAR_KWH: Final = 200.0
