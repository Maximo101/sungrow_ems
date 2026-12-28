# Tested hardware

Sungrow EMS has been tested live on Home Assistant **2026.12.3** against the following reference hardware:

| Component | Model / firmware | Connection |
|---|---|---|
| Hybrid inverter (single-phase) | SH10RS (10 kW), WiNet-S | Modbus TCP 502, unit ID 1 |
| Hybrid inverter (three-phase) | SH20T (20 kW, `PEARL-H_B000.V000.P073`), WiNet-S2 (`WINET-SV300.001.03.P035` / `P036`) | Modbus TCP 502, unit ID 1 |
| Battery | Sungrow SBR series (`SBRBCU-S_22011.01.30`) | via inverter (and optional unit IDs 2 & 3) |
| Gateway | iHomeManager (`SV930.001.00.P014` and `SV930.001.00.P023`) | Modbus TCP 503, unit ID 247 |
| EV charger | Sungrow AC22E-01 (`LE-01.1E1.001.101.50`) | via iHomeManager, and direct Modbus/TLS 516, unit ID 248 |

The automated test suite runs against a simulated inverter and iHomeManager, plus a real Modbus TCP mock server seeded from a register snapshot.

## Verified control writes

Every opt-in write target in `profiles.WRITE_TARGETS` is either documented in Sungrow's official Modbus protocol specifications or verified live on hardware below. Unverified writes (direct AC22E-01 `HR 21203`/`21211`/`21212` and export limitation `iHM 8028`/`8031` / inverter `13087`/`13088`) are not exposed; their read-only sensors remain available.

| Control | Hardware & firmware | Register & value written | Observed effect |
|---|---|---|---|
| **EV charger mode** (`select.sungrow_ems_ihomemanager_ev_charger_mode`) | SH20T (`PEARL-H_B000.V000.P073`) + iHomeManager (`SV930.001.00.P023`) + AC22E-01 (`LE-01.1E1.001.101.50`) | iHM HR `8048`: `0xA6` (*ECO & economic charging*), `0xA7` (*Time plan*) | Read-back confirmed immediately. Writing `0xA6` switches the charger to *ECO & economic charging* in iSolarCloud and limits charging to PV surplus. Writing `0xA7` switches back to *Time plan* in iSolarCloud and **restores the saved Time plan schedule**, which triggers normally on the next scheduled window (confirmed daily in live automations). `0xA4` (*Fast charging*) and `0xA5` (*ECO & fast charging*) were also read directly from `HR 8048` on `P014` / `P023` when selected in iSolarCloud. |
| **Energy management mode** (`select.sungrow_ems_ihomemanager_energy_management_mode`) | SH20T (`PEARL-H_B000.V000.P073`) + iHomeManager (`SV930.001.00.P023`) | iHM HR `8024`: `1` (*Self-consumption*), `5` (*Forced mode / Compulsory*) | Read-back confirmed immediately and reflected in iSolarCloud. |
| **Forced charge** (`sungrow_ems.force_charge_start` / `force_charge_cancel`) | SH20T (`PEARL-H_B000.V000.P073`) + iHomeManager (`SV930.001.00.P023`) + SBR (`SBRBCU-S_22011.01.30`) | iHM HR `8026 = 15.0 kW`, `8025 = 0xAA`, `8024 = 5` | Charged battery from 87.1 % to 100.0 % SoC, transitioned `force_charge_state` to `target_reached`, and cleanly restored `8024 = 1` (*Self-consumption*), `8025 = 0xAA`, `8026 = 0.0 kW` in reverse order. |
| **Forced discharge & live power adjustment** (`sungrow_ems.force_discharge_start` / `force_discharge_cancel` / `force_charge_set_power`) | SH20T (`PEARL-H_B000.V000.P073`) + iHomeManager (`SV930.001.00.P023`) + SBR (`SBRBCU-S_22011.01.30`) | iHM HR `8026` (kW), `8025 = 0xBB`, `8024 = 5` | Discharged battery down to target SoC (verified 100 % → 98 % and 90.1 % → 64.0 % with dynamic mid-session `8026` power adjustments via `force_charge_set_power`), transitioned to `target_reached`, and cleanly restored `8024 = 1`, `8025 = 0xAA`, `8026 = 0.0 kW` in reverse order. |

## Other Sungrow models

Other SH-series hybrid inverters that implement Sungrow's *Communication Protocol of Residential and Small Industrial Hybrid Inverter* (V1.1.x) should work, because the register map follows the documented protocol and model profiles (`profiles.py`) handle phase counts, MPPT counts and model-specific register support.

The iHomeManager and AC22E-01 EV charger are both optional and independent. Without an iHomeManager you still get every inverter sensor (and direct AC22E-01 EV charger telemetry if enabled), while iHM grid-meter totals and iHM-based derived sensors are omitted.

**Reports from other models and firmware versions are very welcome** — please open an issue with your inverter model, firmware versions and a diagnostics download.
