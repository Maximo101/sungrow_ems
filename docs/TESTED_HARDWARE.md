# Tested hardware

Sungrow EMS has been tested live on Home Assistant **2026.12.3** against the following reference hardware:

| Component | Model / firmware | Connection |
|---|---|---|
| Hybrid inverter (single-phase) | SH10RS (10 kW), WiNet-S | Modbus TCP 502, unit ID 1 |
| Hybrid inverter (three-phase) | SH20T (20 kW, `PEARL-H_B000.V000.P073`), WiNet-S2 (`WINET-SV300.001.03.P035` / `P036`) | Modbus TCP 502, unit ID 1 |
| Battery | Sungrow SBR series (`SBRBCU-S_22011.01.30`) | via inverter |
| Gateway | iHomeManager (`SV930.001.00.P014` and `SV930.001.00.P023`) | Modbus TCP 503, unit ID 247 |
| EV charger | Sungrow AC22E-01 (`LE-01.1E1.001.101.50`) | via iHomeManager, and direct Modbus/TLS 516, unit ID 248 |

The automated test suite runs against a simulated inverter and iHomeManager, plus a real Modbus TCP mock server seeded from a register snapshot.

## Other Sungrow models

Other SH-series hybrid inverters that implement Sungrow's *Communication Protocol of Residential and Small Industrial Hybrid Inverter* (V1.1.x) should work, because the register map follows the documented protocol and model profiles (`profiles.py`) handle phase counts, MPPT counts and model-specific register support.

The iHomeManager and AC22E-01 EV charger are both optional and independent. Without an iHomeManager you still get every inverter sensor (and direct AC22E-01 EV charger telemetry if enabled), while iHM grid-meter totals and iHM-based derived sensors are omitted.

**Reports from other models and firmware versions are very welcome** — please open an issue with your inverter model, firmware versions and a diagnostics download.
