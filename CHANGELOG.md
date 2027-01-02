# Changelog

## 0.3.0 (2027-01-02)

First **0.3.x stable release** — a comprehensive reliability, concurrency, blueprint, planner, and dashboard card hardening pass following Home Assistant Marketplace / HACS default catalogue inclusion.

### Fixed
- **Blueprints (`free_energy_auto_charge.yaml`, `peak_fit_surplus_export.yaml`):**
  - Fixed `free_energy_auto_charge.yaml` cap cut-off trigger by moving `active_entity`, `remaining_entity`, and `cap_margin_val` into `trigger_variables`, guarding empty/unset `remaining_entity`, checking remaining cap before starting on mid-window restarts, modernising trigger/action syntax (`min_version: 2024.10.0`), and switching to `mode: queued`.
  - Switched `peak_fit_surplus_export.yaml` to `mode: queued` so 3-minute `throttle_check` ticks at `:00` can never silently drop `cutoff_time` (`21:00:00`) or `start_time`, and guarded `dynamic_load_throttle` against unavailable `load_power_sensor` readings.
  - Added a house-load safety floor (rounded up to the next `0.5 kW`, capped at `max_discharge_power_kw`) to `dynamic_load_throttle` so throttling trims grid export without dropping battery discharge below current house load and causing accidental peak-tariff grid import, and clarified the blueprint input descriptions.
- **Control & write safety (`force_charge.py`, `controller.py`, `select.py`, `writer.py`):**
  - Serialised `ForceChargeManager` transitions (`async_start`, `async_set_power`, `async_cancel`, `_async_finish`, `async_shutdown`, `async_load`) with a single `asyncio.Lock` so concurrent calls cannot race and `async_shutdown()` always waits for an in-flight restore before Modbus sockets close.
  - Refused new forced charge/discharge starts and conflicting manual reserve/EMS writes while `restore_pending` is active so original pre-session settings are never overwritten.
  - Handled `WriteRefused` during `async_start()` cleanly (raising `ServiceValidationError` and resetting to `idle` without a bogus restore cycle when nothing went on the wire), added fallback upper power bounds in `async_set_power()`, rounded `reserve` target SoC before the already-at-target check, required known Min SoC / Backup reserve before forced discharge, logged EV charger mode changes during sessions, wrapped `force_charge.async_load()` against corrupt storage, updated `SafeWriter` to use its injected `wall_clock` in `export_history()`/`import_history()`, and cleaned up leftover v0.2.9 unverified-option error text.
- **Overnight Planner, Pricing, Free Energy, Derived & PVOutput (`planner.py`, `pricing.py`, `free_energy.py`, `derived.py`, `sensor.py`, `binary_sensor.py`, `pvoutput.py`):**
  - Fixed `BatteryPlanner` pre-dawn credit bug so `forecast_remaining_today` is only credited at or after today's `solar_start` (no longer zeroing out pre-dawn dark-hours load between `00:00` and `solar_start`).
  - Checked `coordinator.last_update_success` in `BatteryPlanner` so offline devices cannot feed frozen load into the hourly EMA.
  - Guarded external forecast and pricing entity reads with `math.isfinite()` so `NaN`/`inf` states cannot poison cumulative pricing totals or planner metrics.
  - Kept disabled stateful derived sensors registered (instead of skipping them on setup) so re-enabling them in the UI works without a reload, and returned `None` instead of `0.0` when daily import/export exceeds `max_daily`.
  - Gated `FreeEnergyActiveBinarySensor.available` on `tracker.is_ready` to prevent startup flicker, deduplicated midnight time-change callbacks in `free_energy.py`, and added `forecast_remaining_today_kwh` and `battery_soh` to `_PlannerSensorBase._unrecorded_attributes`.
  - Allowed `0.0 %` battery SoC in PVOutput `b2`, added `daily_pv_export` fallback for inverter-only daily `addoutput` uploads, and guarded `_reset_header()` against malformed timestamps.
- **Modbus, Config Flow & Diagnostics (`modbus.py`, `config_flow.py`, `diagnostics.py`, `coordinator.py`, `__init__.py`):**
  - Tracked exact `(unit, table, start, count)` spans in `SungrowModbusHub._confirmed` so contiguous split blocks never suffer a 10-poll transient-rejection outage every 6 hours after `plan_reset`.
  - Recorded write timeouts/connection errors in `hub.stats` and dropped the client on empty (`None`) write responses.
  - Hardened `_scrub_hosts()` in `diagnostics.py` to redact longest-first (preventing IP prefix leakage), scrub private IPv4 literals from error strings even when hostnames are configured, and traverse tuples.
  - Improved `reconfigure` / `reconfigure_replaced` to store `replaced_serial`, update the entry title on inverter replacement, reuse existing hubs on unit-ID changes, reject whitespace-only hosts cleanly, validate battery stack unit IDs against conflicts in Options, and implemented `async_remove_config_entry_device` so disabled optional devices can be deleted from the UI.
- **Built-in Lovelace cards (`frontend/sungrow-ems-cards.js`):**
  - Fixed `Phase Loads` card so `exclude_ev` switches to EV-excluded house-power entities even when default backup-power entities were pre-populated by the UI picker.
  - Added monotonic request sequencing (`_fetchSeq`) to *Energy Analysis*, *Energy Breakdown*, and *Energy Distribution* so rapid range switches or config edits never drop requests or render stale data.
  - Added `Wh`/`MWh` → `kWh` conversion and DST-safe calendar bucket boundaries in *Energy Breakdown*, `kW` → `W` conversion + `export_power` sign inversion + midnight-rollover filtering in *Energy Analysis*, and complete attribute change signatures in *Electricity Cost*, *Overnight Planner*, and *Free Energy Window*.

### Documentation
- **Streamlined `README.md` and extracted dedicated guides (`docs/CONTROL.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/DEVELOPMENT.md`):** Condensed *What's new - Latest* into a summary covering v0.2.x and v0.3.0, moved *Features* above *Read-only by default* and *Tested hardware* below *Troubleshooting*, and moved full Control, Known limitations, and Development details into dedicated `docs/` guides.
- **Marketplace / HACS default installation (`README.md`):** Updated installation instructions and HACS badge to lead with searching for **Sungrow EMS** directly in Home Assistant Marketplace / HACS (now in the default catalogue), keeping custom-repository steps as a collapsible fallback.
- **Full docs alignment (`README.md`, `docs/ENTITIES_MAP.md`, `docs/ARCHITECTURE.md`, `docs/WRITE_CANDIDATES.md`):** Updated docs for Channel 2 meter (`IR 13200–13207`), optional **Battery** / **Battery 2** stacks (`IR 10741–10749`), config entry version (`1.5`), numeric duration battery time estimates, `Dynamic` tariff period, and removed stale references to retired unverified controls.

## 0.2.9 (2026-12-29)

### Added
- **EV-excluded per-phase backup house energy sensors (`derived.py`, `profiles.py`):** Added three restart-safe `total_increasing` cumulative kWh counters (`backup_phase_{a,b,c}_house_energy`, in `THREE_PHASE_KEYS` so enabled automatically on three-phase inverters and disabled by default on single-phase) integrating `max(backup_phase_power − EV / 3, 0)` when a three-phase EV charger is active (preferring AC22E-01 power and falling back to iHomeManager EV power). Allows adding Phase A, B and C alongside an EV charger in the Home Assistant Energy Dashboard *Individual devices* tab without double-counting EV energy.

### Fixed
- **HTML-escape donut card colours before `innerHTML` (`frontend/sungrow-ems-cards.js`):** Escaped user-configured colour strings (`home_color`, `battery_color`, `export_color`, `self_sufficient_color`, `free_energy_color`, `purchased_color`) through `escapeHtml()` before interpolating them into SVG `stroke` and inline `style` attributes in `SungrowDonutBaseCard`, and extended `escapeHtml()` to escape single quotes (`&#39;`).
- **Peak FiT blueprint 3-minute trace noise (`blueprints/automation/sungrow_ems/peak_fit_surplus_export.yaml`):** Added a top-level `conditions` guard so the 3-minute `throttle_check` trigger only runs when `dynamic_load_throttle` is enabled and `force_charge_state` is `discharging`, preventing empty ticks from updating `last_triggered` and overwriting automation traces.
- **Python 3.14 / Home Assistant 2026.10+ CI test suite (`tests/conftest.py`, `tests/test_init.py`, `tests/test_planner.py`, `.github/workflows/validate.yml`):** Overrode `pytest-homeassistant-custom-component`'s unused `mock_bluetooth_adapters` session fixture (which failed against `habluetooth 10.x` after `habluetooth.util.recover_adapter` was removed), updated two test helpers to prefer `DeviceRegistry.async_get_device_by_identifier` over the deprecated `async_get_device`, and bumped `actions/setup-python` from `@v5` to `@v6` to clear the Node.js 20 deprecation warning.

### Changed / Removed
- **Removed unverified physical device writes (`profiles.py`, `writer.py`, `controller.py`, `number.py`, `select.py`, `__init__.py`, `config_flow.py`, `services.yaml`, `strings.json`):** Removed unverified write targets and their control entities until confirmed on hardware — AC22E-01 direct writes (`HR 21203` charge current, `HR 21211` start mode, `HR 21212` start on plug-in) and Export limitation writes (`iHM 8028`/`8031`, inverter `13087`/`13088`, and `sungrow_ems.set_export_limit` action) — along with the *Allow unverified writes* and legacy *AC22 unit ID* control options. All read-only AC22E-01 and export-limitation sensors remain, and retired control entities are automatically removed from the entity registry on startup.
- **Documented live-verified writes & promoted `iHM 8048 = 0xA7` (`profiles.py`, `docs/TESTED_HARDWARE.md`):** Documented live hardware write tests (model, firmware, register/value written, and observed effect) in `docs/TESTED_HARDWARE.md`, including confirming that writing `0xA7` (*Time plan*) to `iHM HR 8048` on SH20T + iHM `P023` + AC22E-01 `LE-01.1E1.001.101.50` restores the saved Time plan schedule in iSolarCloud.

## 0.2.8 (2026-12-26)

### Added
- **Opt-in Export limit / Zero export control (`profiles.py`, `writer.py`, `controller.py`, `number.py`, `select.py`, `__init__.py`, `services.yaml`):** Added guarded *Export limitation* select (`Disabled` / `Enabled (limit)` / `Zero export`), *Export limit ratio* number (`0–100 %`), and `sungrow_ems.set_export_limit` action (routing to iHM HR `8028`/`8031` when an iHomeManager is configured, or inverter HR `13087`/`13088` on no-iHM sites — `SafeWriter` blocks inverter `13087`/`13088` behind an iHM). Refuses enabling while ratio is `0 %` unless `Zero export` / `zero_export: true` is chosen explicitly.
- **Opt-in Direct AC22E-01 EV charger controls over TLS (`profiles.py`, `controller.py`, `number.py`, `select.py`, `__init__.py`):** Wired `WriteDevice.AC22` to the direct Modbus/TLS AC22E-01 hub when configured (falling back to legacy `ac22_unit` behind WiNet-S for current), exposing *EV charge current* (`HR 21203`), *EV start mode* (`HR 21211`), and *EV start on plug-in* (`HR 21212`) on the `AC22E-01` device (all gated behind *Allow unverified writes*; `HR 21204` is not exposed because live testing on `LE-01.1E1.001.101.50` confirmed it does not control phase mode).
- **Optional Battery Pack devices (`registers.py`, `sensor_types.py`, `coordinator.py`, `entity.py`, `config_flow.py`, `diagnostics.py`, `__init__.py`):** Added optional `Battery pack 1 unit ID` and `Battery pack 2 unit ID` options (`0` = off by default; typically `2` and `3` for dual-stack Sungrow SBR systems behind WiNet-S). Both share the inverter's existing Modbus socket (never open a second TCP connection) and create dedicated **Battery** (`sungrow_ems_battery_*`) / **Battery 2** (`sungrow_ems_battery_2_*`) devices with 7 stack sensors each (`IR 10741–10749`: voltage, current, temperature, SoC, health, lifetime charge/discharge with drop-to-zero LTS protection), *Connection*, *Last successful poll*, and per-device redacted diagnostics.
- **Channel 2 meter readback (`registers.py`, `sensor_types.py`, `profiles.py`):** Added V1.1.17 `IR 13200–13207` (*Channel 2 meter active / phase A–C power*, disabled by default) for dual-channel meter installs (`inv_ch2_meter`, read on `SH-T` / `SH-RT` / `SH-CX` and skipped on `SH-RS` / `RL` / `TL`).
- **Dynamic & negative electricity pricing (`pricing.py`, `config_flow.py`, `diagnostics.py`):** Added optional external live import price and feed-in tariff sensor pickers (reporting tariff period `Dynamic` when active and redacted in diagnostics) and allowed negative feed-in tariff / import rates while keeping `Total electricity cost` and `Total export credit` strictly monotonic (`total_increasing`).
- **Overnight Planner Phase 2 (`planner.py`, `config_flow.py`, `__init__.py`, `services.yaml`, `diagnostics.py`):** Added optional `Solar forecast remaining today` entity (credited against afternoon load when estimating required overnight SoC, exportable surplus and sunrise SoC, redacted in diagnostics) and read-only `sungrow_ems.planner_reset_profile` action to clear learned EMA buckets (and optionally solar calibration).
- **Free-energy window auto-charge blueprint (`blueprints/automation/sungrow_ems/free_energy_auto_charge.yaml`):** Fifth ready-to-import blueprint automating guarded `force_charge_start` during a daily free-energy / capped off-peak window and cancelling cleanly on cap margin or window end.
- **AC22 vs iHM EV power plausibility check (`diagnostics.py`) & Python 3.14 CI parity (`.github/workflows/validate.yml`):** Added an 8th passive plausibility check (`ac22_vs_ihm_ev_power`) when both AC22E-01 and iHomeManager are configured, and added a Python 3.14 (`pytest -p no:sugar`) test job to GitHub Actions.
- **Clean device Activity feeds & new status entities (`binary_sensor.py`, `sensor.py`, `pricing.py`, `derived.py`, `__init__.py`, `config_flow.py`, `frontend/sungrow-ems-cards.js`):**
  - Added hysteresis-guarded **`Battery full`** (`binary_sensor.sungrow_ems_inverter_battery_full`, on ≥ 99.5 %, clears ≤ 98.0 %) and **`Battery at reserve`** (`binary_sensor.sungrow_ems_inverter_battery_at_reserve`, on within 0.5 % of the active discharge floor, clears 2.5 % above; floor drops to `0 %` off-grid) binary sensors on the inverter device so battery milestones appear cleanly in Activity without chattering.
  - Added **`Current tariff period`** (`sensor.sungrow_ems_ihomemanager_current_tariff_period`, enum `Special` / `Peak` / `Off-peak` / `Shoulder`) when the optional Electricity pricing & cost tracker is enabled, logging tariff switches cleanly in Activity.
  - Converted **`Time until fully charged`** and **`Time until fully discharged`** to numeric `SensorDeviceClass.DURATION` (`min`, keeping the formatted `"Xh Ym"` text as a `formatted` attribute and updating *Live Power Flow* to format numeric durations), so Home Assistant graphs them cleanly and stops logging minute-by-minute changes in the inverter Activity feed.
  - Added config-entry migration `1.4 → 1.5` to disable the per-poll `Last successful poll` timestamp sensors once on existing installs (re-enabling afterwards is respected), keeping the inverter and iHomeManager Activity panels free of polling noise while keeping 10–30 s polling intact.
- **Per-phase backup energy & non-EV house load sensors (`derived.py`, `profiles.py`, `__init__.py`):** Added nine derived three-phase sensors (`THREE_PHASE_KEYS`, enabled automatically on three-phase inverters, disabled by default on single-phase): restart-safe `total_increasing` cumulative kWh counters (`backup_phase_{a,b,c}_energy`, compatible with the Home Assistant Energy Dashboard *Individual devices* tab), daily kWh meters (`daily_backup_phase_{a,b,c}_energy`), and live per-phase house power excluding three-phase EV charging (`backup_phase_{a,b,c}_house_power`, preferring direct AC22E-01 power and falling back to iHomeManager EV power).
- **Built-in Phase Loads card (`custom:sungrow-ems-phase-loads-card`):** Eleventh zero-dependency Lovelace card showing live power, proportional share bar, and today's kWh across Phase A, B, and C, with custom phase labels and optional three-phase EV exclusion in the visual editor.
- **Live forced charge/discharge power adjustment (`sungrow_ems.force_charge_set_power`):** Updates only the active Compulsory power register (`iHM 8026` or `inverter 13052`) through `SafeWriter` while a forced charge or discharge session is running, without cancelling the session or altering the saved pre-session values restored at completion.
- **Dynamic load-based export throttling in Peak FiT blueprint (`blueprints/automation/sungrow_ems/peak_fit_surplus_export.yaml`):** Added optional `dynamic_load_throttle` mode (with configurable `load_power_sensor`, `max_discharge_power_kw`, `min_discharge_power_kw`, `load_threshold_w` default `1500 W`, and `power_step_kw` deadband) that scales forced discharge power down as house load rises above the threshold (e.g. when air conditioning runs), ramps it back up when load drops using `sungrow_ems.force_charge_set_power`, and starts fresh from maximum power each day while restoring the previous setting at cut-off.

### Fixed
- **Three-phase `approx_power_w` on *EV charge current* (`number.py`):** Fixed `Ac22CurrentNumber` so `approx_power_w` uses phase-to-neutral voltage (`ac22_phase_a_voltage` → `mb_phase_a_voltage` → iHM voltage ≤ 300 V) and `ac22_phase_mode` / `profile.three_phase` instead of 415 V line-to-line iHM voltage and `ihm_meter_output_type`.
- **Documentation & Known Limitations sync (`README.md`, `docs/ARCHITECTURE.md`, `docs/ENTITIES_MAP.md`, `docs/WRITE_CANDIDATES.md`):** Updated card count (11), entity counts, numeric duration description for battery time estimates, verified three-phase control status, and removed stale untracked `docs/card2.jpg`.
- **Energy Breakdown (`custom:sungrow-ems-energy-bar-card`) Day-view Net cost lag:** On the **Day** view (when using default cost entities), the `Net` summary pill now reads the live `daily_net_cost` sensor directly instead of waiting for Home Assistant's completed hourly recorder statistics, so it always matches **Net Cost Today** on the *Electricity Cost* card in real time (even mid-hour during Peak FiT export).

## 0.2.7 (2026-12-22)

### Added
- **Optional AC22E-01 EV charger device (`modbus.py`, `registers.py`, `sensor_types.py`, `binary_sensor.py`, `config_flow.py`, `coordinator.py`, `diagnostics.py`, `planner.py`, `frontend/sungrow-ems-cards.js`):** Added opt-in direct Modbus TCP over TLS 1.2 support (`use_tls`, port `516`, unit `248`) for Sungrow AC22E-01 EV chargers, configurable during setup or Reconfigure. Creates a dedicated `AC22E-01` device (`sungrow_ems_ev_charger_*`) with 25 register sensors (native `total_charged_energy` Wh counter with drop-to-zero LTS protection and AC22 identity-change reset, `session_energy`, `charging_power`, `control_pilot_voltage`, `offered_charging_current`, `phase_mode`, `min/max_charging_power`, `offline_charging_current`, `charging_status`, `start_mode`, per-phase voltage/current, firmware version), 4 binary sensors (`Car connected`, `Charging`, `Charger enabled`, `Start charging on plug-in`), connection/poll diagnostics, per-device redacted diagnostics, Overnight Planner EV-load exclusion fallback, and automatic preference in *Live Power Flow*, *Energy Analysis*, *Energy Bar Chart* and *Energy Distribution* cards (falling back to iHomeManager EV sensors when not configured).
- **Derived per-MPPT power, per-phase AC power and inverter conversion loss (`derived.py`, `profiles.py`):** Added zero-extra-Modbus derived power sensors `mppt1_power`–`mppt4_power` (`V × I`, `mppt4_power` disabled by default), `phase_a_power`–`phase_c_power` (`V × I`, with `phase_b_power` and `phase_c_power` in `THREE_PHASE_KEYS`), and diagnostic `inverter_conversion_loss` (`PV DC + Battery − AC output`, W).
- **Passive plausibility self-checks in diagnostics (`diagnostics.py`):** Entry and per-device diagnostics now include a read-only `plausibility` section cross-checking battery `V × I` vs power, MPPT sum vs DC power, phase `VA` vs active power, and (with iHomeManager) meter phase sum vs grid power, iHM vs inverter active power, SoC agreement, and AC power balance — helping spot CT clamp wiring faults or model quirks without adding entities or writes.
- **Verified V1.1.17 read-only inverter registers (`registers.py`, `sensor_types.py`, `profiles.py`):** Added diagnostic read-only sensors for SH-T *PV power limitation* (`mb_pv_power_limitation`, HR `13018`, skipped on non-`SH_T` profiles) and extended firmware sub-versions (`mb_firmware_sub_1` IR `13295–13309`, `mb_firmware_sub_2` IR `13310–13324`, hourly blocks, disabled by default).

### Fixed
- **Lifetime energy counter drop-to-zero guard (`coordinator.py`):** Added a monotonic regression guard for lifetime `TOTAL_INCREASING` register counters (`mb_total_pv_generation`, `mb_total_battery_discharge`, `mb_total_battery_charge`, `mb_total_output_energy`, etc., plus iHM grid counters). A transient `0.0` returned on the first poll after a WiNet-S2 reconnect is ignored (holding the last known good value) so Home Assistant's recorder no longer interprets the recovery as a meter reset and spikes Long-Term Statistics; genuine hardware swaps (serial/model change) accept the new counter immediately, and sustained positive resets on the same device are accepted after 3 consecutive polls. Ignored drops are counted in diagnostics (`lifetime_drops_ignored`).
- **Home Assistant 2026.12+ `DeviceInfo` deprecation warnings (`coordinator.py`):** Device registry updates now read `DeviceInfo` dataclass attributes directly instead of calling `.get(...)` (with a dict fallback for older Home Assistant versions), eliminating the six startup deprecation warnings logged on Home Assistant 2026.12.3+.
- **DST-resilient solar calibration reset (`planner.py`):** `SolarCalibrator` now resets `today_actual_pv_kwh` if the inverter's daily PV counter drops back near `0` in the early morning (before 04:00 local time), preventing a 1-hour Daylight Saving Time offset on the inverter from carrying yesterday's PV total into the new day.

### Changed
- **Peak FiT surplus export blueprint (`blueprints/automation/sungrow_ems/peak_fit_surplus_export.yaml`):** Added optional `enable_toggle` (`input_boolean` or `switch`) and `auto_reset_toggle` (default `true`) inputs so users can skip export on hot nights to keep battery reserve for air conditioning, cancel an active forced discharge immediately if switched off mid-window, and automatically re-enable the toggle at cut-off while still receiving the daily summary.
- **CI test, lint and safety checks (`.github/workflows/validate.yml`):** Added least-privilege `permissions: contents: read` and a `test-and-lint` job running `pytest`, `ruff check`, `ruff format --check`, `node --check` on the built-in Lovelace cards, and `precheck.sh` alongside HACS and Hassfest validation.
- **Lovelace card HTML escaping (`frontend/sungrow-ems-cards.js`):** Wrapped direct `formatCurrency(...)` interpolations in `escapeHtml(...)` for consistent escaping across all ten built-in cards.
- **Documentation sync (`README.md`, `docs/ENTITIES_MAP.md`, `docs/ARCHITECTURE.md`, `docs/TESTED_HARDWARE.md`, `docs/WRITE_CANDIDATES.md`):** Updated entity counts (254 with inverter + iHM + AC22E-01 / 223 with inverter + iHM / 194 with inverter + AC22E-01 / 163 inverter only), AC22E-01 Modbus/TLS blocks, architecture diagrams, setup/requirements tables, family skipped-block table (`inv_hold_pv_limit`), card count (10), persisted write budgets, guarded forced discharge, and plausibility diagnostics.
- **SoH-adjusted battery usable energy (`derived.py`, `planner.py`):** `battery_energy()` now scales `usable_capacity` by Battery State of Health (`mb_battery_soh`, IR `13024`) when available (`0 < SoH ≤ 100`), updating *Battery usable energy*, *Time until fully charged/discharged*, and the Overnight Planner (*Required overnight SoC*, *Exportable battery surplus*, *Estimated sunrise SoC*) to reflect true degraded capacity (`battery_soh` and `soh_applied` exposed as attributes).
- **Three-phase iHomeManager meter sensors (`profiles.py`):** Added `ihm_meter_voltage_b`, `ihm_meter_voltage_c`, and `ihm_meter_phase_a/b/c_power` to `THREE_PHASE_KEYS` so new three-phase installs (and single-phase to three-phase swaps) enable per-phase iHM grid sensors automatically, keyed off the inverter's three-phase profile.
- **Persistent 24-hour EEPROM write budgets (`writer.py`, `controller.py`):** `SafeWriter` now exports/imports its 24-hour write timestamps via Home Assistant `Store` (`.storage/sungrow_ems.write_budget.<entry_id>`), preserving daily EEPROM wear protection across Home Assistant restarts without creating phantom cooldown blocks.
- **Restore writes and cooldowns (`writer.py`):** Priority restore writes still count towards the 24-hour EEPROM write budget, but no longer trigger a cooldown block against an immediate follow-up manual change.
- **Consistent control entity categories (`number.py`):** `Ac22CurrentNumber` (*EV charge current*) now uses `EntityCategory.CONFIG`, matching the other opt-in control entities.

## 0.2.6

### Added
- **Guarded forced discharge (`sungrow_ems.force_discharge_start` / `sungrow_ems.force_discharge_cancel`):** Opt-in control action (requires **Enable control**) using Compulsory mode with command `0xBB` on iHomeManager (`8024–8026`) or inverter (`13050–13052` on no-iHM sites only). Reuses the persisted session and automatic reverse-order restore machinery (`force_charge.py`), enforces a hard floor of `max(Min SoC, Backup reserve)`, blocks concurrent forced charge/discharge sessions, refuses while in VPP mode (`8024 == 4`), and shares the *Force charge state* sensor (`idle`, `charging`, `discharging`, `target_reached`, `aborted`, with `direction` attribute).
- **Peak FiT surplus export blueprint (`blueprints/automation/sungrow_ems/peak_fit_surplus_export.yaml`):** Fourth automation blueprint; uses the Overnight Planner's exportable surplus at peak feed-in start to run `sungrow_ems.force_discharge_start` down to Required overnight SoC plus a configurable extra conservative buffer (e.g. 10–20 %), guards `sungrow_ems.force_discharge_cancel` at cut-off, and sends a daily export credit and net cost summary.
- **Total EV charge energy sensor (`sensor.sungrow_ems_ihomemanager_total_ev_charge_energy`):** Restart-safe `total_increasing` Riemann-sum energy counter (kWh) integrating live iHomeManager EV charger power (`ihm_ev_charger_power`), auto-detected by *Energy Breakdown* and *Energy Distribution* when an iHomeManager is configured.
- **Built-in Energy Distribution card (`custom:sungrow-ems-energy-distribution-card`):** Ninth zero-dependency Lovelace card showing period energy totals (kWh / MWh) across Solar, Grid (`←` export / `→` import), Battery (`↓` charge / `↑` discharge), Home (proportional source ring) and optional EV, with a compact **Day / Week / Month / Year** period selector in the card header.
- **Built-in Free Energy Window card (`custom:sungrow-ems-free-energy-card`):** Tenth zero-dependency Lovelace card showing free-energy / capped off-peak window status, cap progress bar with configurable near-cap warning threshold, used/remaining kWh, live active house consumption, live grid import, and estimated time to cap at the current import rate.

### Changed
- **Overnight Planner card (`custom:sungrow-ems-planner-card`) & feed-in tariff attributes:** Added two optional bottom tiles — **Expected export credit** (bottom-left, estimating credit if exportable surplus is exported at the configured Peak FiT rate when available — respecting any remaining peak FiT cap — or the selected export rate entity / manual fixed rate override) and **Projected daily charge** (bottom-right, showing current daily net cost minus expected export credit). New cards auto-populate `export_rate_entity` (`current_feed_in_tariff`) and `daily_net_cost_entity` (`daily_net_cost`) when Pricing is enabled, and either can be left blank to hide its tile. `Current feed-in tariff` now also exposes `fit_default_rate` and, when a peak FiT window is configured, `fit_peak_rate`, `fit_peak_cap_kwh` and `fit_peak_window` attributes.
- **Self Sufficiency card (`custom:sungrow-ems-self-sufficiency-card`):** Automatically shows a third teal **Free energy** slice when the optional Free-energy window tracker is enabled and has recorded free-window import today, adjusting **Purchased %** to exclude free energy imported (falls back to the standard two-slice layout when disabled or at 0 kWh).
- **Daily Overview card (`custom:sungrow-ems-daily-overview-card`):** The optional bottom two tiles are now truly opt-in (nothing auto-populates when left empty), expose custom label fields in the visual editor (falling back to the chosen entity's friendly name), and format their values to two decimal places (e.g. `1.40 AUD`, `-0.20 AUD`). Aligned tile accent colours with the rest of the card suite: *Charge* uses teal (`#2DD4BF`) and *Feed-in* uses cyan (`#2BB6C6`).
- **Live Power Flow card (`custom:sungrow-ems-power-flow-card`):** Redesigned with larger edge-to-edge circles (`r = 44`, no `360px` width cap, default grid size 9×8 with 7×7 minimum), direct DC-coupled source-to-sink curved flow lines (*Solar → Battery* first when charging, *Solar → Home*, *Solar → Grid*, *Grid → Home*, *Grid ↔ Battery*, *Battery → Home*, *Home → EV*), proportional multi-coloured source rings on Home, EV (while charging) and Battery (while charging from PV/Grid), dynamic node colours (Grid: blue import / cyan export / grey idle; Solar: orange generating / grey at 0 W; Battery: emerald discharging / teal charging / grey idle, matching the footer Status dot; EV: purple charging / grey idle), dynamic SoC-filled battery icon, directional flow arrows on Grid (`←` export / `→` import) and Battery (`↑` discharging / `↓` charging), optional EV SoC displayed above the car icon, non-clipping battery footer layout, and automatic hiding of Battery (plus footer) and EV nodes when those sensors are absent or unavailable.
- **Energy Bar Chart (`custom:sungrow-ems-energy-bar-card`) & Electricity Cost (`custom:sungrow-ems-cost-card`):** Added a **Year** (monthly) view and an optional purple *EV charge* energy series (`ev_entity`, auto-detecting `sensor.sungrow_ems_ihomemanager_total_ev_charge_energy` when available) to Energy Breakdown, and aligned *Current price* (blue) and *Feed-in tariff* (cyan) in Electricity Cost with Grid import/export colours.

### Fixed
- **Overnight Planner solar calibration & ±5-minute midnight clock-skew failsafe (`planner.py`, `derived.py`):** `SolarCalibrator` now tracks the daily high-water mark for actual PV generation and ignores stale readings during the first 5 minutes after local midnight, so inverter clock drift of up to ±5 minutes relative to Home Assistant can no longer overwrite the day's PV total with `0.0` (which clamped the calibration ratio to `0.5`) or carry yesterday's total into the new day. `DerivedEngine` also applies a ±5-minute midnight clock-skew guard to hold the end-of-day energy balance when a fast inverter resets before `00:00` and prevent yesterday's counters from spiking *Daily consumption* or latching *Daily battery charge from grid* when a slow inverter resets after `00:00`.
- **PVOutput `v6` voltage on three-phase iHomeManager installs:** iHM register `8555` (`Grid voltage A`) reports line-to-line voltage (~405–440 V) on three-phase systems; `grid_voltage_ihm` now requires a phase-to-neutral range (`90–300 V`) so `auto` falls back to the inverter's phase-to-neutral `Phase A voltage` (~230 V) on three-phase sites while keeping iHM preferred on single-phase sites.
- **Silenced `mb_charge_cutoff_voltage` (HR 33042) invalid-reading noise:** Marked `mb_charge_cutoff_voltage` as unsupported on `SH5-25T` and `SH8.0-10RS` profiles after confirming invalid readings on live SH20T and SH10RS hardware.
- **Diagnostics redaction:** Redacted extended PVOutput `v7`–`v12` source entity IDs in `last_result.sources` and stripped the `@ <host>` IP suffix from `device.model` in per-device diagnostics downloads.

### Documentation & Development
- Added a **Using Controls in Developer Tools, Automations & Blueprints** guide to `README.md` with an example screenshot (`docs/charge.png`), a full `sungrow_ems.*` action reference table, and a summary of the built-in write-safety guardrails.
- Moved the full PVOutput.org guide out of `README.md` into `docs/PVOUTPUT.md` and linked to it from `README.md` (alongside streamlined *What's new*, *Features* and *Documentation* sections).
- Realigned `README.md` (latest highlights, updated card screenshot captions, PVOutput `v6` three-phase fallback) and `docs/` (`ENTITIES_MAP.md`, `ARCHITECTURE.md`, `WRITE_CANDIDATES.md`) with v0.2.5 + post-v0.2.5 SH20T / card changes.
- `precheck.sh` now defaults its tag check to `v<manifest version>` when called without an argument.

## 0.2.5

Official Home Assistant Marketplace / HACS release.

### Added
- **HACS & Hassfest CI validation.** Added `.github/workflows/validate.yml` running `hacs/action@main` and `home-assistant/actions/hassfest@master` on push, pull requests and nightly schedules.
- **Home Assistant Marketplace metadata.** Added `"categories": ["energy"]` to `manifest.json` and ensured `brand/` contains only Hassfest-compliant brand assets (`icon.png`, `dark_icon.png`, `logo.png` at 256×256 and `logo@2x.png` at 512×512; README screenshots moved to `docs/`).

### Fixed
- **Fixed `energy` / `measurement` Home Assistant sensor warning.** Switched *Free energy remaining*, *Predicted overnight load* and *Exportable battery surplus* to `SensorDeviceClass.ENERGY_STORAGE` (valid with `measurement` state class), eliminating the Home Assistant startup warning.
- **Reduced Recorder database churn on Overnight Planner sensors.** Excluded volatile and repeated metadata attributes (such as `hours_to_refill`, `next_refill_time` and forecast/calibration details) from the Recorder on planner sensors while keeping them live for dashboards and cards.
- **Disabled anchor guard for Free-energy tracker.** Disabling *Free energy used* no longer leaves *Free energy remaining* permanently unavailable.
- **Overnight Planner state flush on unload/shutdown.** Persists the latest hourly profile and solar calibration state when the entry unloads or Home Assistant stops.
- **Diagnostics redaction.** Redacts `planner_forecast_today` and `planner_forecast_tomorrow` entity IDs in diagnostics downloads.
- **Blueprints.** `battery_soc_alert.yaml` now uses inclusive `<=` / `>=` comparisons so 100 % ("full") and 0 % alerts can fire; `ev_charger_fault_alert.yaml` narrows the entity picker to `device_class: problem`.

### Documentation
- Synced `README.md`, `docs/TESTED_HARDWARE.md`, `docs/ENTITIES_MAP.md`, `docs/ARCHITECTURE.md` and `docs/WRITE_CANDIDATES.md` to v0.2.4 (added the Overnight Planner option to README, updated entity/derived counts, refreshed architecture diagrams/state tables for v0.2.1–v0.2.4, and cleared stale "Next release" / "planned" notes).

## 0.2.4

### Added
- **Optional battery & overnight load planner (Phase 1, read-only, off by default).** Enable under **Settings → Devices & services → Sungrow EMS → Configure** to learn typical hourly house consumption (00–23, with optional weekday/weekend split and automatic EV charger power exclusion) via a rolling EMA persisted across restarts in Home Assistant `Store`. Optionally link external Home Assistant solar forecast entities (e.g. Solcast PV Forecast, Forecast.Solar, Open-Meteo — kWh or Wh) with optional local self-calibration so low-solar days automatically switch the next refill target from solar start to an enabled Free-energy or Pricing special window. Exposes five read-only sensors (*Predicted overnight load*, *Required overnight SoC*, *Exportable battery surplus*, *Exportable surplus SoC*, and *Estimated sunrise SoC*) and removes them from the registry when disabled.
- **Built-in Overnight Planner card (`custom:sungrow-ems-planner-card`).** Eighth zero-dependency built-in Lovelace card showing a current vs required SoC progress bar, refill-target badge (solar start vs free-energy window), predicted load, required SoC, exportable surplus (kWh / %) and estimated sunrise SoC.
- **Per-device diagnostics (`async_get_device_diagnostics`).** Downloading diagnostics from the inverter or iHomeManager device page now produces separate, clearly named files scoped to that device, while the integration-level download still includes the full entry.

## 0.2.3

### Added
- **Optional electricity pricing & cost tracker (read-only, off by default).** Enable under **Settings → Devices & services → Sungrow EMS → Configure** to configure flat, 2-tier, or 3-tier time-of-use import tariffs (daily supply charge, default/shoulder rate, weekday-optional peak window, off-peak window, capped special/free window) and feed-in tariffs (default FiT + capped peak FiT), automatically using Home Assistant's configured currency. Exposes eight restart-safe sensors (*Current electricity price*, *Current feed-in tariff*, *Daily import cost*, *Daily export credit*, *Daily net cost*, *Yesterday net cost*, *Total electricity cost*, and *Total export credit*) and cleans them up from the registry if disabled.
- **Built-in Lovelace dashboard cards (zero external dependencies).** Seven self-contained cards are served and registered automatically with Home Assistant's frontend (no HACS frontend repository or manual resource needed) and appear directly in the **Add Card** picker with a visual editor and entity auto-detection, styled with Sungrow's iSolarCloud colour palette and full light/dark theme support:
  - **Sungrow EMS: Live Power Flow** (`custom:sungrow-ems-power-flow-card`) — animated SVG power-flow diagram (Solar, Grid, Home, Battery, optional EV) with directional moving dots and integrated battery status footer (SoC, status, time to full/empty or usable energy).
  - **Sungrow EMS: Energy Bar Chart** (`custom:sungrow-ems-energy-bar-card`) — Day / Week / Month stacked energy bars using Home Assistant's recorder statistics, with optional kWh and net cost summary pills.
  - **Sungrow EMS: Electricity Cost** (`custom:sungrow-ems-cost-card`) — compact summary of current electricity price, feed-in tariff, net cost today (with supply charge) and yesterday's net cost.
  - **Sungrow EMS: Solar Distribution** (`custom:sungrow-ems-solar-distribution-card`) — donut chart showing today's PV split across Home, Battery and Export.
  - **Sungrow EMS: Self Sufficiency** (`custom:sungrow-ems-self-sufficiency-card`) — donut chart showing today's Self-sufficient vs Purchased percentage.
  - **Sungrow EMS: Daily Overview** (`custom:sungrow-ems-daily-overview-card`) — two-column daily energy grid with coloured accent bars, paired Discharge/Charge and Purchase/Feed-in connectors, and auto-detected electricity price / FiT slots when pricing is enabled.
  - **Sungrow EMS: Energy Analysis** (`custom:sungrow-ems-energy-analysis-card`) — 00:00–24:00 SVG power chart for Solar, Home, Grid, Battery and optional EV charger / SoC overlay, with interactive legend toggles and hover/touch tooltips.

### Changed
- **Documentation clean-up:** streamlined `README.md` (concise *What's new*, everyday *Features*, Energy dashboard pricing guide, updated *Configuration* and *Credits*) and moved *Tested hardware* into `docs/TESTED_HARDWARE.md`.

## 0.2.2

### Added
- **Free-energy / capped off-peak window tracker (optional, off by default).** Enable under **Settings → Devices & services → Sungrow EMS → Configure** and set a local window start, window end (overnight windows supported), and optional daily grid-import cap in kWh (0 = time window only). Creates three read-only, restart-safe entities — *Free energy active* (`binary_sensor`), *Free energy used* (`kWh`), and *Free energy remaining* (`kWh`) — and removes them again if turned off. To change the window or cap later, open **Configure** again.

### Fixed
- **iHM `8052` invalid-reading noise on firmware `P023`.** On iHM `SV930.001.00.P023`, register `8051` reads raw `0` (not `0x55`) when active power limitation is off; the `8052` invalid-streak filter now skips `8052` whenever `8051 != 0xAA`.
- **EV charger paused states (`8552` codes `4` and `5`).** Added `4: Paused by charger` and `5: Paused by vehicle` to `IHM_CHARGER_STATUS` (matching the AC011E/AC22E / OCPP 1.6 status codes passed through by the iHM). Stops *EV charger status* showing `Unknown (5)` and stops *EV charger fault* false-triggering when a vehicle reaches its charge limit or the charger pauses charging.

## 0.2.1

### Added
- **Reconfigure after an inverter swap.** If **Reconfigure** finds a different serial number, it asks you to confirm that the inverter was replaced. The entry, the device and every entity are kept, with their history and statistics. The device page then shows the new model and serial. Before, a new serial was refused.
- **Extended firmware strings (13250, 13265, 13280)** as three separate hourly blocks (`inv_fw_inverter`, `inv_fw_comm`, `inv_fw_battery`) with diagnostic sensors (disabled by default). When `13250` is reported, it is used as the inverter device's `sw_version` (falling back to ARM firmware).
- **Forced-charging schedule readback (HR 33208–33219, Table 4)** polled every 300 s (`inv_hold_forced_charge`), exposing *Forced charge schedule*, *Forced charge days*, and formatted *Forced charge window 1* / *Forced charge window 2* (`HH:MM–HH:MM → NN %` or `Not set`) diagnostic sensors.
- **Independent startup when the inverter is offline.** If an iHomeManager is configured and answers during setup while the inverter is offline, setup now succeeds instead of blocking the iHM behind a retry loop; inverter entities recover automatically once the inverter comes back (including one-time three-phase entity enabling).

### Fixed
- **Prevented double-feeding derived stateful calculators across coordinators.** `DerivedEngine` now gates `SpikeFilter`, `LeftRiemann` and `PowerAverager` on the originating coordinator and fresh timestamps, preventing a single corrupt iHM reading from falsely re-baselining `SpikeFilter` on subsequent inverter polls and reducing redundant state writes.
- **Reduced Recorder database churn.** Added `_unrecorded_attributes` for live/high-churn attributes (`backup_power`, `average_power_w`, `finishes_at`, `minutes`, `raw_reading`, `pending_outliers`, `source_value`, `last_checked`, `approx_power_w`) and removed unnecessary 10 s coordinator polling from `ForceChargeStateSensor`.
- **`set_backup_reserve` service guard.** The `sungrow_ems.set_backup_reserve` action now shares the same active reserve-force-charge guard as the *Backup reserve* number entity.
- **Forced-charge robustness.** External-change detection now counts only fresh reads of the watched settings register (instead of double-counting across coordinators), restore-retry success dismisses the persistent notification, `ihm_compulsory` caps explicit `power_kw` against `8151` when `8149` is missing, and background tasks bind to the config entry.
- **SafeWriter defence in depth.** `SafeWriter` now refuses writes to inverter EMS registers (`13050–13052`) whenever an iHomeManager endpoint is configured.
- **Modbus & coordinator efficiency.** Reconnect backoff (`SungrowBackoffError`) no longer wastes retries, `response is None` updates timeout counters consistently, hubs close in parallel on unload/shutdown, `_identity_seen` is no longer latched before the device exists, `8052` invalid readings are ignored while `8051` is disabled (`0x55`), and `DeviceRegistry.async_get_device_by_identifier` is used when available (HA 2026.10+ compatibility).
- **Time-weighted `PowerAverager`.** Battery time-to-full and time-to-empty estimates now weight power samples by elapsed time rather than sample count.
- **Blueprints.** `grid_outage_alert.yaml` and `ev_charger_fault_alert.yaml` now trigger on `to: "on"` without requiring `from: "off"`, so restarts during an active outage or fault are caught (restore/clear still require `from: "on"`).
- **Diagnostics redaction.** PVOutput `extended_entities` and `last_result.payload` are now redacted in diagnostics downloads.
- Removed a stray pre-0.2.0 `test_init.py` from `custom_components/sungrow_ems/`.
- **Reconfigure** no longer forgets that the phase B/C sensors were already enabled once, so it no longer turns them back on after you disabled them.
- **Inverter swapped while Home Assistant runs.** When the model changes (for example SH10RS to SH20T), blocks the new model does not have are no longer reported as stale, and their old readings (MPPT 4) and the new model's unsupported values are cleared. Those sensors show unavailable instead of the old inverter's values. Before, this needed a restart.

### Changed
- Clearer wording in the options and actions: *Enable control* now lists the AC22 charge current, and *Start forced charge* explains the default charge power without an iHomeManager (the inverter's battery converter rated power, 5628).

### Documentation
- Full documentation check against the code. README: install steps for both the built-in Marketplace (Home Assistant 2026.11+) and HACS (2026.10), fixed configuration table, option ranges, forced-charge defaults, PVOutput details, the full list of meter sensors disabled behind an iHM, test count (180). ENTITIES_MAP: model profiles for every inverter family. ARCHITECTURE: corrected how restores affect the write cooldown and budget. WRITE_CANDIDATES: out-of-date steps removed. Site-specific details removed from the public docs.

### Changed (development)
- Added `tests/test_package.py` to fail if test files or other non-source files appear in `custom_components/sungrow_ems/`.
- Added a **Documentation** section to `README.md` linking to `docs/ENTITIES_MAP.md`, `docs/ARCHITECTURE.md` and `docs/WRITE_CANDIDATES.md`.
- Updated `precheck.sh` to keep only generic personal-data patterns in the repository, optionally load extra patterns from an external file, work without a git checkout, and skip the write-safety test with a warning when the test environment is not installed.
- Refreshed `docs/ARCHITECTURE.md` and `docs/ENTITIES_MAP.md` for v0.2.0.
- Added `tests/test_inverter_swap.py`: an end-to-end SH10RS → SH20T swap against the mock Modbus server (restart and no-restart cases). `tests/snapshot_factory.py` can now set the serial and lifetime counters.

## 0.2.0

First GitHub release since 0.1.8: it includes everything in 0.1.9 and 0.1.10 below, which were not published separately.

Control is **opt-in** (options → *Enable control (advanced)*, off by default). Existing installs stay read-only after the update.

### Added
- **Write safety framework.** One write path (`writer.SafeWriter`) with an allowlist (`profiles.WRITE_TARGETS`), model gate, range checks against live limits, no write when the value is already set, per-register cooldown, a daily write budget per register (EEPROM wear) and read-back verification. FC06 for one register, FC16 for U32 (low word first). Writes are refused while the device is not answering polls.
- **Backup reserve** number (inverter 13100, Min SoC … 100 %) and action `sungrow_ems.set_backup_reserve`.
- **Energy management mode** select (iHM 8024: Self-consumption / Forced mode). AI mode and Time plan have no documented code and show as unknown with the raw code.
- **EV charger mode** select (iHM 8048: Fast / ECO & fast / ECO & economic; Time plan needs *Allow unverified writes*).
- **EV charge current** number for an AC22 behind the WiNet-S (HR 21203, unverified community map; needs an AC22 unit ID and *Allow unverified writes*).
- **Forced charge to a target SoC** (`force_charge_start` / `force_charge_cancel`) with automatic restore of the exact previous settings on target, time limit, cancel, Home Assistant stop, and after a crash (session stored before the first write). Methods: iHM Compulsory (default with an iHM), inverter Compulsory (no iHM only) and Backup reserve. Stops without writing back if the mode is changed in the app. **Force charge state** sensor.
- **Model profiles** keyed by the inverter's device type code (SH8.0-10RS, SH5-25T, …): phases, MPPT count, blocks to skip, registers the protocol marks unsupported, documented write targets. On an SH20T the MPPT 4 block is skipped, inverter 13039 is not published (capacity comes from iHM 8147) and the phase B/C sensors are enabled once.
- `scripts/dump_registers.py` (register snapshot to JSON + CSV, single-register fallback on refused blocks) and `tests/mock_modbus_server.py` (Modbus TCP mock seeded from a snapshot, with battery dynamics).
- Diagnostics: write log, per-register write counts, force-charge session, model profile.

### Changed
- **Daily consumption is an energy balance**: PV + import − export − total battery charge (13040) + discharge (13026), no efficiency factor. It used to subtract only PV charging (13012) and multiply discharge by 0.85, which counted grid-to-battery energy as house load. Validated on 19–20 Nov 2026 against the iHM load integral (within 1–2 %); 20 Nov: 59.4 kWh (iHM 58.4, old formula 74.9, iSolarCloud Load 61.3 on the DC side).
- **Self sufficient** = PV to home + battery discharge to home (no efficiency factor). Energy bought for the home is import minus grid-to-battery, so Self sufficient % and Purchased % treat battery energy as self-supplied.
- **Daily battery charge from grid** never goes down within a day (no more 0.1 kWh flicker).
- Platforms now include `number` and `select`; they create nothing while control is off. Control entities are removed again when control is turned off.

### Removed
- **Battery discharge efficiency** option. Config entry migration 1.3 → 1.4 removes it from existing installs.

### Changed (development)
- `tests/test_read_only.py` is replaced by `tests/test_write_safety.py`, which pins the write allowlist and checks that only `writer.py` calls the hub's write method.

## 0.1.10

### Fixed
- **PV split behind an iHomeManager.** *Daily export to grid %*, *Daily consumption from PV* and its % used the inverter's PV export counter (13005), which reads 0 when the grid meter is on the iHM, so today's export was never counted as PV. With an iHM the iHM daily export is now used; 13005 only on systems without one. *Daily consumption* and *Self sufficient* are unchanged.
- **Registers marked "not supported" after a brief rejection.** When the inverter (or the WiNet-S in front of it) rejected a whole table for a moment, every register in it was marked unsupported for an hour and its last value kept showing. A register that has been read before is now only marked unsupported after 10 rejections in a row; until then its block counts as a failed read (retried on the next poll, unavailable after *failure threshold* polls).
- The hub's *last error* in diagnostics no longer wraps each "waiting before reconnecting" notice inside the next one, and now has a time (`last_error_at`).

### Changed
- **With an iHomeManager, the inverter's meter-based registers are disabled by default** (protocol note 1: they need a meter wired to the inverter): meter power 5601–5607, PV export 13005/13006, load and export power 13008/13010, direct consumption 13017/13018, self-consumption 13029, import 13036/13037 and export 13045/13046. Existing installs: *Total PV export*, *Daily direct consumption* and *Total direct consumption* are disabled once on update; the others were already off, and anything you turned on yourself is left on. Without an iHM nothing changes.

### Added
- Diagnostics: age, refresh interval and fail streak for each read block, and a count of temporary rejections per hub.

## 0.1.9

### Added
- **PVOutput donation mode: battery values b1–b5.** Auto by default: b1 battery power (+ charging / − discharging), b2 SoC, b3 usable battery size (reported capacity × Max–Min SoC), b4 lifetime charge, b5 lifetime discharge. Each can be changed or set to *Do not send*. PVOutput needs b1, so the group is left out when b1 has no value.
- **PVOutput v7–v12 from any Home Assistant entity** (for example a weather station). Empty by default (*do not send*). Unavailable or non-numeric states are left out of that upload instead of being sent as 0.
- **PVOutput donation status** sensor (diagnostic): *Active* / *Not active* from the hourly limit PVOutput reports (300 = donation), or PVOutput's own error message when it refuses donation-only values. While donation is configured but not active, uploads carry on with the standard values only.
- The setup checks the chosen account type against PVOutput and says so when a key is not in donation mode.

- **Inverter power limitation readback** (protocol V1.1.17, disabled by default, diagnostic): *Feed-in limitation ratio* (13088), *Active power limitation* (13089) and *Active power limit ratio* (13090). They come from the existing settings read, so no extra Modbus requests.

### Changed
- **Register map checked against inverter protocol V1.1.17** (was V1.1.4), for the SH8.0-10RS.
- **Inverter settings (holding registers) are read every 5 minutes instead of every minute**, as the protocol asks for read-write registers forwarded through WiNet-S. Values stay shown between reads; a failed read is retried on the next poll. Changes made in iSolarCloud to Min SoC, Max SoC or Backup reserve can take up to 5 minutes to reach the battery sensors. iHomeManager settings are still read every minute.
- **Running state** recognises *Microgrid operation* (0x0014), *Derating running* (0x0080) and *Communication fault* (0x2500) instead of showing *Unknown*.
- **Inverter Protocol version** shows a version such as *V1.1.7* instead of a hex code.
- **DRM state** shows *DRM0*–*DRM8* instead of a number.
- **Model** knows the device codes added up to V1.1.17 (SH-RL, MG-RL, SH-CX, MG-TL) and uses Sungrow's names for SH-T models.
- *Meter active power* (5601) and *Charge/discharge power (inverter)* (13052) are now documented by Sungrow and no longer marked unverified.
- **PVOutput sends either power (v2 + v4, default) or energy (v1 + v3)**, not both, as PVOutput recommends. Chosen on the live status step.
- PVOutput values that mean "no data" are left out: inverter temperature of 0 °C (asleep), grid voltage below 90 V, battery SoC of 0 %.
- v7–v12 no longer take Sungrow EMS values from a list; earlier mappings there are dropped (pick the entities instead).
- **Time until fully charged / discharged show hours and minutes** (e.g. *7h 27m*). They are now text sensors, with `minutes` and `finishes_at` attributes; Home Assistant may offer to delete their old long-term statistics.
- **iHomeManager Device type is now Model** and shows *iHomeManager* (register 8000, fixed code 0x072A) instead of the raw code. The entity ID is unchanged.
- **Shorter device and entity names.** The devices are now called after the inverter model (for example *SH10RS*, or *Inverter* while the model is unknown) and *iHM*, and Home Assistant puts the device name in front of each entity name. The " (iHM)" tag from 0.1.7 is gone: *Battery SoC (iHM)* is now shown as *iHM Battery SoC*. Entity IDs and unique IDs are unchanged.

### Fixed
- *Battery current (13021)* and *Battery power (13022)* dropped readings of −0.1 A / −1 W. Protocol V1.1.17 confirms these registers are signed (S16) on the SH8.0-10RS, so 0xFFFF is −1, not "no data".

### Removed
- **Inverter Protocol number** (4950–4951, disabled by default). Sungrow made these registers *Reserved* in protocol V1.1.7. The entity is removed from the registry on setup.

Unchanged on purpose: firmware information (13250–13294), channel 2 meter (13200–13207), DO configuration (13001), PV power limitation (13018), MPPT 5–10 (5117–5133) and load rated power (33274) are not supported on the SH3.0-10RS, so they are not read.

No other entity IDs or unique IDs changed.

## 0.1.8

### Added
- **Connection** binary sensor for each device (connectivity, diagnostic). It turns off when the device's entities go unavailable and back on when polling recovers. It only changes on a real connect or disconnect, so it adds nothing to the Activity log or the database while things are running normally.

### Changed
- **Last successful poll is disabled by default on new installs.** It changes on every poll (every 10 s), which filled the Activity log and the database. Existing installs keep it as it is: disable it on each device page if you don't want it. Poll counters are also in *Download diagnostics*.

No entity IDs or unique IDs changed.

## 0.1.7

### Changed
- **iHomeManager entities are tagged "(iHM)" in their names**, for example *Battery SoC (iHM)*, so values that both devices report can be told apart on dashboards. Entity IDs and unique IDs are unchanged.
- **Device pages show the address each device is polled on**, for example *SH10RS @ <host>* and *iHomeManager @ <host>*.

### Fixed
- *Battery charging power* showed "-0 W" while the battery was idle.

No entity IDs or unique IDs changed.

## 0.1.6

### Added
- **Battery status** (Charging / Discharging / Idle), from the inverter's power-flow flags (13001).
- **Time until fully charged** and **Time until fully discharged**, in minutes, from the battery power averaged over two minutes.
- Three automation **blueprints** in `blueprints/automation/sungrow_ems/`: battery SoC alert, grid outage and restore alert, EV charger fault alert.

### Changed
- **Battery stored energy is replaced by Battery usable energy.** The old sensor was SoC × rated capacity. The new one uses the capacity between Min SoC (13059) and Max SoC (13058) and leaves out the Backup reserve SoC (13100) while the grid is up; off grid the reserve is counted. The old entity (`…inverter_battery_stored_energy`) is removed on upgrade and the new one is `…inverter_battery_usable_energy`; update dashboards and automations that used it. The former value is still there as the `stored_energy_kwh` attribute (now relative to Min SoC).
- *Feed-in limitation* and *Feed-in limitation ratio* (iHM 8028 / 8031) are disabled by default on new installs. Existing installs keep them enabled; disable them on the device page if you don't want them.
- *Grid state* (13030, reserved in the current protocol) shows "Not reported" instead of "Unknown (0)".

No other entity IDs or unique IDs changed.

## 0.1.5

**Scope decision: Sungrow EMS is read-only at this stage.** It is a Modbus TCP telemetry and energy-tracking integration. The write/control features previously planned for v0.2.0 (`select`, `number`, `switch`, services, VPP heartbeat) are withdrawn: register writes behave differently across models and regional firmware and can affect inverters, batteries and EV chargers. This may be revisited in future, but nothing is planned.

### Removed
- All write code: the hub's FC06/FC16 methods, read-back verification, the register encoder and the `writable` register flag.
- The Phase 2 roadmap from the README, release notes, UI strings and code comments.
- Compatibility shims for pymodbus older than 3.10 and for old Home Assistant device-registry lookups.

### Changed
- The hub can only call `read_input_registers` and `read_holding_registers`.
- iHomeManager settings (8024–8052) are read once a minute instead of every poll: one paced request fewer per iHM poll. The block is renamed `ihm_control` → `ihm_settings`.
- Sockets are released by an on-unload callback, so a setup that fails part-way can no longer hold the iHomeManager's single TCP slot.
- Options use `OptionsFlowWithReload`: one reload, and only when something changed.
- Sensor presets are a data-driven table shared by register and calculated sensors.
- Requires Home Assistant 2026.10+ and `pymodbus>=3.10.0`.

### Added
- *Download diagnostics* with hosts and serial number redacted.
- Test suite (`tests/`), including guards that fail if write code or control platforms are introduced.

No entity IDs or unique IDs changed.

## 0.1.4

First public beta. See the [0.1.4 release on GitHub](https://github.com/Maximo101/sungrow_ems/releases).
