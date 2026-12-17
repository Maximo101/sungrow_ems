# Sungrow EMS for Home Assistant

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/custom_components/sungrow_ems/brand/logo.png" alt="Sungrow EMS Logo" width="200">
</p>

[![GitHub release](https://img.shields.io/github/v/release/Maximo101/sungrow_ems)](https://github.com/Maximo101/sungrow_ems/releases)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/Maximo101/sungrow_ems/actions/workflows/validate.yml/badge.svg)](https://github.com/Maximo101/sungrow_ems/actions/workflows/validate.yml)
![Read-only by default](https://img.shields.io/badge/Modbus-read--only%20by%20default-blue)

A **100 % local** Home Assistant integration for Sungrow hybrid inverters and the Sungrow **iHomeManager** (iHM), over Modbus TCP. It gives you fast telemetry and ready-made energy tracking, plus a small set of opt-in controls, with no iSolarCloud account, no cloud polling, no YAML and built-in dashboard cards.

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/card3.png" alt="Sungrow EMS Live Power Flow, Energy Bar Chart and Electricity Cost cards">
</p>

> [!WARNING]
> **Work in progress and active testing.** See [Tested hardware](docs/TESTED_HARDWARE.md) for verified models and firmware. Reports from other models are very welcome.

## What's new - Latest

- **v0.2.4 — Optional battery & overnight load planner + Overnight Planner card:** learns hourly house load (excluding EV charging), optionally integrates external solar forecast entities (such as Solcast PV Forecast) with local self-calibration, and exposes *Predicted overnight load*, *Required overnight SoC*, *Exportable battery surplus*, *Exportable surplus SoC* and *Estimated sunrise SoC* plus a new built-in *Overnight Planner* card.
- **v0.2.3 — Optional electricity pricing & cost tracker + 3 new built-in dashboard cards:** track live import prices, feed-in tariffs, daily/yesterday net costs (including daily supply charge) and cumulative cost/credit totals using Home Assistant's currency, plus new *Live Power Flow*, *Energy Bar Chart* and *Electricity Cost* Lovelace cards.

Full release history is in the [CHANGELOG](CHANGELOG.md).

## Read-only by default

Out of the box Sungrow EMS is a **telemetry and energy-tracking** integration. It **does not write** to your inverter, battery, iHomeManager or EV charger unless you turn on **Enable control** in the options.

- With control off, the only Modbus function codes it sends are **FC03** and **FC04** (read holding / input registers), there are no `number` or `select` entities, and the control actions refuse to run.
- Settings such as EMS mode, SOC limits, export limit and EV charger mode are shown as **read-only diagnostic sensors**.

## Control (opt-in, advanced)

> [!CAUTION]
> Writes change settings on your inverter and iHomeManager, and the iSolarCloud app shows the new values. Register behaviour differs across models and regional firmware. Turn control on only if you accept that, and keep the app at hand to put things back.

**Settings → Devices & services → Sungrow EMS → Configure → Enable control (advanced)**

Only these settings can be written, and only within their documented ranges:

| Entity / action | Register | Notes |
|---|---|---|
| *Backup reserve* (number), action `sungrow_ems.set_backup_reserve` | inverter HR 13100 | Min SoC … 100 %. On grid, a battery below the reserve is charged up to it |
| *Energy management mode* (select, iHM) | iHM HR 8024 | Self-consumption (1) or Forced mode (5, *Compulsory*). The app's AI mode and Time plan have no documented code: they show as *unknown* with the raw code |
| *EV charger mode* (select, iHM) | iHM HR 8048 | Fast / ECO & fast / ECO & economic. *Time plan* needs **Allow unverified writes** |
| *EV charge current* (number, on the iHM device) | AC22 HR 21203 | Only with an **AC22 unit ID** set and **Allow unverified writes** (community register map) |
| `sungrow_ems.force_charge_start` / `force_charge_cancel` | iHM 8024–8026, or inverter 13050–13052 without an iHM, or 13100 | See below |
| *Force charge state* (sensor) | — | `idle`, `charging`, `target_reached`, `aborted`, with the session in the attributes |

Every write goes through one guarded path: an allowlist of registers, the model's documented support, range checks against live limits (Min SoC, the iHM's charge limit), no write when the value is already set, a per-register cooldown, a daily write budget per register (EEPROM wear) and a read-back to confirm the value. Writes are refused while that device is not answering polls.

**Forced charge to a target SoC.** `force_charge_start` reads the current energy-management settings from the device, stores them, switches to Forced mode at the given power (default: the iHM's charge/discharge upper limit, 8149; the iHM holds the actual power to what the battery accepts), watches the battery SoC and puts the exact previous settings back when the target is reached, on the time limit (option, default 240 min), on `force_charge_cancel`, and when Home Assistant stops. The session is saved before the first write, so after a crash or power cut the settings are restored on the next start. If someone changes the mode in the app during the charge, the integration stops and does not fight it. With `method: reserve` the Backup reserve is raised to the target instead: the inverter charges and holds that level itself, and the reserve is put back afterwards.

- The default method is `ihm_compulsory` with an iHomeManager and `inverter_compulsory` without one. `inverter_compulsory` is refused when an iHomeManager is configured, because the iHM runs the inverter.
- Without an iHomeManager the default power is the inverter's battery converter rated power (register 5628). If the inverter reports 0 there (the SH10RS does), give `power_kw`.
- A forced charge does not start while the iHM is in VPP mode, or in a mode with no documented code (the app's AI mode or Time plan), unless **Allow unverified writes** is on. Switch to Self-consumption in the app first.

## Key metrics

A selection of the entities (some are disabled by default). With an iHomeManager there are 212 (152 without one), plus 2 with PVOutput, 3 with Free-energy window, 8 with Electricity pricing, 5 with Overnight load planner, and 2 to 5 with control on. The full list is in [docs/ENTITIES_MAP.md](docs/ENTITIES_MAP.md). Home Assistant shows each entity with its device name in front, e.g. *SH10RS Daily PV generation* or *iHM Battery SoC*. Entity IDs keep the `sungrow_ems_inverter_` / `sungrow_ems_ihomemanager_` prefixes whatever the devices are called.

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
| Time until fully charged / discharged | `…inverter_time_until_fully_charged`, `…inverter_time_until_fully_discharged` | text, e.g. `7h 27m` (minutes in the `minutes` attribute) | Calculated |
| Battery power (charging / discharging split) | `…inverter_battery_charging_power`, `…inverter_battery_discharging_power` | W | Calculated |
| Battery charge / discharge today | `…inverter_daily_battery_charge`, `…inverter_daily_battery_discharge` | kWh | Inverter |
| Battery health, temperature, voltage | `…inverter_battery_health`, `…inverter_battery_temperature`, `…inverter_battery_voltage` | %, °C, V | Inverter |
| Consumption today | `sensor.sungrow_ems_inverter_daily_consumption` | kWh | Calculated |
| Self-sufficiency today | `…inverter_self_sufficient`, `…inverter_self_sufficient_percentage` | kWh, % | Calculated |
| Where today's PV went (battery / home / grid) | `…inverter_battery_charged_from_pv_percentage`, `…inverter_daily_consumption_from_pv_percentage`, `…inverter_daily_export_to_grid_percentage` | % | Calculated |
| EV charger power, status and cumulative energy | `…ihomemanager_ev_charger_power`, `…ihomemanager_ev_charger_status`, `…ihomemanager_total_ev_charge_energy` | W, text, kWh | iHM / Calculated |
| System status (decoded power flow) | `sensor.sungrow_ems_inverter_system_status` | text | Calculated |
| Inverter state and temperature | `…inverter_running_state`, `…inverter_temperature` | text, °C | Inverter |
| Grid voltage and frequency | `…ihomemanager_grid_voltage_a`, `…ihomemanager_grid_frequency` | V, Hz | iHM |
| Off-grid, inverter fault, EV charger fault | `binary_sensor.sungrow_ems_inverter_off_grid_backup_mode`, `…inverter_inverter_fault`, `…ihomemanager_ev_charger_fault` | on/off | Calculated |
| Connection (on = being polled) | `binary_sensor.sungrow_ems_inverter_connection`, `…ihomemanager_connection` | on/off | Diagnostic |
| Last successful poll, with counters (disabled by default) | `…inverter_last_successful_poll`, `…ihomemanager_last_successful_poll` | timestamp | Diagnostic |

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/ihm1.png" alt="Sungrow EMS - IHM">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/inverter1.png" alt="Sungrow EMS - Inverter">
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

Sungrow EMS bundles nine self-contained Lovelace cards with no external dependencies (no ApexCharts or separate HACS frontend install required). They register automatically on startup with a visual editor and entity auto-detection:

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
| **Sungrow EMS: Overnight Planner** | `custom:sungrow-ems-planner-card` | Compact summary of predicted overnight load, required SoC, exportable battery surplus, and estimated sunrise SoC |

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
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/card4.png" alt="Sungrow EMS - Overnight Planner">
</p>

## Features

- **100 % local Modbus TCP.** Talks directly to your Sungrow inverter (WiNet-S / LAN) and optional iHomeManager with fast 10 s polling, independent per-device coordinators, sentinel filtering and resilient reconnects.
- **Ready-made energy & battery tracking (no YAML).** Spike-filtered grid meters for the Energy dashboard, daily consumption, self-sufficiency, PV split percentages, battery status, usable energy, and time-to-full / time-to-empty estimates.
- **Built-in dashboard cards.** Nine zero-dependency Lovelace cards (Live Power Flow, Energy Distribution, Daily Overview, Solar Distribution, Self Sufficiency, Energy Analysis, Energy Bar Chart, Electricity Cost, and Overnight Planner) with visual editors and auto-detection.
- **Optional battery & overnight load planner.** Learns hourly household consumption (excluding EV charging), optionally reads external solar forecast entities (e.g. Solcast PV Forecast) with local self-calibration, and calculates required overnight SoC, exportable battery surplus, and estimated sunrise SoC.
- **Optional electricity pricing & FiT.** Local time-of-use import tariffs, feed-in tariffs, capped free/peak windows, daily supply charge, net cost today/yesterday, and cumulative cost/credit statistics in Home Assistant's currency.
- **Optional free-energy window tracker.** Track grid import inside a daily free-energy or capped off-peak window with *Free energy active*, *Used* and *Remaining* entities.
- **Opt-in control (advanced).** Off by default. Guarded writes for Backup reserve, iHM energy management mode, EV charger mode, AC22 charge current, and forced charge to a target SoC with automatic restore.
- **Optional PVOutput.org upload & blueprints.** Live or daily uploads to PVOutput.org, plus ready-to-import alert blueprints for battery SoC, grid outage and EV charger faults.

## Tested hardware

See **[docs/TESTED_HARDWARE.md](docs/TESTED_HARDWARE.md)** for tested inverters, batteries, iHomeManager firmware and community model notes.

## Requirements

| Device | Port | Unit (slave) ID | Notes |
|---|---|---|---|
| Sungrow hybrid inverter (WiNet-S / WiNet-S2 or LAN) | **502** | **1** | Modbus TCP must be enabled on the dongle |
| iHomeManager | **503** (or 502 / 504) | **247** | Fixed by the iHM protocol; one TCP connection per port |

- **Inverter:** Modbus TCP must be enabled on the WiNet-S / WiNet-S2 (or LAN) interface.
- **iHomeManager (optional):** Modbus TCP must be enabled on the iHM during local commissioning (by your installer or via local access). The iHM listens on ports **502, 503 and 504** and allows **only one TCP connection per port**. If another tool (SunGather, another integration) already uses 503, pick 502 or 504.
- A fixed IP (DHCP reservation) for both devices is strongly recommended.
- Home Assistant **2026.10 or newer**.

## Installation

### Marketplace or HACS (custom repository)

Sungrow EMS is added as a custom repository.

**Home Assistant 2026.11 or newer (Marketplace, built in):**
1. Go to **Settings → Marketplace**, open the menu (⋮) and choose **Add from link** / **Custom repositories**.
2. Add `https://github.com/Maximo101/sungrow_ems` with category **Integration**.
3. Find **Sungrow EMS** in the Marketplace and download it.
4. Restart Home Assistant.

**Home Assistant 2026.10 (HACS):**
1. Open **HACS**, open the menu (⋮) and choose **Custom repositories**.
2. Add `https://github.com/Maximo101/sungrow_ems` with category **Integration**.
3. Find **Sungrow EMS** in HACS and download it.
4. Restart Home Assistant.

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/marketplace.png" alt="Home Assistant">
</p>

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
| Enable PVOutput | off | See [PVOutput.org upload](#pvoutputorg-upload-optional) |

**Give both devices a fixed IP address (a DHCP reservation in your router).**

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
| Spike filter: largest jump | 50 kWh | 1–1000. Grid Import/Export Safe ignore bigger single steps; the daily import/export meters skip bigger single steps too |
| Spike filter: largest daily total | 200 kWh | 10–2000. A daily import or export at or above this counts as 0 in Daily consumption and the PV split |
| Spike filter: readings to re-baseline | 3 | 2–30 consistent readings needed to accept a new baseline |
| Enable free-energy window tracker | off | Track grid import inside a daily free-energy or capped off-peak window (start, end, optional daily kWh cap) |
| Enable electricity pricing & cost tracker | off | Configure import tariffs (supply charge, default/shoulder, peak, off-peak, capped special/free) and feed-in tariffs in Home Assistant's currency |
| Enable battery & overnight load planner | off | Learn hourly house load (excluding EV charging), optionally link external solar forecast entities with local self-calibration, and calculate required overnight SoC, exportable battery surplus and estimated sunrise SoC |
| Enable control (advanced) | off | See [Control](#control-opt-in-advanced). Turning it on opens a second page with the three settings below |
| Allow unverified writes | off | AC22 charge current and the EV charger's Time plan |
| AC22 unit ID behind the WiNet-S | 0 (off) | 0–247, from the WiNet-S web device list |
| Forced charge time limit | 240 min | 10–720 min |
| Enable PVOutput | off | See [PVOutput.org upload](#pvoutputorg-upload-optional) |

Saving changed options reloads the integration. Turning optional features off cleans up their entities while keeping your saved settings for next time.

## PVOutput.org upload (optional)

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/pvoutput.png" alt="PVOutput.org Example of Live data">
</p>
<a href="https://pvoutput.org/">PVOutput</a> is a free online platform for sharing, tracking, and comparing solar photovoltaic (PV) system generation and energy consumption data.

Off by default. Turn on **Enable PVOutput** during setup or in **Configure**, then follow the steps:

1. **Account:** API key (with write access) and system ID from *pvoutput.org → Settings → API Settings*, account type (*Free* or *Donation*) and upload mode. They are checked against PVOutput before you continue.
2. **Live status** (default): uploads every 5, 10 or 15 minutes on the clock (or *Auto*, following the Status Interval of your PVOutput system). Sends **power** (v2 + v4, recommended) or **energy** (v1 + v3), plus temperature (v5) and grid voltage (v6). In energy mode you can send v1 as the lifetime PV counter instead of today's total (PVOutput then works out the day itself). **Daily output** instead sends one summary a day (generation, consumption, export, peak power) at the time you choose; consumption and export need an iHomeManager.
3. **Values** (live status only): each parameter is *Auto* (the integration's own source), another source, or *Do not send*. Daily output always uses the sources above.

| Parameter | Auto source |
|---|---|
| v1 / v2 | Daily PV generation / PV DC power |
| v3 / v4 | Daily consumption (needs an iHM) / iHM load power (inverter load power without an iHM) |
| v5 | Inverter temperature (left out at exactly 0 °C, inverter asleep) |
| v6 | iHM grid voltage A, else inverter phase A voltage (left out below 90 V) |
| v7–v12 (donation) | Any Home Assistant entity you pick; empty by default |
| b1–b5 (donation) | Battery power (+ charging), SoC (inverter, else iHM), usable battery size, lifetime charge, lifetime discharge |

- **PVOutput last upload** and **PVOutput donation status** sensors show what happened; they are removed again if you turn PVOutput off.
- The `sungrow_ems.pvoutput_push_now` action sends one upload straight away, to test the setup.
- A rate limit pauses uploads until PVOutput allows them again. If a donation lapses, uploads carry on with the standard values only.
- PVOutput is the only part of the integration that talks to the internet. It only reads values that were already polled and never touches the devices.

https://pvoutput.org/help/index.html

## Entities

Two devices are created: the inverter, named after its model as read over Modbus (for example **SH10RS**, or **Inverter** if the model code is unknown), and **iHM** for the iHomeManager. Renaming them in Home Assistant is fine; entity IDs do not change.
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
- **Time until fully charged / fully discharged** divide the energy still to go by the battery power averaged over two minutes. "Fully discharged" means the point where discharging stops: the backup reserve on grid, Min SoC off grid. They are shown as hours and minutes (for example *7h 27m*); the `minutes` attribute has the number for automations and `finishes_at` the estimated clock time. Each shows *Unknown* while the battery is going the other way or is idle. Charging slows near 100 %, so the last part of a charge takes longer than the estimate.

The SoC scaling between Min SoC and Max SoC is how Sungrow hybrids are observed to behave; it is not stated in the protocol document. If your system behaves differently, please open an issue.

## Blueprints

Three automation blueprints are in [`blueprints/automation/sungrow_ems/`](blueprints/automation/sungrow_ems). They are not installed with the integration: import the ones you want.

| Blueprint | What it does | Import |
|---|---|---|
| Battery SoC alert | Notifies when the SoC stays below or above a level. One automation per level. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fbattery_soc_alert.yaml) |
| Grid outage and restore alert | Notifies when the system goes off grid and when the grid is back. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fgrid_outage_alert.yaml) |
| EV charger fault alert | Notifies when the EV charger reports a fault, with the fault code. | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMaximo101%2Fsungrow_ems%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsungrow_ems%2Fev_charger_fault_alert.yaml) |

Or go to **Settings → Automations & scenes → Blueprints → Import blueprint** and paste the file's GitHub address. Each blueprint asks for the entity to watch and the notify action to call (for example `notify.mobile_app_my_phone`), and can run extra actions of your own.

## Known limitations

- **Inverter total battery charge (13041)** returns an invalid high word on the SH10RS and is rejected; use *Total battery charge cumulative* (integrated from battery power) instead.
- **Inverter meter registers** (meter power 5601–5607, PV export 13005/13006, load and export power 13008/13010, direct consumption 13017/13018, self-consumption 13029, import 13036–13038, export 13045–13047) need a meter wired to the inverter. They read 0 when the iHM does the metering, so they're disabled by default when an iHM is configured. Use the iHM meter sensors.
- **Settings sensors update slowly**, not every poll: inverter settings (Min/Max SoC, backup reserve, limits) every 5 minutes, iHomeManager settings (EMS mode, EV charger mode) once a minute.
- **WiNet-S caching (suspected):** the inverter sometimes repeats identical values for about 2 minutes while polls still succeed. The poll status sensors expose `seconds_since_value_change` to help confirm this.
- **EV charger power (iHM 8594)** isn't in the current iHM protocol document and is marked unverified.
- **iHM 8049 / 8050** (charger enable / grid draw) read "Disable" in nearly every charger mode tested (8049 read "Enable" once); their meaning on current firmware is still unclear.
- The iHM export-limit registers (8028 / 8031) are a separate Modbus limitation layer and don't reflect the export limit set in the iSolarCloud app. Their sensors are disabled by default.
- **Grid state (13030)** is a reserved register in the current inverter protocol and reads "Not reported" on current firmware; it is disabled by default. Use *Off-grid (backup) mode* instead.
- Three-phase telemetry has been tested live on an **SH20T** (see [Tested hardware](docs/TESTED_HARDWARE.md)); other three-phase models (SHxxRT, other SHxxT sizes) and opt-in write controls on three-phase hardware are not yet fully verified. The model profile skips registers they don't have (for example MPPT 4 on an SH20T) and enables the inverter phase B/C sensors once when a three-phase inverter is detected.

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

## Development

```bash
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
```

**Register snapshot and mock server.** `scripts/dump_registers.py` reads every documented register block of the inverter, iHM (and optionally the battery and AC22 units behind the WiNet-S) and writes a JSON + CSV snapshot. `tests/mock_modbus_server.py` serves such a snapshot over Modbus TCP, keeps written settings and simulates the battery (SoC, power, forced charge, emergency charge below the reserve), so the integration can be developed with the hardware disconnected:

```bash
python3 scripts/dump_registers.py --inverter <winet-ip> --ihm <ihm-ip> --redact
python3 tests/mock_modbus_server.py snapshots/snapshot_SH10RS_<time>.json --speed 10
```

Snapshots contain the serial number and IP addresses unless `--redact` is used; don't commit them.

## Documentation

- **[Tested hardware](docs/TESTED_HARDWARE.md)** — verified hardware, firmware and model notes.
- **[Entities and register map](docs/ENTITIES_MAP.md)** — every entity, the register behind it and its formula.
- **[Architecture](docs/ARCHITECTURE.md)** — how the integration works, including the write-safety design.
- **[Write candidates](docs/WRITE_CANDIDATES.md)** — audit of further write registers considered after 0.2.0.

## Credits

Thanks to:

- **[sungrow-solarcloud-haos-integration](https://github.com/Cyber40014/sungrow-solarcloud-haos-integration)**, for the inspiration to run both the Sungrow iHomeManager and hybrid inverter locally over Modbus only.
- **[SunGather](https://github.com/bohdan-s/SunGather)**, whose community register map was cross-checked for registers not covered by Sungrow's documents (those are flagged as unverified in `registers.py`).
- **Sungrow**, for publishing the *Communication Protocol of Residential and Small Industrial Hybrid Inverter* (V1.1.17) and the *iHM Communication Protocol* (V1.0.2), which every register here is cross-referenced against.
- The **[pymodbus](https://github.com/pymodbus-dev/pymodbus)** project.

## Disclaimer

This is an independent community project. It is **not affiliated with, endorsed by or supported by Sungrow**. "Sungrow", "iSolarCloud", "iHomeManager" and "WiNet" are trademarks of their respective owners.
