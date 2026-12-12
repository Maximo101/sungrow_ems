# Sungrow EMS v0.2.1

0.2.1 is a reliability, efficiency and Home Assistant 2026.10+ compatibility release on top of 0.2.0, plus read-only sensors for extended firmware versions and the inverter's forced-charging schedule. Full detail is in the [CHANGELOG](https://github.com/Maximo101/sungrow_ems/blob/main/CHANGELOG.md).

## New
- **Reconfigure after an inverter swap.** If **Reconfigure** sees a new serial number, it asks you to confirm that the inverter was replaced and keeps the entry, device, entities, history and statistics.
- **Forced-charging schedule readback (HR 33208–33219, read-only).** Polled every 5 minutes, exposing *Forced charge schedule*, *Forced charge days*, and formatted *Forced charge window 1* / *Forced charge window 2* (`HH:MM–HH:MM → NN %` or `Not set`) diagnostic sensors.
- **Extended firmware strings (IR 13250, 13265, 13280)** as three separate hourly blocks. When `13250` is reported, it populates the inverter device's `sw_version` (falling back to ARM firmware).
- **Independent startup when the inverter is offline.** If an iHomeManager is configured and answers during setup while the inverter is offline, setup now succeeds and the inverter recovers automatically when it comes back (including one-time three-phase entity enabling).

## Improved & fixed
- **Reduced Recorder database churn:** live high-churn attributes (`backup_power`, `average_power_w`, `finishes_at`, `minutes`, `raw_reading`, `pending_outliers`, `source_value`, `last_checked`, `approx_power_w`) are excluded from the recorder while remaining live in the UI and templates, and *Force charge state* no longer triggers unnecessary 10 s coordinator updates.
- **Prevented cross-coordinator double-feeding:** `DerivedEngine` gates `SpikeFilter`, `LeftRiemann` and `PowerAverager` on the originating coordinator and fresh timestamps, preventing a single corrupt iHM reading from falsely re-baselining `SpikeFilter` on inverter polls.
- **Time-weighted battery power average:** *Time until fully charged / discharged* now weight power samples by elapsed time rather than sample count.
- **Inverter swap while Home Assistant runs:** switching to a different model profile clears skipped blocks (such as MPPT 4 on three-phase models) and unsupported keys without needing a restart.
- **Control & write safety hardening:** `sungrow_ems.set_backup_reserve` shares the active reserve-force-charge guard; `SafeWriter` refuses inverter EMS writes (`13050–13052`) behind an iHM; external-change detection only counts fresh reads of the watched settings register; restore retries dismiss their persistent notification on success; `ihm_compulsory` caps explicit `power_kw` by `8151` when `8149` is missing.
- **Home Assistant 2026.10+ compatibility & blueprints:** uses `DeviceRegistry.async_get_device_by_identifier` when available; *Grid outage* and *EV charger fault* blueprints now catch restarts during an active outage or fault (`unavailable` → `on`); Modbus reconnect backoff fails fast; `8052` invalid readings are ignored while `8051` is disabled; PVOutput extended entity IDs and upload payloads are redacted in diagnostics.
- **Package hygiene:** removed stray pre-0.2.0 `test_init.py` and added `tests/test_package.py` to guard `custom_components/sungrow_ems/`.

## Upgrading from 0.2.0

- **Nothing is written to your devices** unless you turn on *Enable control* in the options.
- No existing entity IDs or unique IDs changed, so history and the Energy dashboard carry over.
- 17 new read-only sensors are added on the inverter device (211 total with an iHM, 152 without).

## Install or update

- **Marketplace (HACS):** update Sungrow EMS, then restart Home Assistant. Enable *Show beta versions* if pre-releases are hidden.
- **Manual:** replace the whole `custom_components/sungrow_ems/` folder in `/config/custom_components/`, then restart Home Assistant.

> [!WARNING]
> Beta / pre-release. Read-only by default; control is opt-in and remains hardware-untested on the SH20T until commissioning is complete. Please report what works and what doesn't on your system.
