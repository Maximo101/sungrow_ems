# Control (opt-in, advanced)

> [!CAUTION]
> Writes change settings on your inverter and iHomeManager, and the iSolarCloud app shows the new values. Register behaviour differs across models and regional firmware. Turn control on only if you accept that, and keep the app at hand to put things back.

Control is **off by default**. To enable it:

**Settings → Devices & services → Sungrow EMS → Configure → Enable control (advanced)**

## Writable settings

Only these settings can be written, and only within their documented ranges:

| Entity / action | Register | Notes |
|---|---|---|
| *Backup reserve* (number), action `sungrow_ems.set_backup_reserve` | inverter HR 13100 | Min SoC … 100 %. On grid, a battery below the reserve is charged up to it |
| *Energy management mode* (select, iHM) | iHM HR 8024 | Self-consumption (1) or Forced mode (5, *Compulsory*). The app's AI mode and Time plan have no documented code: they show as *unknown* with the raw code |
| *EV charger mode* (select, iHM) | iHM HR 8048 | Fast charging (`0xA4`), ECO & fast charging (`0xA5`), ECO & economic charging (`0xA6`), Time plan (`0xA7`). Live-verified on iHM `P023` + AC22E-01; see [Tested hardware](TESTED_HARDWARE.md) |
| `sungrow_ems.force_charge_start` / `force_charge_cancel` | iHM 8024–8026, or inverter 13050–13052 without an iHM, or 13100 | See below |
| `sungrow_ems.force_discharge_start` / `force_discharge_cancel` | iHM 8024–8026 (`0xBB`), or inverter 13050–13052 (`0xBB`) without an iHM | Discharges down to a target SoC (at least `max(Min SoC, Backup reserve)`) and restores afterwards |
| `sungrow_ems.force_charge_set_power` | iHM 8026, or inverter 13052 without an iHM | Adjusts charge or discharge power mid-session without cancelling or changing what gets restored |
| *Force charge state* (sensor) | — | `idle`, `charging`, `discharging`, `target_reached`, `aborted`, with the session (`direction`, `method`, `target_soc`, …) in the attributes |

Every write goes through one guarded path: an allowlist of registers, the model's documented support, range checks against live limits (Min SoC, the iHM's charge/discharge limit), no write when the value is already set, a per-register cooldown, a daily write budget per register (EEPROM wear) and a read-back to confirm the value. Writes are refused while that device is not answering polls.

## Forced charge / discharge to a target SoC

`force_charge_start` and `force_discharge_start` read the current energy-management settings from the device, store them, switch to Forced mode at the given power (default: the iHM's charge/discharge upper limit, 8149; the iHM holds the actual power to what the battery accepts), watch the battery SoC and put the exact previous settings back when the target is reached, on the time limit (option, default 240 min), on cancel (`force_charge_cancel` / `force_discharge_cancel`), and when Home Assistant stops. The session is saved before the first write, so after a crash or power cut the settings are restored on the next start. If someone changes the mode in the app during the session, the integration stops and does not fight it. Forced discharge refuses any target below the higher of Min SoC and Backup reserve, and only one forced charge or discharge can run at a time. With `method: reserve` (forced charge only) the Backup reserve is raised to the target instead: the inverter charges and holds that level itself, and the reserve is put back afterwards.

- The default method is `ihm_compulsory` with an iHomeManager and `inverter_compulsory` without one. `inverter_compulsory` is refused when an iHomeManager is configured, because the iHM runs the inverter.
- Without an iHomeManager the default power is the inverter's battery converter rated power (register 5628). If the inverter reports 0 there (the SH10RS does), give `power_kw`.
- A forced charge or discharge does not start while the iHM is in VPP mode, or in a mode with no documented code (the app's AI mode or Time plan). Switch to Self-consumption in the app first.

## Using controls in Developer Tools, Automations & Blueprints

Device controls (*Backup reserve*, *Energy management mode*, and *EV charger mode*) appear under **Configuration** on the inverter and iHM device pages.

Forced charge and forced discharge are intentionally exposed as **Home Assistant Actions** rather than raw switches so every run has a target SoC, a timeout, and automatic restore. You can run them manually under **Developer Tools → Actions** or call the exact same actions in any **Automation** or **Blueprint** (for example, calling `sungrow_ems.force_charge_start` during a cheap/free-energy window, or `sungrow_ems.force_discharge_start` during a peak feed-in window — see the [Blueprints](../README.md#blueprints)).

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/charge.png" alt="Running Sungrow EMS actions in Home Assistant Developer Tools">
</p>

### Available `sungrow_ems` actions

| Action | Requires Control | What it does |
|---|---|---|
| `sungrow_ems.force_charge_start` | Yes | Starts a guarded forced charge up to `target_soc` (optional `power_kw`, `timeout_minutes`, `method`) and restores previous settings when done |
| `sungrow_ems.force_charge_cancel` | Yes | Stops an active forced charge (or discharge) and restores previous settings |
| `sungrow_ems.force_charge_set_power` | Yes | Adjusts the charge or discharge power setpoint (`power_kw`, iHM 8026 or inverter 13052) while a Compulsory forced session is running, without cancelling or altering what gets restored afterwards |
| `sungrow_ems.force_discharge_start` | Yes | Starts a guarded forced discharge down to `target_soc` (at least `max(Min SoC, Backup reserve)`; optional `power_kw`, `timeout_minutes`, `method`) and restores previous settings when done |
| `sungrow_ems.force_discharge_cancel` | Yes | Stops an active forced discharge and restores previous settings (leaves a running forced charge untouched) |
| `sungrow_ems.set_backup_reserve` | Yes | Sets Backup reserve SoC (`percent`, from Min SoC to 100 %) |
| `sungrow_ems.planner_reset_profile` | No (read-only) | Clears the Overnight Planner's learned hourly load profile (and optionally the solar forecast self-calibration ratio) |
| `sungrow_ems.pvoutput_push_now` | No (read-only) | Sends one immediate PVOutput.org upload when PVOutput is enabled |

## Built-in safety guardrails

- **Read-only by default:** Control is off until enabled in options, and control entities are removed when turned off.
- **Strict allowlist & model gate:** Only documented holding registers in `WRITE_TARGETS` can ever be written (FC06/FC16 only — no coils or mask writes), checked against the detected inverter model profile. Behind an iHomeManager, inverter EMS registers (`13050–13052`) are always refused.
- **Live bounds & discharge floor:** Values are checked against live hardware limits (`Min SoC`, `Max SoC`, iHM power limit `8149`). Forced discharge refuses any target below `max(Min SoC, Backup reserve)` and blocks concurrent charge/discharge sessions.
- **Wear & health protection:** Skips unchanged values, enforces per-register cooldowns and rolling 24-hour write budgets (EEPROM wear protection), refuses writes while a device is unhealthy, and verifies every write with double read-back.
- **Crash-safe automatic restore:** Forced charge/discharge sessions are persisted to disk before the first write and restored in reverse order (`EMS mode` first) on target reached, timeout, cancel, Home Assistant stop, or restart after a power cut. Sessions refuse to start in VPP mode (`8024 = 4`) and stand down without fighting if changed externally in iSolarCloud.

See [Tested hardware](TESTED_HARDWARE.md) for live hardware write verification records, and [Architecture](ARCHITECTURE.md) for the full write-path design.
