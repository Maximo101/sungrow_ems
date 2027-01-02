# Sungrow EMS for Home Assistant

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/custom_components/sungrow_ems/brand/logo.png" alt="Sungrow EMS Logo" width="200">
</p>

[![GitHub release](https://img.shields.io/github/v/release/Maximo101/sungrow_ems)](https://github.com/Maximo101/sungrow_ems/releases)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Maximo101&repository=sungrow_ems&category=integration)
[![Validate](https://github.com/Maximo101/sungrow_ems/actions/workflows/validate.yml/badge.svg)](https://github.com/Maximo101/sungrow_ems/actions/workflows/validate.yml)
![Read-only by default](https://img.shields.io/badge/Modbus-read--only%20by%20default-blue)

A **100 % local** Home Assistant integration for Sungrow hybrid inverters, the Sungrow **iHomeManager** (iHM), and (optionally) the **AC22E-01** EV charger over Modbus TCP / Modbus over TLS. It gives you fast telemetry and ready-made energy tracking, plus a small set of opt-in controls, with no iSolarCloud account, no cloud polling, no YAML and built-in dashboard cards.

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/card3.png" alt="Sungrow EMS Live Power Flow, Energy Distribution and Energy Breakdown cards">
</p>

> [!WARNING]
> **Work in progress and active testing.** See [Tested hardware](docs/TESTED_HARDWARE.md) for verified models and firmware. Reports from other models are very welcome.

## What's new - Latest

- **v0.3.0 (stable):** Comprehensive stability and reliability hardening pass — fixed blueprint `trigger_variables`, queued execution, unavailable-load and house-load floor guards; serialised `ForceChargeManager` state transitions and shutdown restore; fixed pre-dawn solar forecast credit and offline EMA guards in the Overnight Planner; added `NaN`/`inf` external-entity protection, exact-span Modbus split confirmation, longest-first diagnostics host redaction, battery unit conflict validation, UI device removal (`async_remove_config_entry_device`), and Lovelace card fixes (*Phase Loads* `exclude_ev`, DST-safe *Energy Breakdown* buckets, request sequencing, and unit/sign handling).
- **v0.2.x summary:** Built into a full local energy-management suite listed in the default Home Assistant Marketplace / HACS catalogue: eleven zero-dependency built-in Lovelace cards, optional read-only **Electricity pricing & FiT**, **Free-energy window**, and **Battery & overnight load planner** trackers, direct **AC22E-01** EV charger (Modbus/TLS) and dual-stack **Battery** devices, three-phase per-phase house energy sensors, clean Activity feeds, five automation blueprints, and hardened opt-in controls (guarded forced charge, forced discharge `0xBB`, live power adjustment, and hardware-verified write safety).

Full release history is in the [CHANGELOG](CHANGELOG.md).

## Features

- **100 % local Modbus TCP / TLS.** Talks directly to your Sungrow inverter (WiNet-S / LAN), optional iHomeManager, optional **AC22E-01** EV charger (direct Modbus/TLS), and optional **Battery** / **Battery 2** stacks with fast 10 s polling, independent per-device coordinators, sentinel filtering and resilient reconnects.
- **Ready-made energy & battery tracking (no YAML).** Spike-filtered grid meters for the Energy dashboard, daily consumption, self-sufficiency, PV split percentages, battery status, usable energy, and time-to-full / time-to-empty estimates.
- **Built-in dashboard cards.** Eleven zero-dependency Lovelace cards (Live Power Flow, Energy Distribution, Daily Overview, Solar Distribution, Self Sufficiency, Energy Analysis, Energy Bar Chart, Electricity Cost, Overnight Planner, Free Energy Window, and Phase Loads) with visual editors and auto-detection.
- **Optional battery & overnight load planner.** Learns hourly household consumption (excluding EV charging), optionally reads external solar forecast entities (e.g. Solcast PV Forecast today/tomorrow/remaining-today) with local self-calibration, and calculates required overnight SoC, exportable battery surplus, and estimated sunrise SoC.
- **Optional electricity pricing & FiT.** Local time-of-use import tariffs, feed-in tariffs (including negative FiT), optional external live price/FiT sensor entities, capped free/peak windows, daily supply charge, net cost today/yesterday, and cumulative cost/credit statistics in Home Assistant's currency.
- **Optional free-energy window tracker.** Track grid import inside a daily free-energy or capped off-peak window with *Free energy active*, *Used* and *Remaining* entities.
- **Opt-in control (advanced).** Off by default. Guarded writes for Backup reserve, iHM energy management mode, EV charger mode, and forced charge / forced discharge to a target SoC with automatic restore.
- **Optional PVOutput.org upload.** Off by default. Live or daily uploads to PVOutput.org, including donation-tier battery (`b1`–`b5`) and extended (`v7`–`v12`) values. See [docs/PVOUTPUT.md](docs/PVOUTPUT.md).
- **Automation blueprints.** Ready-to-import blueprints for battery SoC alerts, grid outage/restore alerts, EV charger faults, Free-energy window auto-charge, and Peak FiT surplus export.

## Read-only by default

Out of the box Sungrow EMS is a **telemetry and energy-tracking** integration. It **does not write** to your inverter, battery, iHomeManager or EV charger unless you turn on **Enable control** in the options.

- With control off, the only Modbus function codes it sends are **FC03** and **FC04** (read holding / input registers), there are no `number` or `select` entities, and the control actions refuse to run.
- Settings such as EMS mode, SOC limits, export limit and EV charger mode are shown as **read-only diagnostic sensors**.

## Control (opt-in, advanced)

Off by default. Turn on **Enable control (advanced)** under **Settings → Devices & services → Sungrow EMS → Configure** to expose guarded device controls (*Backup reserve*, iHM *Energy management mode*, and iHM *EV charger mode*) plus safe forced-charge and forced-discharge Home Assistant actions (`force_charge_start` / `force_charge_cancel`, `force_discharge_start` / `force_discharge_cancel`, `force_charge_set_power`, and `set_backup_reserve`) with live bounds, cooldowns, 24-hour EEPROM write budgets, double read-back verification, and crash-safe automatic restore.

See **[docs/CONTROL.md](docs/CONTROL.md)** for full details, writable registers, Developer Tools examples, actions, and safety guardrails.

## Key metrics

A selection of the entities (some are disabled by default). With an iHomeManager there are 241 (181 without one), plus 31 with the optional **AC22E-01** EV charger device, 9 per optional **Battery** / **Battery 2** stack device (`battery_unit` / `battery_2_unit`, up to +18), 2 with PVOutput, 3 with Free-energy window, 9 with Electricity pricing, 5 with Overnight load planner, and 2 to 4 with control on. The full list is in [docs/ENTITIES_MAP.md](docs/ENTITIES_MAP.md). Home Assistant shows each entity with its device name in front, e.g. *SH10RS Daily PV generation*, *iHM Battery SoC*, or *AC22E-01 Charging power*. Entity IDs keep the `sungrow_ems_inverter_` / `sungrow_ems_ihomemanager_` / `sungrow_ems_ev_charger_` / `sungrow_ems_battery_` / `sungrow_ems_battery_2_` prefixes whatever the devices are called.

| Metric | Entity | Unit | Source |
|---|---|---|---|
| Solar production now | `sensor.sungrow_ems_inverter_pv_dc_power` | W | Inverter |
| Solar production today / lifetime | `…inverter_daily_pv_generation`, `…inverter_total_pv_generation` | kWh | Inverter |
| MPPT 1–4 voltage and current | `…inverter_mppt1_voltage`, `…inverter_mppt1_current`, … | V, A | Inverter |
| House load now | `sensor.sungrow_ems_ihomemanager_load_power` | W | iHM |
| Grid power now (+ import, − export) | `sensor.sungrow_ems_ihomemanager_grid_active_power` | W | iHM |
| Grid import / export now (split) | `…ihomemanager_active_import_from_grid`, `…ihomemanager_active_export_to_grid` | W | Calculated |
| Grid import / export lifetime (spike-filtered) | `…ihomemanager_grid_import_safe`, `…ihomemanager_grid_export_safe` | kWh | Calculated |
| Grid import / export today | `…ihomemanager_daily_import`, `…ihomemanager_daily_export` | kWh | Calculated |
| Battery state of charge | `sensor.sungrow_ems_inverter_battery_soc` | % | Inverter |
| Battery status (Charging / Discharging / Idle) | `sensor.sungrow_ems_inverter_battery_status` | text | Calculated |
| Battery usable energy | `sensor.sungrow_ems_inverter_battery_usable_energy` | kWh | Calculated |
| Time until fully charged / discharged | `…inverter_time_until_fully_charged`, `…inverter_time_until_fully_discharged` | min (duration; formatted text in `formatted` attribute) | Calculated |
| Battery power (charging / discharging split) | `…inverter_battery_charging_power`, `…inverter_battery_discharging_power` | W | Calculated |
| Battery charge / discharge today | `…inverter_daily_battery_charge`, `…inverter_daily_battery_discharge` | kWh | Inverter |
| Battery health, temperature, voltage | `…inverter_battery_health`, `…inverter_battery_temperature`, `…inverter_battery_voltage` | %, °C, V | Inverter |
| Consumption today | `sensor.sungrow_ems_inverter_daily_consumption` | kWh | Calculated |
| Self-sufficiency today | `…inverter_self_sufficient`, `…inverter_self_sufficient_percentage` | kWh, % | Calculated |
| Where today's PV went (battery / home / grid) | `…inverter_battery_charged_from_pv_percentage`, `…inverter_daily_consumption_from_pv_percentage`, `…inverter_daily_export_to_grid_percentage` | % | Calculated |
| EV charger power, status and cumulative energy (via iHM) | `…ihomemanager_ev_charger_power`, `…ihomemanager_ev_charger_status`, `…ihomemanager_total_ev_charge_energy` | W, text, kWh | iHM / Calculated |
| AC22E-01 EV charger (optional direct device) | `sensor.sungrow_ems_ev_charger_charging_power`, `…ev_charger_session_energy`, `…ev_charger_total_charged_energy`, `binary_sensor.sungrow_ems_ev_charger_car_connected`, `…ev_charger_charging` | W, kWh, on/off | AC22E-01 |
| Per-phase backup energy & EV-excluded house load (3-phase) | `…inverter_backup_phase_a_energy`, `…inverter_backup_phase_a_house_energy`, `…inverter_backup_phase_a_house_power` (A/B/C) | kWh, W | Calculated |
| System status (decoded power flow) | `sensor.sungrow_ems_inverter_system_status` | text | Calculated |
| Inverter state and temperature | `…inverter_running_state`, `…inverter_temperature` | text, °C | Inverter |
| Grid voltage and frequency | `…ihomemanager_grid_voltage_a`, `…ihomemanager_grid_frequency` | V, Hz | iHM |
| Off-grid, inverter fault, EV charger fault | `binary_sensor.sungrow_ems_inverter_off_grid_backup_mode`, `…inverter_inverter_fault`, `…ihomemanager_ev_charger_fault` | on/off | Calculated |
| Connection (on = being polled) | `binary_sensor.sungrow_ems_inverter_connection`, `…ihomemanager_connection`, `…ev_charger_connection` | on/off | Diagnostic |
| Last successful poll, with counters (disabled by default) | `…inverter_last_successful_poll`, `…ihomemanager_last_successful_poll`, `…ev_charger_last_successful_poll` | timestamp | Diagnostic |

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/ihm1.png" alt="Sungrow EMS - IHM">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/inverter1.png" alt="Sungrow EMS - Inverter">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/ev1.png" alt="Sungrow EMS - EV Charger">
</p>

### Energy dashboard

| Energy dashboard slot | Entity |
|---|---|
| Grid consumption | `sensor.sungrow_ems_ihomemanager_grid_import_safe` |
| Return to grid | `sensor.sungrow_ems_ihomemanager_grid_export_safe` |
| Solar production | `sensor.sungrow_ems_inverter_total_pv_generation` |
| Battery: energy going in | `sensor.sungrow_ems_inverter_total_battery_charge_cumulative` |
| Battery: energy coming out | `sensor.sungrow_ems_inverter_total_battery_discharge` |
| Grid consumption price *(optional)* | *Current electricity price* (when Electricity pricing is enabled) |
| Return to grid rate *(optional)* | *Current feed-in tariff* (when Electricity pricing is enabled) |

To track electricity costs in Home Assistant's Energy dashboard, enable **Electricity pricing & cost tracker** under **Configure**, then in **Settings → Dashboards → Energy** edit your Grid consumption source and pick **Use an entity with the current price** → *Current electricity price*, and for Return to grid pick **Use an entity with the current rate** → *Current feed-in tariff*.

Sungrow EMS also includes built-in dashboard cards — including an **Electricity Cost** card that shows live rates plus today's and yesterday's net cost with your daily supply charge included.

### Built-in dashboard cards

Sungrow EMS bundles eleven self-contained Lovelace cards with no external dependencies (no ApexCharts or separate HACS frontend install required). They register automatically on startup with a visual editor and entity auto-detection:

| Card | Type | Purpose |
|---|---|---|
| **Sungrow EMS: Live Power Flow** | `custom:sungrow-ems-power-flow-card` | Animated SVG power-flow diagram (Solar, Grid, Home, Battery, optional EV) with proportional source rings, dynamic state colours, SoC-filled battery icon, directional arrows and battery status footer |
| **Sungrow EMS: Energy Distribution** | `custom:sungrow-ems-energy-distribution-card` | Period energy distribution flow diagram (**Day / Week / Month / Year**) for Solar, Grid, Battery, Home and optional EV |
| **Sungrow EMS: Daily Overview** | `custom:sungrow-ems-daily-overview-card` | Two-column daily energy summary grid (PV, Home, Discharge/Charge, Purchase/Feed-in, Battery usable & SoC, plus optional custom bottom tiles) |
| **Sungrow EMS: Solar Distribution** | `custom:sungrow-ems-solar-distribution-card` | Donut chart of today's PV split (Home, Battery, Export) |
| **Sungrow EMS: Self Sufficiency** | `custom:sungrow-ems-self-sufficiency-card` | Donut chart of today's Self-sufficient vs Purchased share (automatically adds a **Free energy** slice when the free-energy tracker is active) |
| **Sungrow EMS: Energy Analysis** | `custom:sungrow-ems-energy-analysis-card` | Daily 00:00–24:00 power chart for Solar, Home, Grid, Battery and optional EV charger / SoC |
| **Sungrow EMS: Energy Bar Chart** | `custom:sungrow-ems-energy-bar-card` | Day / Week / Month / Year stacked energy bars using HA recorder statistics (Solar, Battery, Grid, optional EV charge) with optional kWh and net cost pills |
| **Sungrow EMS: Electricity Cost** | `custom:sungrow-ems-cost-card` | Compact summary of live import price, feed-in tariff, net cost today (with supply charge) and yesterday's net cost |
| **Sungrow EMS: Overnight Planner** | `custom:sungrow-ems-planner-card` | Compact summary of predicted overnight load, required SoC, exportable battery surplus, estimated sunrise SoC, and optional expected export credit & projected daily charge tiles |
| **Sungrow EMS: Free Energy Window** | `custom:sungrow-ems-free-energy-card` | Compact free-energy / capped off-peak window card showing cap progress, used/remaining kWh, live active consumption, grid import, and estimated time to cap |
| **Sungrow EMS: Phase Loads** | `custom:sungrow-ems-phase-loads-card` | Three-phase live house load and daily energy breakdown with custom phase labels and optional 3-phase EV exclusion |

**How to add them:** open your dashboard, click **Edit Dashboard → Add Card**, and search for **`sungrow`**:

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/cards.png" alt="Add Sungrow EMS cards in Home Assistant">
</p>

**Examples:**

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/card1.png" alt="Sungrow EMS Daily Overview, Self Sufficiency and Solar Distribution cards">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/card2.png" alt="Sungrow EMS Energy Analysis card">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/card4.png" alt="Sungrow EMS Electricity Cost and Overnight Planner cards">
</p>

## Requirements

| Device | Port | Unit (slave) ID | Notes |
|---|---|---|---|
| Sungrow hybrid inverter (WiNet-S / WiNet-S2 or LAN) | **502** | **1** | Modbus TCP must be enabled on the dongle |
| iHomeManager *(optional)* | **503** (or 502 / 504) | **247** | Fixed by the iHM protocol; one TCP connection per port |
| AC22E-01 EV charger *(optional)* | **516** (TLS 1.2) | **248** | Direct Modbus TCP over TLS 1.2; independent of the iHM |

- **Inverter:** Modbus TCP must be enabled on the WiNet-S / WiNet-S2 (or LAN) interface.
- **iHomeManager (optional):** Modbus TCP must be enabled on the iHM during local commissioning (by your installer or via local access). The iHM listens on ports **502, 503 and 504** and allows **only one TCP connection per port**. If another tool (SunGather, another integration) already uses 503, pick 502 or 504.
- **AC22E-01 EV charger (optional):** Polled directly over Modbus TCP / TLS 1.2 on port **516** (unit **248**) as its own **AC22E-01** device, giving native lifetime & session energy, car-connected status, pilot voltage and limits. Works with or without an iHomeManager.
- A fixed IP (DHCP reservation) for each configured device is strongly recommended.
- Home Assistant **2026.10 or newer**.

## Installation

### Marketplace or HACS (recommended)

Sungrow EMS is listed in the default Home Assistant Marketplace / HACS catalogue.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Maximo101&repository=sungrow_ems&category=integration)

**Home Assistant 2026.11 or newer (Marketplace, built in):**
1. Go to **Settings → Marketplace**.
2. Search for **Sungrow EMS** and download it.
3. Restart Home Assistant.

**Home Assistant 2026.10 (HACS):**
1. Open **HACS**.
2. Search for **Sungrow EMS** and download it.
3. Restart Home Assistant.

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/marketplace.png" alt="Home Assistant">
</p>

<details>
<summary>Custom repository (fallback)</summary>

If **Sungrow EMS** does not appear in search yet, add it manually:

1. In **Settings → Marketplace** (HA 2026.11+) or **HACS** (HA 2026.10), open the menu (⋮) and choose **Add from link** / **Custom repositories**.
2. Add `https://github.com/Maximo101/sungrow_ems` with category **Integration**.
3. Find **Sungrow EMS**, download it, and restart Home Assistant.

</details>

### Manual

1. Download the source code from the [latest release](https://github.com/Maximo101/sungrow_ems/releases).
2. Copy the `custom_components/sungrow_ems/` folder into your `config/custom_components/` folder (so `config/custom_components/sungrow_ems/manifest.json` exists).
3. Restart Home Assistant.

## Configuration

**Settings → Devices & services → Add integration → Sungrow EMS**

| Field | Default | Notes |
|---|---|---|
| Inverter host | — | IP address or hostname of the WiNet-S / LAN interface (a wired Ethernet connection is preferred) |
| Inverter port | 502 | |
| Inverter unit ID | 1 | |
| Use iHomeManager | on | Turn off if you don't have one |
| iHomeManager host | — | IP address or hostname of the iHM. Required when the iHM is enabled |
| iHomeManager port | 503 | Each port takes one connection: use 502 or 504 if 503 is taken |
| iHomeManager unit ID | 247 | Fixed by the iHM protocol; leave as is |
| Use EV charger (AC22E-01) | off | Turn on to poll a Sungrow AC22E-01 EV charger directly as its own device |
| EV charger host | — | IP address or hostname of the AC22E-01. Required when enabled |
| EV charger port | 516 | Modbus/TLS port of the AC22E-01 |
| EV charger unit ID | 248 | Default Modbus unit ID of the AC22E-01 |
| Use TLS for EV charger | on | AC22E-01 uses Modbus TCP over TLS 1.2 on port 516 |
| Enable PVOutput | off | See [PVOutput.org upload](docs/PVOUTPUT.md) |

**Give each configured device a fixed IP address (a DHCP reservation in your router).**

The integration reads the inverter serial number during setup and uses it as the entry's unique ID, so the same inverter can't be added twice. Hosts and ports can be changed later with **Reconfigure**. If you replace the inverter, Reconfigure asks you to confirm the new serial number and keeps all entities and their history.

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/ha1.png" alt="Sungrow EMS">
</p>

### Options

**Settings → Devices & services → Sungrow EMS → Configure**

| Option | Default | What it does |
|---|---|---|
| Inverter poll interval | 10 s | 5–300 s |
| iHomeManager poll interval | 10 s | 5–300 s. Keep ≥ 10 s; each poll is about 3 paced requests |
| Request timeout | 3 s | 1–10 s, per Modbus request |
| Retries per request | 2 | 0–5 extra attempts after a timeout or busy reply |
| Minimum gap between iHM requests | 1.0 s | 1–5 s. Protocol minimum is 1.0 s |
| Failed polls before unavailable | 6 | 1–60. Until then, last good values are held |
| Battery capacity override | 0 (auto) | 0–200 kWh rated capacity. 0 = read from the hardware (iHM 8147 → inverter 13039 → 5639) |
| Battery pack 1 unit ID (optional) | 0 (off) | 0–247 (typically 2 for the first SBR stack behind WiNet-S). Leave at 0 if you only want combined battery totals on the inverter device |
| Battery pack 2 unit ID (optional) | 0 (off) | 0–247 (typically 3 for a second SBR stack on dual-stack systems). Leave at 0 if you have one stack or only want combined totals on the inverter device |
| Spike filter: largest jump | 50 kWh | 1–1000. Grid Import/Export Safe ignore bigger single steps; the daily import/export meters skip bigger single steps too |
| Spike filter: largest daily total | 200 kWh | 10–2000. A daily import or export at or above this counts as 0 in Daily consumption and the PV split |
| Spike filter: readings to re-baseline | 3 | 2–30 consistent readings needed to accept a new baseline |
| Enable free-energy window tracker | off | Track grid import inside a daily free-energy or capped off-peak window (start, end, optional daily kWh cap) |
| Enable electricity pricing & cost tracker | off | Configure import tariffs (supply charge, default/shoulder, peak, off-peak, capped special/free) and feed-in tariffs in Home Assistant's currency |
| Enable battery & overnight load planner | off | Learn hourly house load (excluding EV charging), optionally link external solar forecast entities with local self-calibration, and calculate required overnight SoC, exportable battery surplus and estimated sunrise SoC |
| Enable control (advanced) | off | See [Control](#control-opt-in-advanced). Turning it on opens a second page with the setting below |
| Forced charge time limit | 240 min | 10–720 min |
| Enable PVOutput | off | See [PVOutput.org upload](docs/PVOUTPUT.md) |

Saving changed options reloads the integration. Turning optional features off cleans up their entities while keeping your saved settings for next time.

## PVOutput.org upload (optional)

Off by default. Sungrow EMS can upload live status (every 5–15 min) or daily summaries to [PVOutput.org](https://pvoutput.org/), including donation-mode battery (`b1`–`b5`) and extended (`v7`–`v12`) values. It is the only part of the integration that talks to the internet.

See **[docs/PVOUTPUT.md](docs/PVOUTPUT.md)** for full setup steps, auto-source mappings and notes.

## Entities

Up to five devices are created: the inverter, named after its model as read over Modbus (for example **SH10RS** or **SH20T**, or **Inverter** if the model code is unknown), **iHM** for the optional iHomeManager, **AC22E-01** for the optional EV charger, and **Battery** / **Battery 2** for optional individual SBR battery stacks. Renaming them in Home Assistant is fine; entity IDs do not change.
Some rarely useful or unreliable sensors are disabled by default; enable them from the device page if you need them. Holding-register readbacks (settings) are diagnostic entities.
See [Key metrics](#key-metrics) for the main entities, and [docs/ENTITIES_MAP.md](docs/ENTITIES_MAP.md) for every entity, the register behind it and whether it is enabled by default.

### Consumption and self-sufficiency

- **Daily consumption** = PV + grid import − grid export − battery charge (13040) + battery discharge (13026). Checked against the iHomeManager's own load measurement over full days: within 1–2 %. It reads about 2–3 % below iSolarCloud's *Load*, which counts battery discharge on the battery (DC) side. Needs an iHomeManager for the grid figures.
- **Self sufficient (kWh)** = PV used in the home + battery discharge used in the home. Energy bought for the home is import minus what went from the grid into the battery, so battery energy counts as your own whatever charged it. **Self sufficient %** and **Purchased %** are shares of Daily consumption and always add up to 100. iSolarCloud counts all grid charging as purchased, so on days with grid charging its self-sufficiency is lower.
- **Daily battery charge from grid** = total charge (13040) − charge from PV (13012). It only goes up during the day.

### Battery sensors

Nothing here uses a fixed capacity; every figure comes from live readings.

- **Battery status** follows the inverter's own power-flow flags (register 13001), with the sign of the battery power as the fallback.
- **Battery usable energy** is the energy you can draw before discharging stops. The SoC the inverter reports runs from 0 % at *Min SoC* to 100 % at *Max SoC*, so the capacity behind it is `rated capacity × (Max SoC − Min SoC)`. While the grid is up, the *Backup reserve SoC* is held back and is not counted; in off-grid (backup) mode it is. The attributes show the parts: `usable_capacity_kwh`, `stored_energy_kwh` (everything above Min SoC), `reserved_energy_kwh`, `energy_to_full_kwh` and `discharge_floor`.
- **Time until fully charged / fully discharged** divide the energy still to go by the battery power averaged over two minutes. "Fully discharged" means the point where discharging stops: the backup reserve on grid, Min SoC off grid. They are numeric duration sensors in minutes (Home Assistant formats them as hours and minutes; `formatted`, `minutes`, and `finishes_at` are in the attributes). Each shows *Unknown* while the battery is going the other way or is idle. Charging slows near 100 %, so the last part of a charge takes longer than the estimate.

The SoC scaling between Min SoC and Max SoC is how Sungrow hybrids are observed to behave; it is not stated in the protocol document. If your system behaves differently, please open an issue.

## Blueprints

Five automation blueprints are in [`blueprints/automation/sungrow_ems/`](blueprints/automation/sungrow_ems). They are not installed with the integration: import the ones you want.

| Blueprint | What it does | Import |
|---|---|---|
| Battery SoC alert | Notifies when the SoC stays below or above a level. One automation per level. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fbattery_soc_alert.yaml) |
| Grid outage and restore alert | Notifies when the system goes off grid and when the grid is back. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fgrid_outage_alert.yaml) |
| EV charger fault alert | Notifies when the EV charger reports a fault, with the fault code. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fev_charger_fault_alert.yaml) |
| Free-energy window auto-charge | Automatically starts guarded `force_charge_start` during your daily free-energy or capped off-peak window and cancels cleanly when the cap margin is reached or the window ends, with optional extra cut-off actions and notifications. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Ffree_energy_auto_charge.yaml) |
| Peak FiT surplus export | Checks Overnight Planner surplus at peak FiT start, starts guarded `force_discharge_start` down to Required overnight SoC + an extra conservative buffer, supports an optional Toggle helper to skip/cancel on hot nights (with optional auto-reset at cut-off) and optional dynamic load-based export throttling (reduces discharge power when house load exceeds a threshold such as 1500 W while keeping discharge at or above current house load so it never draws from the grid, and ramps back up when load drops), cancels at cut-off and sends a daily export credit / net cost summary. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fpeak_fit_surplus_export.yaml) |

Or go to **Settings → Automations & scenes → Blueprints → Import blueprint** and paste the file's GitHub address. Each blueprint asks for the entity to watch and the notify action to call (for example `notify.mobile_app_my_phone`), and can run extra actions of your own.

## Known limitations

Inverter meter registers are disabled by default behind an iHomeManager, holding-register settings update slowly (1–5 min), direct Modbus writes to the AC22E-01 are not exposed (use iHM *EV charger mode* instead), and some model/firmware quirks apply (such as SH10RS register `13041` and suspected WiNet-S value caching).

See **[docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)** for full details.

## Troubleshooting

- **Cannot connect during setup:** check the IP and port, make sure Modbus TCP is enabled on the WiNet-S, and that nothing else holds the iHM port you chose.
- **Entities flicker unavailable:** raise *Failed polls before unavailable* or the timeout in Options.
- **Debug logging:**

  ```yaml
  logger:
    default: warning
    logs:
      custom_components.sungrow_ems: debug
      pymodbus: info
  ```

When opening an issue, please attach the diagnostics download (**Settings → Devices & services → Sungrow EMS → ⋮ → Download diagnostics**) and include your inverter model, iHM firmware and Home Assistant version.

## Tested hardware

Verified live on SH10RS (single-phase), SH20T (three-phase), SBR battery stacks, iHomeManager (`P014` / `P023`), and AC22E-01 EV chargers.

See **[docs/TESTED_HARDWARE.md](docs/TESTED_HARDWARE.md)** for tested models, firmware versions, verified control writes, and community model notes.

## Development

Sungrow EMS includes a `pytest` suite, `ruff` lint/format checks, a read-only register snapshot CLI (`scripts/dump_registers.py`), and a Modbus TCP mock server (`tests/mock_modbus_server.py`) for offline development.

See **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)** for setup, test commands, and mock-server usage.

## Documentation

- **[Control (opt-in, advanced)](docs/CONTROL.md)** — writable settings, forced charge/discharge, Developer Tools actions and safety guardrails.
- **[Tested hardware](docs/TESTED_HARDWARE.md)** — verified hardware, firmware, live write tests and model notes.
- **[PVOutput.org upload](docs/PVOUTPUT.md)** — optional live and daily PVOutput.org setup, auto sources and donation mode.
- **[Entities and register map](docs/ENTITIES_MAP.md)** — every entity, the register behind it and its formula.
- **[Known limitations](docs/KNOWN_LIMITATIONS.md)** — hardware quirks, protocol limits and model notes.
- **[Architecture](docs/ARCHITECTURE.md)** — how the integration works, including the write-safety design.
- **[Development](docs/DEVELOPMENT.md)** — running tests, lint, register snapshots and the mock Modbus server.
- **[Write candidates](docs/WRITE_CANDIDATES.md)** — audit of further write registers considered after 0.2.0.

## Credits

Thanks to:

- **[sungrow-solarcloud-haos-integration](https://github.com/Cyber40014/sungrow-solarcloud-haos-integration)**, for the inspiration to run both the Sungrow iHomeManager and hybrid inverter locally over Modbus only.
- **[SunGather](https://github.com/bohdan-s/SunGather)**, whose community register map was cross-checked for registers not covered by Sungrow's documents (those are flagged as unverified in `registers.py`).
- **Sungrow**, for publishing the *Communication Protocol of Residential and Small Industrial Hybrid Inverter* (V1.1.17) and the *iHM Communication Protocol* (V1.0.2), which every register here is cross-referenced against.
- The **[pymodbus](https://github.com/pymodbus-dev/pymodbus)** project.

## Disclaimer

This is an independent community project. It is **not affiliated with, endorsed by or supported by Sungrow**. "Sungrow", "iSolarCloud", "iHomeManager" and "WiNet" are trademarks of their respective owners.
