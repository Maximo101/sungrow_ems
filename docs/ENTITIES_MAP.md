# Sungrow EMS — entity and register map (v0.3.0)

Every entity the integration creates, with the register (or formula) behind it. Updated for **v0.3.0** (v0.3.0 reliability & concurrency hardening pass; EV-excluded per-phase backup house energy sensors `backup_phase_{a,b,c}_house_energy`, optional **Battery** / **Battery 2** stack devices sharing the inverter WiNet-S socket on `IR 10741–10749`, V1.1.17 Channel 2 meter `IR 13200–13207`, per-phase backup energy & non-EV house load sensors, hysteresis-guarded *Battery full* / *Battery at reserve* binary sensors, *Current tariff period* enum, numeric duration battery time estimates, dynamic/negative electricity pricing, Planner Phase 2 remaining-today solar & reset action, 11 built-in Lovelace cards, and hardware-verified write safety).

Supersedes the v0.1.10 map. What changed in 0.2.0:
- **Daily consumption** is now the AC energy balance `PV + import − export − 13040 + 13026` (no efficiency factor). The v0.1.10 formula subtracted only PV charging (13012) and multiplied discharge by 0.85.
- **Self sufficient** = PV to home + battery discharge to home (no efficiency factor); battery energy counts as self-supplied whatever charged it.
- **Daily battery charge from grid** never decreases within a local day (no 0.1 kWh flicker).
- Option `discharge_efficiency` removed (config entry migration 1.3 → 1.4).
- **Control entities** (opt-in, off by default): Backup reserve, Energy management mode, EV charger mode, Force charge state. See *Control entities* below.
- **Model profiles** (`profiles.py`): on a three-phase model (for example the SH20T) the phase B/C sensors are enabled once, the MPPT 4 block is skipped on every model with fewer than 4 MPPTs, and 13039 is not published on the families that don't have it. See *Model profiles* below.
- No register sensors were added, removed or renamed: all register keys, entity IDs and defaults are the same as in v0.1.10.

## Counts

| Install | Entities (control off) | Enabled by default |
|---|---|---|
| Inverter + iHM + AC22E-01 | **272** (+2 with PVOutput = 274) | 132 |
| Inverter + iHM | **241** (+2 with PVOutput = 243) | 114 |
| Inverter + AC22E-01 | **212** (+2 with PVOutput = 214) | 96 |
| Inverter only | **181** (+2 with PVOutput = 183) | 78 |

241 = 185 register sensors (107 + 32 inverter, 34 + 12 iHM) + 2 *Last successful poll* + 47 derived sensors + 5 binary sensors + 2 *Connection*.
181 = 139 inverter register sensors + 1 poll + 36 derived (the 11 iHM-only ones are skipped) + 4 binary (no EV charger fault) + 1 connection.
Adding the optional **AC22E-01** EV charger device adds **+31** entities (**18** enabled by default): 25 register sensors (22 input + 3 holding), 4 binary sensors, 1 *Connection* binary sensor, and 1 *Last successful poll* sensor.
Adding optional **Battery** / **Battery 2** stack devices (`battery_unit > 0` / `battery_2_unit > 0`, sharing the inverter WiNet-S socket) adds **+9** entities per enabled stack (**8** enabled by default): 7 register sensors (`IR 10741–10749`), 1 *Connection* binary sensor, and 1 *Last successful poll* sensor (disabled by default).

With **Enable free-energy window tracker** on, add 3 read-only entities on the iHM device (inverter device without an iHM): *Free energy active* (`binary_sensor`), *Free energy used* (`sensor`, kWh daily total), and *Free energy remaining* (`sensor`, kWh). Turning it off removes them from the registry again.

With **Enable electricity pricing & cost tracker** on, add 9 read-only sensors on the iHM device (inverter device without an iHM): *Current electricity price*, *Current feed-in tariff*, *Current tariff period*, *Daily import cost*, *Daily export credit*, *Daily net cost*, *Yesterday net cost*, *Total electricity cost* and *Total export credit*. Turning it off removes them from the registry again.

With **Enable battery & overnight load planner** on, add 5 read-only sensors on the iHM device (inverter device without an iHM): *Predicted overnight load*, *Required overnight SoC*, *Exportable battery surplus*, *Exportable surplus SoC* and *Estimated sunrise SoC*. Turning it off removes them from the registry again.

With **Enable control** on, add: *Backup reserve* (number) and *Force charge state* (sensor); with an iHM also *Energy management mode* and *EV charger mode* (selects). That is +2 without an iHM, or +4 with an iHM. Turning control off removes them from the registry again.

## Conventions

- **Unique ID**: `{config_entry.entry_id}_{key}_ems` (`entity.make_unique_id`). Never change a key: history is keyed on it.
- **Entity ID** (new installs): `{platform}.sungrow_ems_inverter_{slug(name)}`, `{platform}.sungrow_ems_ihomemanager_{slug(name)}`, `{platform}.sungrow_ems_ev_charger_{slug(name)}`, `{platform}.sungrow_ems_battery_{slug(name)}`, or `{platform}.sungrow_ems_battery_2_{slug(name)}` (`entity.default_entity_id`, platforms sensor / binary_sensor / number / select). Existing installs keep whatever is in the entity registry.
- **Name**: the tables give the entity name. Home Assistant shows `<device name> <entity name>`, e.g. *SH10RS Daily PV generation*, *iHM Battery SoC*, *AC22E-01 Charging power* (`_attr_has_entity_name = True`). The inverter device is named after its model (IR 5000), falling back to "Inverter" until the model is read or if the code is unknown. On an SH20T the inverter's names start with "SH20T".
- **Register**: `IR` = input register (FC04), `HR` = holding register (FC03). Holding registers in these tables are **read only**; the few that can be written with control on are listed under *Control entities*. The address is the **documented 1-based** address from the PDF; `registers.to_wire()` subtracts 1 on the wire. 32-bit values are **low word first**. `×n` is the scale factor applied to the raw value.
- **Unit**: the unit Home Assistant shows. iHM power registers are sent in kW and published in **W** (value × 1000, `Kind.IHM_POWER`). Rated/limit values on the iHM (`Kind.IHM_POWER_RATING`) are native W with a suggested display unit of kW, so they show as kW.
- **Default**: on = enabled by default. `·diag` = entity category diagnostic. "off (iHM) / on (no iHM)" = meter-dependent register (`sensor_types.METER_DEPENDENT_KEYS`, marked ⓜ), switched off by `sensor.py` only when an iHM is configured. Phase B/C sensors (`profiles.THREE_PHASE_KEYS`) are off by default on a single-phase model. On a three-phase model a new install creates them enabled, and an existing install enables them once (`three_phase_entities_enabled`).
- **Source**: *INV V1.1.17* = Communication Protocol of Residential and Small Industrial Hybrid Inverter V1.1.17 (2026-09-30), SH8.0-10RS series. *iHM V1.0.2* = iHM Communication Protocol V1.0.2 (2026-01-21). *Community ⚠* = `verified=False` in `registers.py` (not in either PDF, or not reliable on the SH10RS).
- **Invalid readings**: sentinels (U16 0xFFFF, S16 0x7FFF, U32 0xFFFFFFFF, S32 0x7FFFFFFF, empty UTF-8) and values outside `valid_min`/`valid_max` are never published. The coordinator keeps the last good value and drops the key after `failure_threshold` invalid polls in a row. Keys in the model profile's `unsupported_keys` are never published.

## Read plan (blocks)

Generated from `registers.BLOCKS`. Every register belongs to exactly one block (checked at import by `validate_map()`); no block exceeds `MAX_BLOCK_WORDS` = 60. Blocks may span undocumented gaps; if the device rejects a gap, `modbus.py` splits the block and remembers the split. Blocks in the model profile's `skip_blocks` are never read (SH20T: `inv_mppt4`).

| Block | Device | Table | Span | Words | Refresh | Registers |
|---|---|---|---|---|---|---|
| `inv_identity` | inverter | FC04 input | 4952–5002 | 51 | 3600 s | 7 |
| `inv_ac_dc` | inverter | FC04 input | 5003–5036 | 34 | every poll | 16 |
| `inv_mppt4` | inverter | FC04 input | 5115–5116 | 2 | every poll | 2 |
| `inv_battery_power` | inverter | FC04 input | 5214–5242 | 29 | every poll | 2 |
| `inv_meter_bms` | inverter | FC04 input | 5601–5639 | 39 | every poll | 11 |
| `inv_backup` | inverter | FC04 input | 5720–5734 | 15 | every poll | 11 |
| `inv_system` | inverter | FC04 input | 13000–13047 | 48 | every poll | 34 |
| `inv_faults` | inverter | FC04 input | 13050–13079 | 30 | every poll | 15 |
| `inv_ch2_meter` | inverter | FC04 input | 13200–13207 | 8 | every poll | 4 (SH-T / SH-RT / SH-CX) |
| `inv_fw_inverter` | inverter | FC04 input | 13250–13264 | 15 | 3600 s | 1 |
| `inv_fw_comm` | inverter | FC04 input | 13265–13279 | 15 | 3600 s | 1 |
| `inv_fw_battery` | inverter | FC04 input | 13280–13294 | 15 | 3600 s | 1 |
| `inv_fw_sub_1` | inverter | FC04 input | 13295–13309 | 15 | 3600 s | 1 |
| `inv_fw_sub_2` | inverter | FC04 input | 13310–13324 | 15 | 3600 s | 1 |
| `inv_hold_pv_limit` | inverter | FC03 holding | 13018 | 1 | 300 s | 1 (SH-T only) |
| `inv_hold_ems` | inverter | FC03 holding | 13050–13100 | 51 | 300 s | 14 |
| `inv_hold_feed_in_wide` | inverter | FC03 holding | 31222 | 1 | 300 s | 1 |
| `inv_hold_battery_limits` | inverter | FC03 holding | 33042–33048 | 7 | 300 s | 3 |
| `inv_hold_power_wide` | inverter | FC03 holding | 33148 | 1 | 300 s | 1 |
| `inv_hold_forced_charge` | inverter | FC03 holding | 33208–33219 | 12 | 300 s | 12 |
| `ihm_identity` | ihm | FC04 input | 8000–8006 | 7 | 3600 s | 5 |
| `ihm_software` | ihm | FC04 input | 8318–8332 | 15 | 3600 s | 1 |
| `ihm_system` | ihm | FC04 input | 8145–8179 | 35 | every poll | 14 |
| `ihm_meter_charger` | ihm | FC04 input | 8552–8595 | 44 | every poll | 14 |
| `ihm_settings` | ihm | FC03 holding | 8024–8052 | 29 | 60 s | 12 |
| `ac22_info` | ac22 | FC04 input | 21224–21235 | 12 | 3600 s | 3 |
| `ac22_config` | ac22 | FC04 input | 21262–21273 | 12 | 60 s | 6 |
| `ac22_realtime` | ac22 | FC04 input | 21300–21322 | 23 | every poll | 13 |
| `ac22_settings` | ac22 | FC03 holding | 21203–21212 | 10 | 60 s | 3 |
| `bat_realtime` | battery | FC04 input | 10741–10749 | 9 | every poll | 7 (optional stack 1, shares inverter hub) |
| `bat2_realtime` | battery_2 | FC04 input | 10741–10749 | 9 | every poll | 7 (optional stack 2, shares inverter hub) |

"Every poll" = the coordinator's scan interval (default 10 s for all devices; AC22 follows `inverter_scan_interval`). Inverter settings are read every 300 s because protocol §1.2 rule 6 says read-write registers must not be read frequently through WiNet-S; after a verified write the value is pushed into the coordinator (`async_apply_write`) instead. Input 13050–13079 (fault words) and holding 13050–13100 (EMS settings) share addresses but are different tables; decoding keeps them apart.

## Register sensors

### Inverter — input registers, FC04 (107)

| Key | Entity ID | Name | Unit | Default | Register | Block (refresh) | Source |
|---|---|---|---|---|---|---|---|
| `mb_protocol_version` | `sensor.sungrow_ems_inverter_protocol_version` | Protocol version | — | off ·diag | IR 4952–4953 U32 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_arm_version` | `sensor.sungrow_ems_inverter_arm_firmware` | ARM firmware | — | off ·diag | IR 4954–4968 UTF8 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_dsp_version` | `sensor.sungrow_ems_inverter_dsp_firmware` | DSP firmware | — | off ·diag | IR 4969–4983 UTF8 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_serial_number` | `sensor.sungrow_ems_inverter_serial_number` | Serial number | — | off ·diag | IR 4990–4999 UTF8 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_device_type_code` | `sensor.sungrow_ems_inverter_model` | Model | — | on ·diag | IR 5000 U16 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_nominal_output_power` | `sensor.sungrow_ems_inverter_nominal_output_power` | Nominal output power | kW | off ·diag | IR 5001 U16 ×0.1 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_output_type` | `sensor.sungrow_ems_inverter_output_type` | Output type | — | off ·diag | IR 5002 U16 | `inv_identity` (3600 s) | INV V1.1.17 |
| `mb_daily_output_energy` | `sensor.sungrow_ems_inverter_daily_output_energy` | Daily output energy | kWh | on | IR 5003 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_total_output_energy` | `sensor.sungrow_ems_inverter_total_output_energy` | Total output energy | kWh | on | IR 5004–5005 U32 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_inverter_temperature` | `sensor.sungrow_ems_inverter_temperature` | Temperature | °C | on | IR 5008 S16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt1_voltage` | `sensor.sungrow_ems_inverter_mppt1_voltage` | MPPT1 voltage | V | on | IR 5011 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt1_current` | `sensor.sungrow_ems_inverter_mppt1_current` | MPPT1 current | A | on | IR 5012 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt2_voltage` | `sensor.sungrow_ems_inverter_mppt2_voltage` | MPPT2 voltage | V | on | IR 5013 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt2_current` | `sensor.sungrow_ems_inverter_mppt2_current` | MPPT2 current | A | on | IR 5014 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt3_voltage` | `sensor.sungrow_ems_inverter_mppt3_voltage` | MPPT3 voltage | V | on | IR 5015 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt3_current` | `sensor.sungrow_ems_inverter_mppt3_current` | MPPT3 current | A | on | IR 5016 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_total_dc_power` | `sensor.sungrow_ems_inverter_pv_dc_power` | PV DC power | W | on | IR 5017–5018 U32 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_phase_a_voltage` | `sensor.sungrow_ems_inverter_phase_a_voltage` | Phase A voltage | V | on | IR 5019 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_phase_b_voltage` | `sensor.sungrow_ems_inverter_phase_b_voltage` | Phase B voltage | V | off | IR 5020 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_phase_c_voltage` | `sensor.sungrow_ems_inverter_phase_c_voltage` | Phase C voltage | V | off | IR 5021 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_reactive_power` | `sensor.sungrow_ems_inverter_reactive_power` | Reactive power | var | on | IR 5033–5034 S32 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_power_factor` | `sensor.sungrow_ems_inverter_power_factor` | Power factor | — | off | IR 5035 S16 ×0.001 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_grid_frequency_low_res` | `sensor.sungrow_ems_inverter_grid_frequency_0_1_hz` | Grid frequency (0.1 Hz) | Hz | off | IR 5036 U16 ×0.1 | `inv_ac_dc` (every poll) | INV V1.1.17 |
| `mb_mppt4_voltage` | `sensor.sungrow_ems_inverter_mppt4_voltage` | MPPT4 voltage | V | on | IR 5115 U16 ×0.1 | `inv_mppt4` (every poll) | INV V1.1.17 |
| `mb_mppt4_current` | `sensor.sungrow_ems_inverter_mppt4_current` | MPPT4 current | A | on | IR 5116 U16 ×0.1 | `inv_mppt4` (every poll) | INV V1.1.17 |
| `mb_battery_power` | `sensor.sungrow_ems_inverter_battery_power` | Battery power | W | on | IR 5214–5215 S32 | `inv_battery_power` (every poll) | INV V1.1.17 |
| `mb_grid_frequency` | `sensor.sungrow_ems_inverter_grid_frequency` | Grid frequency | Hz | on | IR 5242 U16 ×0.01 | `inv_battery_power` (every poll) | INV V1.1.17 |
| `mb_meter_active_power` ⓜ | `sensor.sungrow_ems_inverter_meter_active_power` | Meter active power | W | off | IR 5601–5602 S32 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_meter_phase_a_active_power` ⓜ | `sensor.sungrow_ems_inverter_meter_phase_a_power` | Meter phase A power | W | off | IR 5603–5604 S32 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_meter_phase_b_active_power` ⓜ | `sensor.sungrow_ems_inverter_meter_phase_b_power` | Meter phase B power | W | off | IR 5605–5606 S32 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_meter_phase_c_active_power` ⓜ | `sensor.sungrow_ems_inverter_meter_phase_c_power` | Meter phase C power | W | off | IR 5607–5608 S32 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_export_limit_min` | `sensor.sungrow_ems_inverter_export_limit_minimum` | Export limit minimum | W | off ·diag | IR 5622 U16 ×10 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_export_limit_max` | `sensor.sungrow_ems_inverter_export_limit_maximum` | Export limit maximum | W | off ·diag | IR 5623 U16 ×10 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_bdc_rated_power` | `sensor.sungrow_ems_inverter_battery_converter_rated_power` | Battery converter rated power | W | off ·diag | IR 5628 U16 ×100 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_battery_current` | `sensor.sungrow_ems_inverter_battery_current` | Battery current | A | on | IR 5631 S16 ×0.1 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_bms_max_charge_current` | `sensor.sungrow_ems_inverter_bms_max_charge_current` | BMS max charge current | A | on ·diag | IR 5635 U16 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_bms_max_discharge_current` | `sensor.sungrow_ems_inverter_bms_max_discharge_current` | BMS max discharge current | A | on ·diag | IR 5636 U16 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_battery_capacity` | `sensor.sungrow_ems_inverter_battery_capacity_5639` | Battery capacity (5639) | kWh | on ·diag | IR 5639 U16 ×0.01 | `inv_meter_bms` (every poll) | INV V1.1.17 |
| `mb_backup_phase_a_current` | `sensor.sungrow_ems_inverter_backup_phase_a_current` | Backup phase A current | A | off | IR 5720 S16 ×0.1 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_b_current` | `sensor.sungrow_ems_inverter_backup_phase_b_current` | Backup phase B current | A | off | IR 5721 S16 ×0.1 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_c_current` | `sensor.sungrow_ems_inverter_backup_phase_c_current` | Backup phase C current | A | off | IR 5722 S16 ×0.1 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_a_power` | `sensor.sungrow_ems_inverter_backup_phase_a_power` | Backup phase A power | W | off | IR 5723 S16 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_b_power` | `sensor.sungrow_ems_inverter_backup_phase_b_power` | Backup phase B power | W | off | IR 5724 S16 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_c_power` | `sensor.sungrow_ems_inverter_backup_phase_c_power` | Backup phase C power | W | off | IR 5725 S16 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_total_power` | `sensor.sungrow_ems_inverter_backup_power` | Backup power | W | on | IR 5726–5727 S32 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_a_voltage` | `sensor.sungrow_ems_inverter_backup_phase_a_voltage` | Backup phase A voltage | V | off | IR 5731 U16 ×0.1 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_b_voltage` | `sensor.sungrow_ems_inverter_backup_phase_b_voltage` | Backup phase B voltage | V | off | IR 5732 U16 ×0.1 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_phase_c_voltage` | `sensor.sungrow_ems_inverter_backup_phase_c_voltage` | Backup phase C voltage | V | off | IR 5733 U16 ×0.1 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_backup_frequency` | `sensor.sungrow_ems_inverter_backup_frequency` | Backup frequency | Hz | off | IR 5734 U16 ×0.01 | `inv_backup` (every poll) | INV V1.1.17 |
| `mb_running_state` | `sensor.sungrow_ems_inverter_running_state` | Running state | — | on | IR 13000 U16 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_power_flow_status` | `sensor.sungrow_ems_inverter_power_flow_status` | Power flow status | — | on | IR 13001 U16 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_pv_generation` | `sensor.sungrow_ems_inverter_daily_pv_generation` | Daily PV generation | kWh | on | IR 13002 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_pv_generation` | `sensor.sungrow_ems_inverter_total_pv_generation` | Total PV generation | kWh | on | IR 13003–13004 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_export_from_pv` ⓜ | `sensor.sungrow_ems_inverter_daily_pv_export` | Daily PV export | kWh | off | IR 13005 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_export_from_pv` ⓜ | `sensor.sungrow_ems_inverter_total_pv_export` | Total PV export | kWh | off (iHM) / on (no iHM) | IR 13006–13007 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_load_power` ⓜ | `sensor.sungrow_ems_inverter_load_power` | Load power | W | off | IR 13008–13009 S32 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_export_power` ⓜ | `sensor.sungrow_ems_inverter_export_power` | Export power | W | off | IR 13010–13011 S32 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_battery_charge_from_pv` | `sensor.sungrow_ems_inverter_daily_battery_charge_from_pv` | Daily battery charge from PV | kWh | on | IR 13012 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_battery_charge_from_pv` | `sensor.sungrow_ems_inverter_total_battery_charge_from_pv` | Total battery charge from PV | kWh | on | IR 13013–13014 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_direct_consumption` ⓜ | `sensor.sungrow_ems_inverter_daily_direct_consumption` | Daily direct consumption | kWh | off (iHM) / on (no iHM) | IR 13017 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_direct_consumption` ⓜ | `sensor.sungrow_ems_inverter_total_direct_consumption` | Total direct consumption | kWh | off (iHM) / on (no iHM) | IR 13018–13019 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_voltage` | `sensor.sungrow_ems_inverter_battery_voltage` | Battery voltage | V | on | IR 13020 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_current_13021` | `sensor.sungrow_ems_inverter_battery_current_13021` | Battery current (13021) | A | on ·diag | IR 13021 S16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_power_13022` | `sensor.sungrow_ems_inverter_battery_power_13022` | Battery power (13022) | W | on ·diag | IR 13022 S16 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_soc` | `sensor.sungrow_ems_inverter_battery_soc` | Battery SoC | % | on | IR 13023 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_soh` | `sensor.sungrow_ems_inverter_battery_health` | Battery health | % | on | IR 13024 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_temperature` | `sensor.sungrow_ems_inverter_battery_temperature` | Battery temperature | °C | on | IR 13025 S16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_battery_discharge` | `sensor.sungrow_ems_inverter_daily_battery_discharge` | Daily battery discharge | kWh | on | IR 13026 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_battery_discharge` | `sensor.sungrow_ems_inverter_total_battery_discharge` | Total battery discharge | kWh | on | IR 13027–13028 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_self_consumption_today` ⓜ | `sensor.sungrow_ems_inverter_self_consumption_today` | Self-consumption today | % | off | IR 13029 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_grid_state` | `sensor.sungrow_ems_inverter_grid_state` | Grid state | — | off ·diag | IR 13030 U16 | `inv_system` (every poll) | Community ⚠ |
| `mb_phase_a_current` | `sensor.sungrow_ems_inverter_phase_a_current` | Phase A current | A | on | IR 13031 S16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_phase_b_current` | `sensor.sungrow_ems_inverter_phase_b_current` | Phase B current | A | off | IR 13032 S16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_phase_c_current` | `sensor.sungrow_ems_inverter_phase_c_current` | Phase C current | A | off | IR 13033 S16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_active_power` | `sensor.sungrow_ems_inverter_active_power` | Active power | W | on | IR 13034–13035 S32 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_import_energy` ⓜ | `sensor.sungrow_ems_inverter_daily_import_inverter` | Daily import (inverter) | kWh | off | IR 13036 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_import_energy` ⓜ | `sensor.sungrow_ems_inverter_total_import_inverter` | Total import (inverter) | kWh | off | IR 13037–13038 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_battery_capacity_13039` | `sensor.sungrow_ems_inverter_battery_capacity_13039` | Battery capacity (13039) | kWh | on ·diag | IR 13039 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_battery_charge` | `sensor.sungrow_ems_inverter_daily_battery_charge` | Daily battery charge | kWh | on | IR 13040 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_battery_charge` | `sensor.sungrow_ems_inverter_total_battery_charge` | Total battery charge | kWh | off | IR 13041–13042 U32 ×0.1 | `inv_system` (every poll) | Community ⚠ |
| `mb_drm_state` | `sensor.sungrow_ems_inverter_drm_state` | DRM state | — | off ·diag | IR 13043 U16 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_daily_export_energy` ⓜ | `sensor.sungrow_ems_inverter_daily_export_inverter` | Daily export (inverter) | kWh | off | IR 13045 U16 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_total_export_energy` ⓜ | `sensor.sungrow_ems_inverter_total_export_inverter` | Total export (inverter) | kWh | off | IR 13046–13047 U32 ×0.1 | `inv_system` (every poll) | INV V1.1.17 |
| `mb_inverter_alarm` | `sensor.sungrow_ems_inverter_inverter_alarm_code` | Inverter alarm code | — | off ·diag | IR 13050–13051 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_grid_side_fault` | `sensor.sungrow_ems_inverter_grid_side_fault_code` | Grid-side fault code | — | off ·diag | IR 13052–13053 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_system_fault_1` | `sensor.sungrow_ems_inverter_system_fault_1_code` | System fault 1 code | — | off ·diag | IR 13054–13055 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_system_fault_2` | `sensor.sungrow_ems_inverter_system_fault_2_code` | System fault 2 code | — | off ·diag | IR 13056–13057 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_dc_side_fault` | `sensor.sungrow_ems_inverter_dc_side_fault_code` | DC-side fault code | — | off ·diag | IR 13058–13059 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_permanent_fault` | `sensor.sungrow_ems_inverter_permanent_fault_code` | Permanent fault code | — | off ·diag | IR 13060–13061 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bdc_side_fault` | `sensor.sungrow_ems_inverter_battery_converter_fault_code` | Battery converter fault code | — | off ·diag | IR 13062–13063 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bdc_side_permanent_fault` | `sensor.sungrow_ems_inverter_battery_converter_permanent_fault_code` | Battery converter permanent fault code | — | off ·diag | IR 13064–13065 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_battery_fault` | `sensor.sungrow_ems_inverter_battery_fault_code` | Battery fault code | — | off ·diag | IR 13066–13067 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_battery_alarm` | `sensor.sungrow_ems_inverter_battery_alarm_code` | Battery alarm code | — | off ·diag | IR 13068–13069 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bms_alarm` | `sensor.sungrow_ems_inverter_bms_alarm_code` | BMS alarm code | — | off ·diag | IR 13070–13071 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bms_protection` | `sensor.sungrow_ems_inverter_bms_protection_code` | BMS protection code | — | off ·diag | IR 13072–13073 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bms_fault_1` | `sensor.sungrow_ems_inverter_bms_fault_1_code` | BMS fault 1 code | — | off ·diag | IR 13074–13075 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bms_fault_2` | `sensor.sungrow_ems_inverter_bms_fault_2_code` | BMS fault 2 code | — | off ·diag | IR 13076–13077 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_bms_alarm_2` | `sensor.sungrow_ems_inverter_bms_alarm_2_code` | BMS alarm 2 code | — | off ·diag | IR 13078–13079 U32 | `inv_faults` (every poll) | INV V1.1.17 |
| `mb_ch2_total_active_power` | `sensor.sungrow_ems_inverter_channel_2_meter_active_power` | Channel 2 meter active power | W | off | IR 13200–13201 S32 | `inv_ch2_meter` (every poll) | INV V1.1.17 (SH-T / SH-RT / SH-CX) |
| `mb_ch2_phase_a_power` | `sensor.sungrow_ems_inverter_channel_2_meter_phase_a_power` | Channel 2 meter phase A power | W | off | IR 13202–13203 S32 | `inv_ch2_meter` (every poll) | INV V1.1.17 (SH-T / SH-RT / SH-CX) |
| `mb_ch2_phase_b_power` | `sensor.sungrow_ems_inverter_channel_2_meter_phase_b_power` | Channel 2 meter phase B power | W | off | IR 13204–13205 S32 | `inv_ch2_meter` (every poll) | INV V1.1.17 (SH-T / SH-RT / SH-CX) |
| `mb_ch2_phase_c_power` | `sensor.sungrow_ems_inverter_channel_2_meter_phase_c_power` | Channel 2 meter phase C power | W | off | IR 13206–13207 S32 | `inv_ch2_meter` (every poll) | INV V1.1.17 (SH-T / SH-RT / SH-CX) |
| `mb_inverter_firmware` | `sensor.sungrow_ems_inverter_inverter_firmware` | Inverter firmware | — | off ·diag | IR 13250–13264 UTF8 | `inv_fw_inverter` (3600 s) | INV V1.1.17 |
| `mb_comm_module_firmware` | `sensor.sungrow_ems_inverter_communication_module_firmware` | Communication module firmware | — | off ·diag | IR 13265–13279 UTF8 | `inv_fw_comm` (3600 s) | INV V1.1.17 |
| `mb_battery_firmware` | `sensor.sungrow_ems_inverter_battery_firmware` | Battery firmware | — | off ·diag | IR 13280–13294 UTF8 | `inv_fw_battery` (3600 s) | INV V1.1.17 |
| `mb_firmware_sub_1` | `sensor.sungrow_ems_inverter_firmware_sub_version_1` | Firmware sub-version 1 | — | off ·diag | IR 13295–13309 UTF8 | `inv_fw_sub_1` (3600 s) | INV V1.1.17 |
| `mb_firmware_sub_2` | `sensor.sungrow_ems_inverter_firmware_sub_version_2` | Firmware sub-version 2 | — | off ·diag | IR 13310–13324 UTF8 | `inv_fw_sub_2` (3600 s) | INV V1.1.17 |

### Inverter — holding registers, FC03 (settings readback) (32)

| Key | Entity ID | Name | Unit | Default | Register | Block (refresh) | Source |
|---|---|---|---|---|---|---|---|
| `mb_pv_power_limitation` | `sensor.sungrow_ems_inverter_pv_power_limitation` | PV power limitation | — | off ·diag | HR 13018 U16 | `inv_hold_pv_limit` (300 s) | INV V1.1.17 (SH-T) |
| `mb_ems_mode` | `sensor.sungrow_ems_inverter_ems_mode_inverter` | EMS mode (inverter) | — | on ·diag | HR 13050 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_charge_discharge_command` | `sensor.sungrow_ems_inverter_charge_discharge_command_inverter` | Charge/discharge command (inverter) | — | off ·diag | HR 13051 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_charge_discharge_power` | `sensor.sungrow_ems_inverter_charge_discharge_power_inverter` | Charge/discharge power (inverter) | W | off ·diag | HR 13052 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_max_soc` | `sensor.sungrow_ems_inverter_max_soc` | Max SoC | % | on ·diag | HR 13058 U16 ×0.1 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_min_soc` | `sensor.sungrow_ems_inverter_min_soc` | Min SoC | % | on ·diag | HR 13059 U16 ×0.1 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_export_power_limit` | `sensor.sungrow_ems_inverter_export_power_limit` | Export power limit | W | off ·diag | HR 13074 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_off_grid_option` | `sensor.sungrow_ems_inverter_off_grid_option` | Off-grid option | — | on ·diag | HR 13075 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_ems_heartbeat` | `sensor.sungrow_ems_inverter_external_ems_heartbeat` | External EMS heartbeat | s | off ·diag | HR 13080 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_meter_comm_detection` | `sensor.sungrow_ems_inverter_meter_comm_detection` | Meter comm detection | — | off ·diag | HR 13086 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_export_power_limitation` | `sensor.sungrow_ems_inverter_export_power_limitation` | Export power limitation | — | off ·diag | HR 13087 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_feed_in_limitation_ratio` | `sensor.sungrow_ems_inverter_feed_in_limitation_ratio` | Feed-in limitation ratio | % | off ·diag | HR 13088 U16 ×0.1 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_active_power_limitation` | `sensor.sungrow_ems_inverter_active_power_limitation` | Active power limitation | — | off ·diag | HR 13089 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_active_power_limit_ratio` | `sensor.sungrow_ems_inverter_active_power_limit_ratio` | Active power limit ratio | % | off ·diag | HR 13090 U16 ×0.1 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_backup_reserve_soc` | `sensor.sungrow_ems_inverter_backup_reserve_soc` | Backup reserve SoC | % | on ·diag | HR 13100 U16 | `inv_hold_ems` (300 s) | INV V1.1.17 |
| `mb_feed_in_limitation_wide` | `sensor.sungrow_ems_inverter_feed_in_limitation_wide_range` | Feed-in limitation (wide range) | kW | off ·diag | HR 31222 U16 ×0.01 | `inv_hold_feed_in_wide` (300 s) | INV V1.1.17 |
| `mb_charge_cutoff_voltage` | `sensor.sungrow_ems_inverter_charge_cutoff_voltage` | Charge cutoff voltage | V | off ·diag | HR 33042 U16 ×0.1 | `inv_hold_battery_limits` (300 s) | INV V1.1.17 |
| `mb_max_charging_power` | `sensor.sungrow_ems_inverter_max_charging_power` | Max charging power | kW | on ·diag | HR 33047 U16 ×0.01 | `inv_hold_battery_limits` (300 s) | INV V1.1.17 |
| `mb_max_discharging_power` | `sensor.sungrow_ems_inverter_max_discharging_power` | Max discharging power | kW | on ·diag | HR 33048 U16 ×0.01 | `inv_hold_battery_limits` (300 s) | INV V1.1.17 |
| `mb_charge_discharge_power_wide` | `sensor.sungrow_ems_inverter_charge_discharge_power_wide_range` | Charge/discharge power (wide range) | kW | off ·diag | HR 33148 U16 ×0.01 | `inv_hold_power_wide` (300 s) | INV V1.1.17 |
| `mb_forced_charge_enable` | `sensor.sungrow_ems_inverter_forced_charge_schedule` | Forced charge schedule | — | on ·diag | HR 33208 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_days` | `sensor.sungrow_ems_inverter_forced_charge_days` | Forced charge days | — | on ·diag | HR 33209 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_1_start_hour` | `sensor.sungrow_ems_inverter_forced_charge_1_start_hour` | Forced charge 1 start hour | — | off ·diag | HR 33210 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_1_start_minute` | `sensor.sungrow_ems_inverter_forced_charge_1_start_minute` | Forced charge 1 start minute | — | off ·diag | HR 33211 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_1_end_hour` | `sensor.sungrow_ems_inverter_forced_charge_1_end_hour` | Forced charge 1 end hour | — | off ·diag | HR 33212 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_1_end_minute` | `sensor.sungrow_ems_inverter_forced_charge_1_end_minute` | Forced charge 1 end minute | — | off ·diag | HR 33213 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_1_target_soc` | `sensor.sungrow_ems_inverter_forced_charge_1_target_soc` | Forced charge 1 target SoC | % | off ·diag | HR 33214 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_2_start_hour` | `sensor.sungrow_ems_inverter_forced_charge_2_start_hour` | Forced charge 2 start hour | — | off ·diag | HR 33215 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_2_start_minute` | `sensor.sungrow_ems_inverter_forced_charge_2_start_minute` | Forced charge 2 start minute | — | off ·diag | HR 33216 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_2_end_hour` | `sensor.sungrow_ems_inverter_forced_charge_2_end_hour` | Forced charge 2 end hour | — | off ·diag | HR 33217 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_2_end_minute` | `sensor.sungrow_ems_inverter_forced_charge_2_end_minute` | Forced charge 2 end minute | — | off ·diag | HR 33218 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |
| `mb_forced_charge_2_target_soc` | `sensor.sungrow_ems_inverter_forced_charge_2_target_soc` | Forced charge 2 target SoC | % | off ·diag | HR 33219 U16 | `inv_hold_forced_charge` (300 s) | INV V1.1.17 Table 4 |

### iHomeManager — input registers, FC04 (34)

| Key | Entity ID | Name | Unit | Default | Register | Block (refresh) | Source |
|---|---|---|---|---|---|---|---|
| `ihm_device_type_code` | `sensor.sungrow_ems_ihomemanager_model` | Model | — | on ·diag | IR 8000 U16 | `ihm_identity` (3600 s) | iHM V1.0.2 |
| `ihm_protocol_number` | `sensor.sungrow_ems_ihomemanager_protocol_number` | Protocol number | — | off ·diag | IR 8001–8002 UTF8 | `ihm_identity` (3600 s) | iHM V1.0.2 |
| `ihm_protocol_version` | `sensor.sungrow_ems_ihomemanager_protocol_version` | Protocol version | — | off ·diag | IR 8003–8004 U32 | `ihm_identity` (3600 s) | iHM V1.0.2 |
| `ihm_connected_devices` | `sensor.sungrow_ems_ihomemanager_connected_devices` | Connected devices | — | on ·diag | IR 8005 U16 | `ihm_identity` (3600 s) | iHM V1.0.2 |
| `ihm_faulted_devices` | `sensor.sungrow_ems_ihomemanager_devices_in_fault` | Devices in fault | — | on ·diag | IR 8006 U16 | `ihm_identity` (3600 s) | iHM V1.0.2 |
| `ihm_software_version` | `sensor.sungrow_ems_ihomemanager_software_version` | Software version | — | on ·diag | IR 8318–8332 UTF8 | `ihm_software` (3600 s) | iHM V1.0.2 |
| `ihm_total_rated_active_power` | `sensor.sungrow_ems_ihomemanager_rated_active_power` | Rated active power | kW | on ·diag | IR 8145–8146 U32 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_total_rated_battery_capacity` | `sensor.sungrow_ems_ihomemanager_rated_battery_capacity` | Rated battery capacity | kWh | on ·diag | IR 8147–8148 U32 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_battery_power_limit` | `sensor.sungrow_ems_ihomemanager_battery_power_limit` | Battery power limit | kW | on ·diag | IR 8149–8150 U32 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_max_charge_power` | `sensor.sungrow_ems_ihomemanager_max_charge_power` | Max charge power | kW | on ·diag | IR 8151 U16 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_min_charge_power` | `sensor.sungrow_ems_ihomemanager_min_charge_power` | Min charge power | kW | off ·diag | IR 8152 U16 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_max_discharge_power` | `sensor.sungrow_ems_ihomemanager_max_discharge_power` | Max discharge power | kW | on ·diag | IR 8153 U16 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_min_discharge_power` | `sensor.sungrow_ems_ihomemanager_min_discharge_power` | Min discharge power | kW | off ·diag | IR 8154 U16 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_inverter_active_power` | `sensor.sungrow_ems_ihomemanager_inverter_active_power` | Inverter active power | W | on | IR 8155–8156 S32 ×0.01 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_grid_active_power` | `sensor.sungrow_ems_ihomemanager_grid_active_power` | Grid active power | W | on | IR 8157–8158 S32 ×0.01 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_total_load_power` | `sensor.sungrow_ems_ihomemanager_load_power` | Load power | W | on | IR 8159–8160 S32 ×0.01 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_battery_power` | `sensor.sungrow_ems_ihomemanager_battery_power` | Battery power | W | on | IR 8161–8162 S32 ×0.01 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_battery_soc` | `sensor.sungrow_ems_ihomemanager_battery_soc` | Battery SoC | % | on | IR 8163 U16 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_grid_import_energy` | `sensor.sungrow_ems_ihomemanager_grid_import_energy` | Grid import energy | kWh | on | IR 8176–8177 U32 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_grid_export_energy` | `sensor.sungrow_ems_ihomemanager_grid_export_energy` | Grid export energy | kWh | on | IR 8178–8179 U32 ×0.1 | `ihm_system` (every poll) | iHM V1.0.2 |
| `ihm_charger_status` | `sensor.sungrow_ems_ihomemanager_ev_charger_status` | EV charger status | — | on | IR 8552 U16 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_output_type` | `sensor.sungrow_ems_ihomemanager_meter_output_type` | Meter output type | — | off ·diag | IR 8554 U16 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_voltage_a` | `sensor.sungrow_ems_ihomemanager_grid_voltage_a` | Grid voltage A | V | on | IR 8555 U16 ×0.1 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_voltage_b` | `sensor.sungrow_ems_ihomemanager_grid_voltage_b` | Grid voltage B | V | off | IR 8556 U16 ×0.1 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_voltage_c` | `sensor.sungrow_ems_ihomemanager_grid_voltage_c` | Grid voltage C | V | off | IR 8557 U16 ×0.1 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_grid_frequency` | `sensor.sungrow_ems_ihomemanager_grid_frequency` | Grid frequency | Hz | on | IR 8558 U16 ×0.1 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_phase_a_power` | `sensor.sungrow_ems_ihomemanager_grid_phase_a_power` | Grid phase A power | W | off | IR 8559–8560 S32 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_phase_b_power` | `sensor.sungrow_ems_ihomemanager_grid_phase_b_power` | Grid phase B power | W | off | IR 8561–8562 S32 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_meter_phase_c_power` | `sensor.sungrow_ems_ihomemanager_grid_phase_c_power` | Grid phase C power | W | off | IR 8563–8564 S32 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_ch2_frequency` | `sensor.sungrow_ems_ihomemanager_channel_2_frequency` | Channel 2 frequency | Hz | off | IR 8568 U16 ×0.1 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_ch2_phase_a_power` | `sensor.sungrow_ems_ihomemanager_channel_2_phase_a_power` | Channel 2 phase A power | W | off | IR 8569–8570 S32 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_ch2_phase_b_power` | `sensor.sungrow_ems_ihomemanager_channel_2_phase_b_power` | Channel 2 phase B power | W | off | IR 8571–8572 S32 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_ch2_phase_c_power` | `sensor.sungrow_ems_ihomemanager_channel_2_phase_c_power` | Channel 2 phase C power | W | off | IR 8573–8574 S32 | `ihm_meter_charger` (every poll) | iHM V1.0.2 |
| `ihm_ev_charger_power` | `sensor.sungrow_ems_ihomemanager_ev_charger_power` | EV charger power | W | on | IR 8594–8595 U32 | `ihm_meter_charger` (every poll) | Community ⚠ |

### iHomeManager — holding registers, FC03 (settings readback) (12)

| Key | Entity ID | Name | Unit | Default | Register | Block (refresh) | Source |
|---|---|---|---|---|---|---|---|
| `ihm_ems_mode` | `sensor.sungrow_ems_ihomemanager_ems_mode` | EMS mode | — | on ·diag | HR 8024 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_charge_discharge_command` | `sensor.sungrow_ems_ihomemanager_charge_discharge_command` | Charge/discharge command | — | on ·diag | HR 8025 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_charge_discharge_power` | `sensor.sungrow_ems_ihomemanager_charge_discharge_power_setpoint` | Charge/discharge power setpoint | kW | on ·diag | HR 8026–8027 U32 ×0.1 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_feed_in_limitation` | `sensor.sungrow_ems_ihomemanager_feed_in_limitation` | Feed-in limitation | — | off ·diag | HR 8028 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_feed_in_limitation_ratio` | `sensor.sungrow_ems_ihomemanager_feed_in_limitation_ratio` | Feed-in limitation ratio | % | off ·diag | HR 8031 S16 ×0.1 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_vpp_heartbeat` | `sensor.sungrow_ems_ihomemanager_vpp_heartbeat` | VPP heartbeat | s | off ·diag | HR 8033 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_start_stop` | `sensor.sungrow_ems_ihomemanager_start_stop` | Start/stop | — | off ·diag | HR 8047 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_charger_mode` | `sensor.sungrow_ems_ihomemanager_ev_charger_mode` | EV charger mode | — | on ·diag | HR 8048 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_charger_enable` | `sensor.sungrow_ems_ihomemanager_ev_charger_enabled` | EV charger enabled | — | on ·diag | HR 8049 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_charger_grid_draw` | `sensor.sungrow_ems_ihomemanager_ev_charger_grid_draw` | EV charger grid draw | — | on ·diag | HR 8050 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_active_power_limitation` | `sensor.sungrow_ems_ihomemanager_active_power_limitation` | Active power limitation | — | off ·diag | HR 8051 U16 | `ihm_settings` (60 s) | iHM V1.0.2 |
| `ihm_active_power_limit_ratio` | `sensor.sungrow_ems_ihomemanager_active_power_limit_ratio` | Active power limit ratio | % | off ·diag | HR 8052 U16 ×0.1 | `ihm_settings` (60 s) | iHM V1.0.2 |

## Derived sensors (47, `derived.py`)

Computed by `DerivedEngine` on every update of either coordinator and at local midnight. The 11 marked **iHM only** (`requires_ihm=True`) are not created without an iHM. A derived sensor is unavailable when any input is missing; inputs are never treated as 0. All are enabled by default. Option names refer to `const.py` (`CONF_*`).

| Key | Entity ID | Unit | State class | Inputs (registers / engine values) | Formula |
|---|---|---|---|---|---|
| `grid_import_safe` (iHM only) | `sensor.sungrow_ems_ihomemanager_grid_import_safe` | kWh | total_increasing | 8176 | `SpikeFilter`: first reading > 1 kWh is the baseline; steps 0..`spike_max_jump` (50) accepted; small backward steps ignored; larger jumps rejected until `spike_rebaseline_count` (3) consistent readings re-baseline. Restored across restarts. Attributes: `raw_reading`, `pending_outliers`, `rejected_readings`, `rebaselines` |
| `grid_export_safe` (iHM only) | `sensor.sungrow_ems_ihomemanager_grid_export_safe` | kWh | total_increasing | 8178 | As above |
| `ev_charge_cumulative` (iHM only) | `sensor.sungrow_ems_ihomemanager_total_ev_charge_energy` | kWh | total_increasing | 8594 | `LeftRiemann` of EV charger power (`max(8594, 0)`); intervals > 300 s (`INTEGRATION_MAX_GAP_SECONDS`) are skipped. Restored across restarts |
| `daily_import` (iHM only) | `sensor.sungrow_ems_ihomemanager_daily_import` | kWh | total_increasing | `grid_import_safe` | `DailyMeter`: adds positive deltas, a decrease re-bases, a delta > `spike_max_jump` is skipped, resets at local midnight. Restored (value, `last_source`, `period`) |
| `daily_export` (iHM only) | `sensor.sungrow_ems_ihomemanager_daily_export` | kWh | total_increasing | `grid_export_safe` | As above |
| `active_import_power` (iHM only) | `sensor.sungrow_ems_ihomemanager_active_import_from_grid` | W | measurement | 8157 | 8157 × 1000 when > 0, else 0 |
| `active_export_power` (iHM only) | `sensor.sungrow_ems_ihomemanager_active_export_to_grid` | W | measurement | 8157 | −8157 × 1000 when < 0, else 0 |
| `battery_charging_power` | `sensor.sungrow_ems_inverter_battery_charging_power` | W | measurement | 5214 | −5214 when 5214 < 0, else 0 (5214: + discharge, − charge) |
| `battery_discharging_power` | `sensor.sungrow_ems_inverter_battery_discharging_power` | W | measurement | 5214 | max(5214, 0) |
| `battery_charge_cumulative` | `sensor.sungrow_ems_inverter_total_battery_charge_cumulative` | kWh | total_increasing | 5214 | `LeftRiemann` of charging power; intervals > 300 s (`INTEGRATION_MAX_GAP_SECONDS`) are skipped. Restored |
| `daily_battery_charge_total` | `sensor.sungrow_ems_inverter_daily_battery_charge_total` | kWh | total_increasing | `battery_charge_cumulative` | `DailyMeter` of the integral |
| `daily_battery_charge_from_grid` | `sensor.sungrow_ems_inverter_daily_battery_charge_from_grid` | kWh | total (last_reset = local midnight) | 13040 (fallback `daily_battery_charge_total`), 13012 | max(13040 − 13012, 0), **never lower than the day's highest value so far** (`DerivedEngine._grid_charge_max`, resets at local midnight) |
| `daily_consumption` (iHM only) | `sensor.sungrow_ems_inverter_daily_consumption` | kWh | total (last_reset = local midnight) | 13002, 13040 (fallback `daily_battery_charge_total`), 13026, `daily_import`, `daily_export` | **max(PV + import − export − 13040 + 13026, 0)**, no efficiency factor. Import/export ≥ `spike_max_daily` (200) count as 0. AC-side house load: validated within 1–2 % of the iHM load integral (19–20 Nov 2026); reads ~2–3 % below iSolarCloud *Load*, which counts discharge on the DC side |
| `daily_consumption_from_pv` | `sensor.sungrow_ems_inverter_daily_consumption_from_pv` | kWh | total (last_reset = local midnight) | 13002, 13012, `daily_export` (iHM) else 13005 | PV to home = PV − PV→battery − PV→grid. PV→battery = min(13012, PV); PV→grid = min(export, PV left after charging) |
| `self_sufficient` (iHM only) | `sensor.sungrow_ems_inverter_self_sufficient` | kWh | total (last_reset = local midnight) | as above + 13026, `daily_consumption` | **min(PV→home + max(13026 − battery export, 0), Daily consumption)**, battery export = max(export − PV→grid, 0). No efficiency factor. Energy bought for the home = import − grid-to-battery, so PV→home + battery→home + bought = Daily consumption |
| `self_sufficient_pct` (iHM only) | `sensor.sungrow_ems_inverter_self_sufficient_percentage` | % | measurement | `self_sufficient`, `daily_consumption` | Share of Daily consumption; with Purchased % always adds up to 100 (largest-remainder rounding, `_split_pct`). 0 when consumption is 0 |
| `purchased_pct` (iHM only) | `sensor.sungrow_ems_inverter_purchased_percentage` | % | measurement | as above | 100 − Self sufficient % |
| `daily_export_pct` | `sensor.sungrow_ems_inverter_daily_export_to_grid_percentage` | % | measurement | 13002, 13012, `daily_export` (iHM) else 13005 | PV split: share of PV to grid |
| `battery_charged_from_pv_pct` | `sensor.sungrow_ems_inverter_battery_charged_from_pv_percentage` | % | measurement | as above | PV split: share of PV to battery |
| `daily_consumption_from_pv_pct` | `sensor.sungrow_ems_inverter_daily_consumption_from_pv_percentage` | % | measurement | as above | PV split: share of PV to home. The three PV split percentages always add up to 100 |
| `battery_usable_energy` | `sensor.sungrow_ems_inverter_battery_usable_energy` | kWh | measurement (energy_storage) | SoC 13023 (fallback iHM 8163); SoH 13024; 13058, 13059, 13100; 13000; capacity | usable capacity = capacity × (13058 − 13059)/100 × (SoH/100 when 0 < SoH ≤ 100); usable = usable capacity × max(SoC − reserve, 0)/100, reserve = 13100 on grid, 0 (Min SoC) when 13000 = 0x1000 (off grid). Capacity = `battery_capacity` option if > 0, else 8147, 13039, 5639 (first in 0 < x ≤ 200 kWh); no fixed fallback. On an SH20T 13039 is not published, so capacity comes from 8147. Attributes: `usable_capacity_kwh`, `stored_energy_kwh`, `reserved_energy_kwh`, `energy_to_full_kwh`, `discharge_floor`, `min_soc`, `max_soc`, `backup_reserve_soc`, `soc_limits_known`, `battery_soh`, `soh_applied` |
| `battery_status` | `sensor.sungrow_ems_inverter_battery_status` | — | enum: Charging / Discharging / Idle | 13001 bits 1/2 (fallback sign of 5214, ±50 W idle band) | Power-flow bits decide; icon follows the state |
| `battery_time_to_full` | `sensor.sungrow_ems_inverter_time_until_fully_charged` | min (duration) | measurement | `battery_usable_energy` inputs, 5214 averaged over 120 s | energy to Max SoC ÷ average charge power, in minutes (Home Assistant formats as hours/minutes); unknown below 50 W or when not charging. Average is time-weighted (`PowerAverager`). Attributes: `formatted` ("Xh Ym"), `minutes`, `finishes_at`, `energy_to_full_kwh`, `average_power_w` (volatile attrs excluded from recorder) |
| `battery_time_to_empty` | `sensor.sungrow_ems_inverter_time_until_fully_discharged` | min (duration) | measurement | as above | usable energy ÷ average discharge power, in minutes. Attributes: `formatted`, `minutes`, `finishes_at`, `usable_energy_kwh`, `average_power_w`, `discharge_floor` (volatile attrs excluded from recorder) |
| `system_status` | `sensor.sungrow_ems_inverter_system_status` | — | — | 13001 | Bits 0–3 mapped to the YAML labels (`SYSTEM_STATUS_LABELS`), other combinations composed ("PV Generating / Load Active"); "Offline / Unavailable" when 13001 is missing (always available). Attributes: `code`, `core_code` and one flag per power-flow bit |
| `forced_charge_window_1` | `sensor.sungrow_ems_inverter_forced_charge_window_1` | — (diagnostic) | — | HR 33210–33214 | Formatted forced-charge slot 1 (`HH:MM–HH:MM → NN %`, or `Not set` when all zero) |
| `forced_charge_window_2` | `sensor.sungrow_ems_inverter_forced_charge_window_2` | — (diagnostic) | — | HR 33215–33219 | Formatted forced-charge slot 2 (`HH:MM–HH:MM → NN %`, or `Not set` when all zero) |
| `mppt1_power` | `sensor.sungrow_ems_inverter_mppt1_power` | W | measurement | IR 5011, 5012 | `round(V × I)` |
| `mppt2_power` | `sensor.sungrow_ems_inverter_mppt2_power` | W | measurement | IR 5013, 5014 | `round(V × I)` |
| `mppt3_power` | `sensor.sungrow_ems_inverter_mppt3_power` | W | measurement | IR 5015, 5016 | `round(V × I)` |
| `mppt4_power` | `sensor.sungrow_ems_inverter_mppt4_power` | W | measurement | IR 5115, 5116 | `round(V × I)` (disabled by default) |
| `phase_a_power` | `sensor.sungrow_ems_inverter_phase_a_power` | W | measurement | IR 5019, 13031 | `round(V × I)` |
| `phase_b_power` | `sensor.sungrow_ems_inverter_phase_b_power` | W | measurement | IR 5020, 13032 | `round(V × I)` (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `phase_c_power` | `sensor.sungrow_ems_inverter_phase_c_power` | W | measurement | IR 5021, 13033 | `round(V × I)` (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_a_house_power` | `sensor.sungrow_ems_inverter_backup_phase_a_house_power` | W | measurement | IR 5723, EV power (AC22 21308 else iHM 8594) | `max(round(5723 − EV / 3), 0)` when 3-phase EV (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_b_house_power` | `sensor.sungrow_ems_inverter_backup_phase_b_house_power` | W | measurement | IR 5724, EV power (AC22 21308 else iHM 8594) | `max(round(5724 − EV / 3), 0)` when 3-phase EV (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_c_house_power` | `sensor.sungrow_ems_inverter_backup_phase_c_house_power` | W | measurement | IR 5725, EV power (AC22 21308 else iHM 8594) | `max(round(5725 − EV / 3), 0)` when 3-phase EV (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_a_energy` | `sensor.sungrow_ems_inverter_backup_phase_a_energy` | kWh | total_increasing | IR 5723 | `LeftRiemann` of `max(5723, 0)`; intervals > 300 s skipped. Restored across restarts; compatible with HA Energy Dashboard (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_b_energy` | `sensor.sungrow_ems_inverter_backup_phase_b_energy` | kWh | total_increasing | IR 5724 | `LeftRiemann` of `max(5724, 0)` (as above; `THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_c_energy` | `sensor.sungrow_ems_inverter_backup_phase_c_energy` | kWh | total_increasing | IR 5725 | `LeftRiemann` of `max(5725, 0)` (as above; `THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_a_house_energy` | `sensor.sungrow_ems_inverter_backup_phase_a_house_energy` | kWh | total_increasing | IR 5723, EV power (AC22 21308 else iHM 8594) | `LeftRiemann` of `max(5723 − EV / 3, 0)` when 3-phase EV; intervals > 300 s skipped. Restored across restarts; avoids double-counting 3-phase EV in HA Energy Dashboard (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_b_house_energy` | `sensor.sungrow_ems_inverter_backup_phase_b_house_energy` | kWh | total_increasing | IR 5724, EV power (AC22 21308 else iHM 8594) | `LeftRiemann` of `max(5724 − EV / 3, 0)` (as above; `THREE_PHASE_KEYS`, disabled on 1-phase) |
| `backup_phase_c_house_energy` | `sensor.sungrow_ems_inverter_backup_phase_c_house_energy` | kWh | total_increasing | IR 5725, EV power (AC22 21308 else iHM 8594) | `LeftRiemann` of `max(5725 − EV / 3, 0)` (as above; `THREE_PHASE_KEYS`, disabled on 1-phase) |
| `daily_backup_phase_a_energy` | `sensor.sungrow_ems_inverter_daily_backup_phase_a_energy` | kWh | total_increasing | `backup_phase_a_energy` | `DailyMeter` of `backup_phase_a_energy`; resets at local midnight, restored (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `daily_backup_phase_b_energy` | `sensor.sungrow_ems_inverter_daily_backup_phase_b_energy` | kWh | total_increasing | `backup_phase_b_energy` | `DailyMeter` of `backup_phase_b_energy`; resets at local midnight, restored (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `daily_backup_phase_c_energy` | `sensor.sungrow_ems_inverter_daily_backup_phase_c_energy` | kWh | total_increasing | `backup_phase_c_energy` | `DailyMeter` of `backup_phase_c_energy`; resets at local midnight, restored (`THREE_PHASE_KEYS`, disabled on 1-phase) |
| `inverter_conversion_loss` | `sensor.sungrow_ems_inverter_inverter_conversion_loss` | W (diagnostic) | measurement | IR 5017, 5214, 13034 | `max(round(PV DC + Battery − AC output), 0)` |

## AC22E-01 EV charger (optional 3rd device, +31 entities when enabled)

Opt-in direct Modbus TCP over TLS 1.2 connection to a Sungrow AC22E-01 EV charger (default port `516`, unit `248`, standard MBAP framing). Creates a separate `AC22E-01` device (`sungrow_ems_ev_charger_*`) without altering any existing iHomeManager EV entities.

### Register sensors (25, `registers.py` / `sensor_types.py`)

| Key | Entity ID | Table / Addr (1-based) | Type / Scale | Unit | Default | Notes |
|---|---|---|---|---|---|---|
| `ac22_device_type_code` | `sensor.sungrow_ems_ev_charger_device_type` | IR 21224 | U16 | enum (diag) | off | `0x3F80` = AC22E-01 |
| `ac22_phase_mode` | `sensor.sungrow_ems_ev_charger_phase_mode` | IR 21225 | U16 | enum (diag) | on | `1` Single phase, `3` Three phase |
| `ac22_firmware_version` | `sensor.sungrow_ems_ev_charger_firmware_version` | IR 21226–21235 | UTF8 (10) | text (diag) | off | Also shown as device `sw_version` |
| `ac22_rated_voltage` | `sensor.sungrow_ems_ev_charger_rated_voltage` | IR 21262 | U16 | V (diag) | off | Nominal phase voltage |
| `ac22_max_charging_current` | `sensor.sungrow_ems_ev_charger_maximum_charging_current` | IR 21263 | U16 ×0.1 | A (diag) | on | Rated / max charging current |
| `ac22_offline_charging_current` | `sensor.sungrow_ems_ev_charger_offline_charging_current` | IR 21264 | U16 ×0.1 | A (diag) | on | Offline fallback current |
| `ac22_charger_enabled` | `sensor.sungrow_ems_ev_charger_charger_enabled_state` | IR 21268 | U16 | enum (diag) | off | Exposed as binary sensor below |
| `ac22_min_charging_power` | `sensor.sungrow_ems_ev_charger_minimum_charging_power` | IR 21272 | U16 | W (diag) | on | Minimum charging power |
| `ac22_max_charging_power` | `sensor.sungrow_ems_ev_charger_maximum_charging_power` | IR 21273 | U16 | W (diag) | on | Maximum charging power |
| `ac22_total_charged_energy` | `sensor.sungrow_ems_ev_charger_total_charged_energy` | IR 21300–21301 | U32 ×0.001 | kWh (`total_increasing`) | on | Native lifetime EV energy counter (drop-to-zero guarded); preferred by Energy Bar Chart & Energy Distribution |
| `ac22_phase_a_voltage` | `sensor.sungrow_ems_ev_charger_phase_a_voltage` | IR 21302 | U16 ×0.1 | V | off | Live Phase A output voltage |
| `ac22_phase_a_current` | `sensor.sungrow_ems_ev_charger_phase_a_current` | IR 21303 | U16 ×0.1 | A | off | Live Phase A output current |
| `ac22_phase_b_voltage` | `sensor.sungrow_ems_ev_charger_phase_b_voltage` | IR 21304 | U16 ×0.1 | V | off | Live Phase B output voltage |
| `ac22_phase_b_current` | `sensor.sungrow_ems_ev_charger_phase_b_current` | IR 21305 | U16 ×0.1 | A | off | Live Phase B output current |
| `ac22_phase_c_voltage` | `sensor.sungrow_ems_ev_charger_phase_c_voltage` | IR 21306 | U16 ×0.1 | V | off | Live Phase C output voltage |
| `ac22_phase_c_current` | `sensor.sungrow_ems_ev_charger_phase_c_current` | IR 21307 | U16 ×0.1 | A | off | Live Phase C output current |
| `ac22_charging_power` | `sensor.sungrow_ems_ev_charger_charging_power` | IR 21308–21309 | U32 | W | on | Live EV charging power; preferred by Live Power Flow & Energy Analysis |
| `ac22_session_energy` | `sensor.sungrow_ems_ev_charger_session_energy` | IR 21310–21311 | U32 ×0.001 | kWh (`total_increasing`) | on | Current / last session energy |
| `ac22_control_pilot_voltage` | `sensor.sungrow_ems_ev_charger_control_pilot_voltage` | IR 21312 | U16 ×0.01 | V (diag) | on | IEC 61851 Control Pilot voltage |
| `ac22_car_connected` | `sensor.sungrow_ems_ev_charger_car_connected_state` | IR 21314 | U16 | enum (diag) | off | Exposed as binary sensor below |
| `ac22_charging_status` | `sensor.sungrow_ems_ev_charger_charging_status` | IR 21317 | U16 | enum | on | Idle / Standby / Charging / Paused / Completed / Fault |
| `ac22_offered_charging_current` | `sensor.sungrow_ems_ev_charger_offered_charging_current` | IR 21322 | U16 ×0.1 | A | on | Offered pilot current limit |
| `ac22_charging_current_setpoint` | `sensor.sungrow_ems_ev_charger_charging_current_setpoint` | HR 21203 | U16 ×0.1 | A (diag) | on | Holding register setpoint readback |
| `ac22_start_mode` | `sensor.sungrow_ems_ev_charger_start_mode` | HR 21211 | U16 | enum (diag) | on | Stopped / Start with EMS / Start by swiping |
| `ac22_start_on_plug_in` | `sensor.sungrow_ems_ev_charger_start_charging_on_plug_in_state` | HR 21212 | U16 | enum (diag) | off | Exposed as binary sensor below |

### AC22E-01 binary sensors & diagnostics (+6)

| Key | Entity ID | Platform / Class | Default | Notes |
|---|---|---|---|---|
| `ac22_car_connected_bs` | `binary_sensor.sungrow_ems_ev_charger_car_connected` | binary_sensor (`plug`) | on | On when IR 21314 == 1 |
| `ac22_charging_bs` | `binary_sensor.sungrow_ems_ev_charger_charging` | binary_sensor (`battery_charging`) | on | On when IR 21317 == 3 (Charging) |
| `ac22_charger_enabled_bs` | `binary_sensor.sungrow_ems_ev_charger_charger_enabled` | binary_sensor (diag) | on | On when IR 21268 == 1 |
| `ac22_start_on_plug_in_bs` | `binary_sensor.sungrow_ems_ev_charger_start_charging_on_plug_in` | binary_sensor (diag) | on | On when HR 21212 == 1 |
| `ac22_connection` | `binary_sensor.sungrow_ems_ev_charger_connection` | binary_sensor (`connectivity`, diag) | on | Poll connectivity |
| `ac22_last_poll` | `sensor.sungrow_ems_ev_charger_last_successful_poll` | sensor (diag) | off | Timestamp of last good AC22 poll |

## Battery / Battery 2 stacks (optional devices, +9 entities per stack when enabled)

Opt-in per-stack telemetry for Sungrow SBR battery stacks behind the inverter's WiNet-S socket (`battery_unit` / `battery_2_unit`, typically unit IDs `2` and `3`; `0` = disabled). Both share the existing inverter Modbus hub and never open a second TCP connection.

### Register sensors (7 per stack, `registers.py` / `sensor_types.py`)

| Key (Stack 1 / Stack 2) | Entity ID (Stack 1; Stack 2 uses `sungrow_ems_battery_2_*`) | Table / Addr (1-based) | Type / Scale | Unit | Default | Notes |
|---|---|---|---|---|---|---|
| `bat_voltage` / `bat2_voltage` | `sensor.sungrow_ems_battery_voltage` | IR 10741 | U16 ×0.1 | V | on | Stack voltage |
| `bat_current` / `bat2_current` | `sensor.sungrow_ems_battery_current` | IR 10742 | S16 ×0.1 | A | on | Stack current |
| `bat_temperature` / `bat2_temperature` | `sensor.sungrow_ems_battery_temperature` | IR 10743 | S16 ×0.1 | °C | on | Stack temperature |
| `bat_soc` / `bat2_soc` | `sensor.sungrow_ems_battery_soc` | IR 10744 | U16 ×0.1 | % | on | Stack state of charge |
| `bat_soh` / `bat2_soh` | `sensor.sungrow_ems_battery_health` | IR 10745 | U16 ×1 | % | on | Stack state of health |
| `bat_total_charge` / `bat2_total_charge` | `sensor.sungrow_ems_battery_total_charge` | IR 10746–10747 | U32 ×0.1 | kWh (`total_increasing`) | on | Stack lifetime charge (drop-to-zero guarded) |
| `bat_total_discharge` / `bat2_total_discharge` | `sensor.sungrow_ems_battery_total_discharge` | IR 10748–10749 | U32 ×0.1 | kWh (`total_increasing`) | on | Stack lifetime discharge (drop-to-zero guarded) |

Each enabled stack also creates `binary_sensor.sungrow_ems_battery_connection` (`…_battery_2_connection`, on, diagnostic) and `sensor.sungrow_ems_battery_last_successful_poll` (`…_battery_2_last_successful_poll`, off, diagnostic).

## Binary sensors (7, +5 with AC22E-01, `binary_sensor.py`)

(See *AC22E-01 binary sensors & diagnostics* above for the 4 AC22 status binary sensors plus `ac22_connection`.)

| Key | Entity ID | Device class | Default | Inputs | On when |
|---|---|---|---|---|---|
| `off_grid` | `binary_sensor.sungrow_ems_inverter_off_grid_backup_mode` | — | on | 13000 | Running state is exactly 0x1000 (never a bitmask: `& 0x1000` also matches standby/fault states). Attributes: `running_state`, `running_state_code`, `backup_power` |
| `inverter_fault` | `binary_sensor.sungrow_ems_inverter_inverter_fault` | problem | on | IR 13052, 13054, 13056, 13058, 13060, 13062, 13064, 13066, 13072, 13074, 13076 | Any fault word ≠ 0. Attributes `faults` and `alarms` (13050, 13068, 13070, 13078) list the set bits by name (`FAULT_BITS`) |
| `battery_full` | `binary_sensor.sungrow_ems_inverter_battery_full` | — | on | 13023 (`mb_battery_soc`) | Reported SoC ≥ 99.5 % (clears ≤ 98.0 %, hysteresis prevents chatter) |
| `battery_at_reserve` | `binary_sensor.sungrow_ems_inverter_battery_at_reserve` | — | on | 13023, 13100, 13000 | Reported SoC ≤ active discharge floor + 0.5 % (clears ≥ floor + 2.5 %; floor is backup reserve on-grid or 0 % off-grid) |
| `ev_charger_fault` (iHM only) | `binary_sensor.sungrow_ems_ihomemanager_ev_charger_fault` | problem | on | 8552 | Charger status is not one of 1 Idle, 2 Standby, 3 Charging, 4 Paused by charger, 5 Paused by vehicle, 6 Charging completed (8, 9, 10 seen in the field) |
| `inverter_connection` | `binary_sensor.sungrow_ems_inverter_connection` | connectivity (diagnostic) | on | poll health | Off once the coordinator has failed `failure_threshold` polls in a row; attribute `last_error` only while off |
| `ihm_connection` (iHM only) | `binary_sensor.sungrow_ems_ihomemanager_connection` | connectivity (diagnostic) | on | poll health | As above |

## Integration diagnostics (2, +1 with AC22E-01, +2 with PVOutput)

| Key | Entity ID | Default | Notes |
|---|---|---|---|
| `inverter_last_poll` | `sensor.sungrow_ems_inverter_last_successful_poll` | off | Timestamp of the last good poll; attributes: `last_value_change`, `seconds_since_value_change`, `consecutive_failures`, `failure_threshold`, `last_error`, `stale_blocks`, `connected`, `last_poll_duration`, `last_poll_requests`, `requests_total`, `timeouts_total`, `reconnects_total` (the per-poll counters are excluded from the recorder) |
| `ihm_last_poll` | `sensor.sungrow_ems_ihomemanager_last_successful_poll` | off | As above |
| `ac22_last_poll` | `sensor.sungrow_ems_ev_charger_last_successful_poll` | off | As above (only when AC22E-01 is enabled) |
| `pvoutput_last_upload` | `sensor.sungrow_ems_inverter_pvoutput_last_upload` | on | Only while PVOutput is enabled; removed from the registry when it is turned off. Restored across restarts. Attributes describe the last attempt |
| `pvoutput_donation_status` | `sensor.sungrow_ems_inverter_pvoutput_donation_status` | on | "Active" / "Not active" from `X-Rate-Limit-Limit` (≥ 300 = donation), or PVOutput's own error text |

## Optional trackers (off by default)

Attached to the iHomeManager device when configured, otherwise the inverter device (`sungrow_ems_inverter_…`). All entities are read-only, purely local, and removed from the registry when the feature is disabled.

### Free-energy window tracker (+3, `free_energy.py`)

| Key | Entity ID (with iHM) | Platform | Unit / State class | Notes |
|---|---|---|---|---|
| `free_energy_active` | `binary_sensor.sungrow_ems_ihomemanager_free_energy_active` | binary_sensor | — | On while inside the configured local-time window and below the daily cap (if any) |
| `free_energy_used` | `sensor.sungrow_ems_ihomemanager_free_energy_used` | sensor (`RestoreSensor`) | kWh (`total`, midnight reset) | Grid import accumulated strictly inside today's window |
| `free_energy_remaining` | `sensor.sungrow_ems_ihomemanager_free_energy_remaining` | sensor | kWh (`measurement`) | Remaining kWh before the daily cap; unavailable when cap is 0 (unlimited) |

### Electricity pricing & cost tracker (+9, `pricing.py`)

Uses Home Assistant's configured currency (`hass.config.currency`).

| Key | Entity ID (with iHM) | Unit | State class | Notes |
|---|---|---|---|---|
| `current_electricity_price` | `sensor.sungrow_ems_ihomemanager_current_electricity_price` | `<currency>/kWh` | measurement | Live import price (Special/Free → Peak → Off-peak → Default/Shoulder); ready for HA Energy dashboard |
| `current_feed_in_tariff` | `sensor.sungrow_ems_ihomemanager_current_feed_in_tariff` | `<currency>/kWh` | measurement | Live export rate (Peak FiT → Default FiT); ready for HA Energy dashboard |
| `current_tariff_period` | `sensor.sungrow_ems_ihomemanager_current_tariff_period` | enum | — | Active import tariff period (`Dynamic`, `Special`, `Peak`, `Off-peak`, `Shoulder`); logs tariff transitions cleanly in the Activity panel |
| `daily_import_cost` | `sensor.sungrow_ems_ihomemanager_daily_import_cost` | `<currency>` | total (`monetary`, midnight reset) | Today's grid import cost; anchors `RestoreSensor` persistence for the tracker |
| `daily_export_credit` | `sensor.sungrow_ems_ihomemanager_daily_export_credit` | `<currency>` | total (`monetary`, midnight reset) | Today's grid export credit |
| `daily_net_cost` | `sensor.sungrow_ems_ihomemanager_daily_net_cost` | `<currency>` | measurement | `daily_supply_charge + daily_import_cost − daily_export_credit` (negative on credit days) |
| `yesterday_net_cost` | `sensor.sungrow_ems_ihomemanager_yesterday_net_cost` | `<currency>` | measurement | Final net cost of the previous local day, captured at midnight before reset |
| `total_electricity_cost` | `sensor.sungrow_ems_ihomemanager_total_electricity_cost` | `<currency>` | total_increasing | Cumulative daily supply charge (added once per local day) + import cost |
| `total_export_credit` | `sensor.sungrow_ems_ihomemanager_total_export_credit` | `<currency>` | total_increasing | Cumulative export credit |

### Battery & overnight load planner (+5, `planner.py`)

Persists learned 24-hour household load buckets (weekday/weekend EMA, excluding EV charger power) and optional PV forecast calibration state in `.storage/sungrow_ems.planner.<entry_id>`.

| Key | Entity ID (with iHM) | Unit | State class | Notes |
|---|---|---|---|---|
| `predicted_overnight_load` | `sensor.sungrow_ems_ihomemanager_predicted_overnight_load` | kWh | measurement | Expected house load from now until the next refill (solar start, or free/special window on low-solar days). Attributes: `next_refill_time`, `refill_source`, `low_solar_active`, `hours_to_refill`, `learned_days`, `forecast_today_kwh`, `forecast_tomorrow_kwh`, `calibration_ratio` |
| `required_overnight_soc` | `sensor.sungrow_ems_ihomemanager_required_overnight_soc` | % | measurement | `clamp(backup_reserve + safety_buffer + (predicted_load / usable_capacity * 100), backup_reserve + safety_buffer, max_soc)` |
| `exportable_battery_surplus` | `sensor.sungrow_ems_ihomemanager_exportable_battery_surplus` | kWh | measurement | Usable battery energy safely above `Required overnight SoC` (`usable_capacity * exportable_surplus_soc / 100`) |
| `exportable_surplus_soc` | `sensor.sungrow_ems_ihomemanager_exportable_surplus_soc` | % | measurement | `max(0, current_soc − required_overnight_soc)` |
| `estimated_sunrise_soc` | `sensor.sungrow_ems_ihomemanager_estimated_sunrise_soc` | % | measurement | Projected battery SoC at the next refill time given current SoC and predicted overnight load |

## Control entities (opt-in, 0.2.0)

Created only while **Enable control** is on (options → *Enable control (advanced)*); removed from the registry when it is turned off. Every change goes through `controller.async_write` → `writer.SafeWriter` (allowlist `profiles.WRITE_TARGETS`, model gate, bounds, no write if unchanged, cooldown, 24 h budget, read-back). Refusals raise `write_refused`, failures `write_failed`. `PARALLEL_UPDATES = 1`.

| Key | Entity ID | Platform | Category | Writes | Reads back | Range / options | Notes |
|---|---|---|---|---|---|---|---|
| `backup_reserve_soc_control` | `number.sungrow_ems_inverter_backup_reserve` | number (box, step 1 %) | config | inverter HR 13100 U16 (`backup_reserve_soc`, cooldown 30 s, 24/day) | `mb_backup_reserve_soc` | Min SoC (13059) … 100 % | Attribute `min_soc`. Also action `sungrow_ems.set_backup_reserve` |
| `ihm_ems_mode_control` | `select.sungrow_ems_ihomemanager_energy_management_mode` | select | config | iHM HR 8024 U16 (`ihm_ems_mode`) | `ihm_ems_mode` | Self-consumption (1), Forced mode (5) | iHM only. AI mode / Time plan have no documented code and show as `unknown` with `raw_code` and `raw_hex` attributes; VPP (4) is never offered |
| `ihm_charger_mode_control` | `select.sungrow_ems_ihomemanager_ev_charger_mode` | select | config | iHM HR 8048 U16 (`ihm_charger_mode`, evidence FIELD) | `ihm_charger_mode` | Fast charging (0xA4), ECO & fast charging (0xA5), ECO & economic charging (0xA6), Time plan (0xA7) | iHM only; live-verified on `P023` + AC22E-01 (see `docs/TESTED_HARDWARE.md`) |
| `force_charge_state` | `sensor.sungrow_ems_ihomemanager_force_charge_state` (inverter device without an iHM: `sensor.sungrow_ems_inverter_force_charge_state`) | sensor (enum) | diagnostic | — | local state machine | `idle` / `charging` / `discharging` / `target_reached` / `aborted` | Always available. Attributes: `reason`, `ended`, and while/after a session `direction` (`charge` / `discharge`), `method`, `target_soc`, `power_kw`, `started`, `deadline`, `start_soc`, `previous_settings`, `restore_pending` |

Forced charge / discharge (actions `force_charge_start` / `force_charge_cancel`, `force_charge_set_power`, and `force_discharge_start` / `force_discharge_cancel`, `force_charge.py`) writes, depending on `method`:

| Method | Registers written (in order) | Restore (reverse, mode first) | Availability |
|---|---|---|---|
| `ihm_compulsory` (default with an iHM) | iHM 8026 power (U32 ×0.1 kW, FC16) → 8025 = 0xAA (charge) or 0xBB (discharge) → 8024 = 5 | previous 8024, 8025, 8026 | iHM configured |
| `inverter_compulsory` | inverter 13052 power (W) → 13051 = 0xAA (charge) or 0xBB (discharge) → 13050 = 2 | previous 13050, 13051, 13052 | **no iHM only** (behind an iHM the iHM owns the inverter, 13050 reads 3) |
| `reserve` | inverter 13100 = target | previous 13100 | forced charge only; the inverter itself charges up to the reserve on grid |

## Registers marked unverified (3 inverter/iHM; plus AC22E-01 & Battery community maps)

All 25 AC22E-01 registers (`IR 21224–21322`, `HR 21203–21212`) and 14 Battery stack registers (`IR 10741–10749`, units 2 & 3) are also marked `verified=False` in `registers.py` because they come from community register maps rather than the official inverter/iHM PDFs (all are read-only and verified live on hardware). Inverter and iHM registers marked unverified:

| Key | Register | Note |
|---|---|---|
| `mb_grid_state` | IR 13030 | Reserved in V1.1.4–V1.1.17 (reads 0, shown "Not reported"); SunGather maps 0xAA off-grid / 0x55 on-grid. Use *Off-grid (backup) mode* |
| `mb_total_battery_charge` | IR 13041–13042 | SH10RS (ARM SUNSTONE-H) returns a high word of 0xFFFF; rejected by the lifetime range check (0..1 GWh). Confirmed valid on SH20T (`PEARL-H_B000.V000.P073`). Use *Total battery charge cumulative* on SH10RS |
| `ihm_ev_charger_power` | IR 8594–8595 | Not in iHM V1.0.2; carried over from the upstream fork |

## Model profiles (`profiles.py`)

| | SH8.0-10RS (SH10RS, 0x0D1B) | SH5-25T (SH20T, 0xE26) |
|---|---|---|
| Phases | 1 | 3 — phase B/C sensors (`THREE_PHASE_KEYS`) enabled once (`three_phase_entities_enabled`) |
| MPPTs | 4 | 3 — block `inv_mppt4` (5115/5116) skipped |
| Unsupported keys | `mb_charge_cutoff_voltage` | `mb_battery_capacity_13039`, `mb_charge_cutoff_voltage` |
| Inverter write targets | 13100, 13050–13052 | 13100, 13050–13052 |

Unknown device type codes get a cautious profile with **no write targets**. MG5-12RL / SH3-10RL also drop `mb_drm_state`, `mb_feed_in_limitation_ratio`, `mb_active_power_limitation`, `mb_active_power_limit_ratio`.

All families from protocol Table 10, as `profile_for()` builds them:

| Family | Phases | MPPTs | Skipped blocks | Unsupported keys |
|---|---|---|---|---|
| SH3.0-6.0RS | 1 | 2 | `inv_ch2_meter`, `inv_hold_pv_limit`, `inv_mppt4` | — |
| SH8.0-10RS | 1 | 4 | `inv_ch2_meter`, `inv_hold_pv_limit` | `mb_charge_cutoff_voltage` |
| SH5.0-10RT | 3 | 2 | `inv_hold_pv_limit`, `inv_mppt4` | — |
| SH5-25T | 3 | 2 (SH5T–SH12T), 3 (SH15T–SH25T) | `inv_mppt4` | `mb_battery_capacity_13039`, `mb_charge_cutoff_voltage` |
| MG5-12RL | 1 | 2 or 3 | `inv_ch2_meter`, `inv_hold_pv_limit`, `inv_mppt4` | 13039, `mb_drm_state`, 13088–13090 |
| SH3-10RL | 1 | 2 or 3 | `inv_ch2_meter`, `inv_hold_pv_limit`, `inv_mppt4` | 13039, `mb_drm_state`, 13088–13090 |
| SH50-125CX | 3 | 10 | `inv_hold_pv_limit` | — |
| MG10-25TL | 3 | 3 | `inv_ch2_meter`, `inv_hold_pv_limit`, `inv_mppt4` | 13039 |

Phases come from the family (IR 5002 is not used). Every known family gets the same inverter write targets (13100, 13050–13052); 13050–13052 are only used by the `inverter_compulsory` forced charge, which is refused when an iHM is configured.

The profile follows IR 5000 while Home Assistant runs. When the model changes (inverter swapped on the same address), the last values of skipped blocks and unsupported keys are cleared once, so those sensors show unavailable instead of the old inverter's readings (`SungrowEmsCoordinator._apply_profile`).

## Field quirks recorded in the code

| Register | Quirk | Where |
|---|---|---|
| iHM HR 8048 | Firmware SV930.001.00.P014 with an AC22E-01 reports 0xA4–0xA7, not the documented 0xA0/0xA1 (confirmed 2026-11-15 against iSolarCloud) | `IHM_CHARGER_MODES`, `profiles.IHM_EV_CHARGER_MODES` |
| iHM HR 8028 | Documented 1/0, firmware reports 0xAA/0x55; both decoded | `IHM_ON_OFF` |
| iHM HR 8031 | S16 since V1.0.2 (Table 7 still says S32) | register note |
| iHM HR 8024 | On P014 during the app's time-plan charge it stayed 1 (Self-consumption); on P023 during iSolarCloud scheduled forced-charge blocks it reports 4 (VPP). App AI mode / Time plan codes unknown | `profiles.IHM_APP_EMS_MODES` |
| iHM HR 8049 | Read 0x55 in every mode until 2026-11-21, then 0xAA in Time plan on P023. Meaning unclear; not writable | — |
| iHM IR 8151 | Max charge power tapers near full (4.4 kW at 98.9 % SoC); caps a forced charge's 8026 setpoint | — |
| IR 13021 / 13022 | Table says U16; V1.1.17 remark: S16 on SH8.0-10RS. On SH20T (`P073`), `13021` is signed S16 and `13022` is unsigned magnitude (`5214` is primary and signed) | register note |
| IR 13039 | 0.1 kWh per spec; not listed for SH-T in V1.1.17 (capacity comes from iHM 8147 or inverter 5639) | register note, profile |
| IR 5214 | Sign confirmed on SH10RS and SH20T (`P073` + WiNet-S2 `P035`): + discharge, − charge | register note |
| IR 5628 | Reads 0 on the reference SH10RS, 30 kW on SH20T; only bounds `inverter_compulsory` | — |
| HR 13088, 13089, 13090, 33042 | `33042` (`mb_charge_cutoff_voltage`) is invalid on both SH10RS and SH20T and is now in `unsupported_keys` for `SH_RS` and `SH_T`; `13088–13090` are valid on SH20T (invalid on SH10RS) | `profiles.py` |
| iHM HR 8052 | Fails validation while active power limitation (8051) is off (`0x55` or `0` on P023); ignored by `coordinator.py` whenever `8051 != 0xAA` | `coordinator.py` |
| iHM IR 8554 / 8555–8557 | On three-phase P023 installs, `8554` (`ihm_meter_output_type`) still reads `0` while `8555–8557` report ~405–425 V line-to-line voltages (PVOutput `v6` caps `grid_voltage_ihm` at 300 V so it falls back to inverter `mb_phase_a_voltage`). On single-phase sites `8557` mirrors `8555` | `pvoutput.py` |

## Not read (protocol V1.1.17)

| Registers | Reason |
|---|---|
| IR 4950–4951 | Protocol No.: *Reserved* since V1.1.7. Entity `mb_protocol_number` removed in 0.1.9 (`derived.REMOVED_KEYS` deletes it from the registry) |
| IR 5117–5133 | MPPT 5–10: SH50~125CX only |
| HR 13001 | DO configuration: not supported on SH3.0-10RS; supported on SH-T |
| HR 13017 | Forced startup under low SoC: a one-shot command; nothing useful to read |
| HR 13002–13016, 33274 | Load control: needs the DO port |
