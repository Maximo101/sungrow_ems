# Write candidates after 0.2.0

Audit of further write registers, checked against *Hybrid Inverter Protocol V1.1.17* ([INV] Table 4, §3) and *iHM Protocol V1.0.2* ([IHM] Table 4, §3). Already allowlisted in 0.2.0: inverter 13100, 13050–13052 (no iHM only), iHM 8024–8026, 8048, AC22 21203.

Behind an iHomeManager the iHM owns the inverter (13050 reads 3, External EMS). Inverter EMS and charge registers must not be written then: the iHM equivalents are the ones to use. Inverter **settings** (SoC limits, reserve, power caps) are still the inverter's own.

**Rating:** value is what it would add to a typical home system with an iHM; risk covers wear, lock-out and the chance of a wrong effect. Every candidate would go through `SafeWriter` and need its own row in `tests/test_write_safety.py`.

## Candidates

| # | Candidate | Register(s) | Type · scale · range | Value | Risk | SHxxRS | SH20T | Recommendation |
|---|---|---|---|---|---|---|---|---|
| 1 | **Forced discharge** | iHM 8025 = 0xBB with 8024 = 5, 8026 kW · inverter 13051 = 0xBB (no iHM) | U16 code; 8026 U32 ×0.1 kW, 0…8149 | High (export at peak price, VPP-style) | Medium: drains to Min SoC, export capped by the feed-in limit | Documented | Documented | **Implemented (v0.2.6).** Reuses `ForceChargeManager` session/restore machinery (`force_discharge_start` / `force_discharge_cancel`) with a hard floor of `max(Min SoC, Backup reserve)`, mutual exclusion with forced charge, and shared `force_charge_state` sensor (`discharging` state + `direction` attribute). `0xBB` added to `ihm_charge_command` and `inverter_charge_command` only through that path |
| 2 | **Export limit / zero export** | iHM 8028 On/Off, 8031 ratio · inverter 13087, 13088 | 8028 U16 0xAA/0x55 (PDF says 1/0; firmware uses 0x55); 8031 **S16** ×0.1 %, 0–1000; 13087 U16 0xAA/0x55; 13088 U16 ×0.1 % | High (negative feed-in prices) | **High:** 8031 = 0 with 8028 On cuts export to 0 | Via iHM | Via iHM | **Implemented (Unreleased).** Exposed as *Export limitation* select (`Disabled` / `Enabled (limit)` / `Zero export`), *Export limit ratio* number (`0–100 %`), and `sungrow_ems.set_export_limit` action. Refuses enabling while ratio is 0 % unless `Zero export` is chosen explicitly; `SafeWriter` blocks inverter 13087/13088 behind an iHM |
| 3 | **Max charge / discharge power** | inverter 33047, 33048 | U16 ×0.01 kW | Medium (slow grid charging, battery care) | Low–medium: EEPROM; interplay with iHM 8151/8153 unknown | Documented | Documented | Add with a low daily budget (≤ 12) after checking that the iHM respects it. Bounds: 0…BDC rated power (5628) |
| 4 | **PV power limitation** | inverter 13018 | U16 0xAA limit / 0x55 allow | Medium (curtail PV at negative prices) | Low | **Not supported** | **SH-T only** | Add for SH-T only (`profiles.py` write gate by family). Test what "limit" means (to load? to zero?) before exposing |
| 5 | **Min / Max SoC** | inverter 13059, 13058 | U16 ×0.1 %; Min 0–50, Max 50–100 | Medium (battery care, seasonal) | Medium: EEPROM; usable-energy maths and the reserve depend on them | Documented | Documented | Add with cross-checks: Min ≤ reserve ≤ Max, and a daily budget of a few writes |
| 6 | **Forced-charging schedule** | inverter 33208–33219 (use **Table 4** numbering; Table 9 is shifted by one row) | U16 each: enable 0xAA/0x55, days 0/1, h/m, target SoC % | Medium (a fixed cheap-tariff charge window could live in HA) | Medium: 12 registers; may be ignored while the iHM runs External EMS; can clash with the app's time plan | Documented | Documented | Readback implemented (v0.2.1). Write only after a test shows it acts behind the iHM |
| 7 | **Active power limit** (AC port) | iHM 8051/8052 · inverter 13089/13090 | 0xAA/0x55; U16 ×0.1 %, 0–1000 | Low–medium | Medium: 0 % stops output | Documented | Documented | Later, same guard as #2 |
| 8 | **AC22 phase mode (1P/3P)** | AC22 HR 21204 (community map), IR 21225 / 21270 (actual) | U16 code | Medium on SH20T (PV-surplus charging from 1.4 kW) | Medium: unverified; the iHM may override it | n/a | Useful | Read-only `ac22_phase_mode` (`IR 21225`) works in v0.2.7. **Not writable via HR 21204:** live test on AC22E-01 `LE-01.1E1.001.101.50` read back `19456` (`0x4C00`) instead of phase mode; removed from allowlist |
| 9 | **AC22 enable / start-stop** | AC22 HR 21211, 21212 | U16 code (community map) | Medium | Medium: unverified; iHM interaction | — | — | **Implemented (v0.2.8).** Exposed as *EV start mode* (`21211`) and *EV start on plug-in* (`21212`) selects on direct AC22E-01 (gated behind *Allow unverified writes*). **Note:** when paired with an iHomeManager (`Start with EMS`), the iHM manages the charger and direct AC22E-01 writes are ignored/dropped; use iHM `8048` instead |
| 10 | **iHM charger enable / grid draw** | iHM 8049, 8050 | U16 0xAA/0x55; 8050 only in Eco mode | Unknown | Medium | Read "Disable" in nearly every mode (8049 read "Enable" once) | — | Hold: meaning unclear on SV930.001.00.P014. Test one write with the app open |
| 11 | **Load control (DO relay)** | inverter 13001–13016, 33274 | U16 codes, times, W | Low here | Low | **13001 not supported on SH3.0-10RS** | Supported | SH-T only, if a relay load is wired |
| 12 | **Forced start-up at low SoC** | inverter 13017 | U16 0xAA | Low (night standby after a blackout) | Low | Documented | Documented | Optional button, write-only command |
| 13 | **External EMS / VPP** | iHM 8024 = 4 + heartbeat 8033 · inverter 13050 = 3/4 + 13080 | U16; heartbeat 0–1000 s | High (full local dispatch) | **High:** needs a heartbeat loop; falls back to self-consumption when HA stops | — | — | Not now. Would need its own heartbeat task and design |
| — | Grid charge enable/disable | none in V1.1.17 | — | — | — | — | — | **No documented register.** Grid charging is done with Compulsory mode (0.2.0) or the forced-charging schedule (#6) |
| — | Start/stop, off-grid option | inverter 13000, 13075 · iHM 8047 | — | — | Lock-out / loses backup | — | — | **Do not add.** |

## SHxxRS vs SH20T differences that matter for writes and readback

| Area | SH10RS (0xD1B) | SH20T (0xE26) | Impact |
|---|---|---|---|
| Rated power / BDC | 10 kW | 20 kW | 13052 (W) and iHM 8026 bounds come from live 5628 / 8149, not constants. If the ratio base is the rated power (iHM 8145), a **ratio** export limit (8031) doubles in kW for the same %: re-check any stored ratio after the swap |
| Phases | 1 (5002 = 0, iHM 8554 = 0) | 3 (5002 = 1; iHM 8554 may remain 0 on P023) | Inverter phase B/C sensors enabled once by the profile; PVOutput `v6` falls back to inverter phase A when iHM voltage > 300 V |
| MPPT | 4 | 3 | `inv_mppt4` (5115/5116) skipped by the profile |
| 13018 PV power limitation | not supported | supported | Candidate #4 is SH-T only |
| 13001 DO configuration | not supported | supported | Candidate #11 is SH-T only |
| 13039 battery capacity | supported | not listed | Not published on SH-T; capacity from iHM 8147 or inverter 5639 |
| 13021 / 13022 battery current / power | S16 (RS remark) | 13021 S16, 13022 unsigned magnitude (confirmed on `P073`) | `5214` / `5631` work natively and stay primary |
| 13200–13207 channel 2 meter | not supported | supported | Readback candidate |
| 13250–13294 firmware strings | "not supported" (the reference SH10RS answers anyway) | supported | Readback implemented (v0.2.1) |
| 33208–33219 forced-charging schedule | supported | supported | Same registers on both |

## Before any of these on the new inverter

1. Take a `scripts/dump_registers.py --redact` snapshot before and after any inverter change. Diff the snapshots for 13050–13100, 33042–33219 and the refused ranges.
2. Keep control off for the first days on a new inverter; check `unsupported_spans` and `invalid_streak` in diagnostics.
3. Repeat the Backup reserve hardware tests (raise, hold, restore, reserve above the SoC) on the new inverter before relying on `method: reserve`.
