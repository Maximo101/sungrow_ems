# Sungrow EMS — architecture (v0.3.0)

How the integration is put together, how data moves through it, and where it can fail. Every name below is a real class, function or constant in `custom_components/sungrow_ems/`.

Read-only by default. With "Enable control" on, a small allowlisted set of settings is written through one guarded path (section 7).

## 1. System overview

```mermaid
flowchart LR
    subgraph Site["Site network (100 % local)"]
        INV["Sungrow hybrid inverter<br/>via WiNet-S / WiNet-S2<br/>TCP 502, unit 1"]
        IHM["iHomeManager (optional)<br/>TCP 503, unit 247<br/>(1 socket per port)"]
        AC22["AC22E-01 EV charger (optional)<br/>direct Modbus/TLS 516, unit 248<br/>(also summarised via iHM)"]
        BAT["Battery (SBR series)"] --- INV
        IHM -. "controls inverter<br/>(External EMS, 13050 = 3)" .-> INV
        AC22 -.- IHM
    end

    subgraph HA["Home Assistant (sungrow_ems)"]
        HUBI["SungrowModbusHub 'inverter'<br/>modbus.py"]
        HUBH["SungrowModbusHub 'ihm'<br/>modbus.py (1 s pacing)"]
        HUBE["SungrowModbusHub 'ac22'<br/>modbus.py (TLS 1.2, 0.2 s pacing)"]
        COI["SungrowEmsCoordinator<br/>Device.INVERTER"]
        COH["SungrowEmsCoordinator<br/>Device.IHM"]
        COE["SungrowEmsCoordinator<br/>Device.AC22"]
        COB["SungrowEmsCoordinator<br/>Device.BATTERY / BATTERY_2<br/>(optional, shares inverter hub)"]
        REG["registers.py<br/>map + blocks + decoder"]
        PRO["profiles.py<br/>model profiles + WRITE_TARGETS"]
        ENG["DerivedEngine<br/>derived.py"]
        TRK["Optional trackers (read-only)<br/>free_energy.py · pricing.py · planner.py"]
        ENT["Entities<br/>sensor / binary_sensor / number / select"]
        FE["Built-in Lovelace cards (11)<br/>frontend.py + sungrow-ems-cards.js"]
        CTL["SungrowController (opt-in)<br/>controller.py + force_charge.py"]
        WR["SafeWriter<br/>writer.py"]
        PVO["PVOutputUploader<br/>pvoutput.py (optional)"]
        DIAG["diagnostics.py<br/>(entry + per-device)"]
    end

    INV <-->|"FC04 / FC03 reads; FC06 / FC16 only via SafeWriter"| HUBI
    IHM <-->|"FC04 / FC03 reads; FC06 / FC16 only via SafeWriter"| HUBH
    AC22 <-->|"FC04 / FC03 reads (TLS 1.2, read-only)"| HUBE
    HUBI --> COI
    HUBI --> COB
    HUBH --> COH
    HUBE --> COE
    REG -. "blocks_for(), decode_tables()" .-> COI
    REG -. "blocks_for(), decode_tables()" .-> COH
    REG -. "blocks_for(), decode_tables()" .-> COE
    REG -. "blocks_for(), decode_tables()" .-> COB
    PRO -. "profile (skip blocks, unsupported keys)" .-> COI
    COI -- "SungrowEmsData snapshot" --> ENT
    COH -- "SungrowEmsData snapshot" --> ENT
    COE -- "SungrowEmsData snapshot" --> ENT
    COB -- "SungrowEmsData snapshot" --> ENT
    COI -- listener --> ENG
    COH -- listener --> ENG
    ENG -- "values dict + listeners" --> ENT
    ENG -- listener --> TRK
    COE -. "EV power exclusion" .-> TRK
    TRK -- listeners --> ENT
    ENT -- "set value / select option / actions" --> CTL
    CTL --> WR
    PRO -. "allowlist + model gate" .-> WR
    WR -- "async_write_holding" --> HUBI
    WR -- "async_write_holding" --> HUBH
    WR -. "async_apply_write (verified value)" .-> COI
    WR -. "async_apply_write" .-> COH
    COI -. read .-> PVO
    COH -. read .-> PVO
    ENG -. read .-> PVO
    PVO -- "HTTPS (aiohttp)" --> CLOUD[("pvoutput.org")]
    COI & COH & COE & COB & ENG & TRK & PVO & CTL -.-> DIAG
```

Layers, bottom to top:

| Layer | Module | HA imports? | Responsibility |
|---|---|---|---|
| Register map | `registers.py` | none | `Register`, `Block`, enums, bitfield labels, `BLOCKS` plan, `decode_*`, `validate_map()` at import. Read side only, no write metadata |
| Profiles and allowlist | `profiles.py` | none | `profile_for(device_type_code)` → `ModelProfile` (family, phases, MPPT count, `skip_blocks`, `unsupported_keys`, `write_targets`); `WRITE_TARGETS` allowlist; `validate_targets()` at import |
| Transport | `modbus.py` | none | `SungrowModbusHub`: one persistent `AsyncModbusTcpClient` (or `AsyncModbusTlsClient` when `use_tls=True`) per host:port, lock, pacing, retries, backoff, block splitting, stats; `async_write_holding` (FC06/FC16) |
| Write guard | `writer.py` | none | `SafeWriter`: the only caller of `async_write_holding` |
| Polling | `coordinator.py` | yes | `SungrowEmsCoordinator` per device (inverter, optional iHM, optional AC22E-01, optional Battery / Battery 2 stacks sharing the inverter hub): due blocks (minus the profile's `skip_blocks`), last-known-good, invalid streaks, lifetime counter drop-to-zero guard, device registry updates, `async_apply_write` |
| Calculation | `derived.py` | yes (entities) | Pure calculators (`SpikeFilter`, `DailyMeter`, `LeftRiemann`, `PowerAverager`, `compute_derived`) + `DerivedEngine` + derived entities |
| Optional trackers (read-only) | `free_energy.py`, `pricing.py`, `planner.py` | yes | `FreeEnergyTracker` (capped off-peak window), `PricingTracker` (ToU import/FiT tariffs & cost totals), `BatteryPlanner` (hourly EMA load learner, optional external solar forecast + self-calibration) |
| Control (opt-in) | `controller.py`, `force_charge.py` | yes | `SungrowController` (writer wiring, bounds helpers), `ForceChargeManager` (state machine, persisted session, restore) |
| Presentation | `sensor_types.py`, `sensor.py`, `binary_sensor.py`, `number.py`, `select.py`, `entity.py`, `frontend.py`, `frontend/sungrow-ems-cards.js` | yes | Entity descriptions, naming, availability; auto-registered zero-dependency Lovelace card bundle (11 cards) with content-hashed cache busting |
| Cloud (optional) | `pvoutput.py` | yes | Reads snapshots, builds payloads, schedules uploads |
| Setup/UI | `__init__.py`, `config_flow.py`, `diagnostics.py` | yes | Wiring, flows, migrations, actions, entry & per-device diagnostics (with passive plausibility cross-checks) |

`registers.py`, `profiles.py`, `modbus.py` and `writer.py` have no Home Assistant imports by design, so they can be tested against the fake client in `tests/conftest.py`, the in-memory hub in `tests/test_writer.py`, or the Modbus TCP mock in `tests/mock_modbus_server.py`.

## 2. Setup sequence

```mermaid
sequenceDiagram
    autonumber
    participant HA as Home Assistant
    participant Init as __init__.async_setup_entry
    participant HubI as Hub (inverter)
    participant HubH as Hub (iHM)
    participant CoI as Coordinator (inverter)
    participant CoH as Coordinator (iHM)
    participant Eng as DerivedEngine
    participant PV as PVOutputUploader
    participant Ctl as SungrowController
    participant Plat as platforms

    HA->>Init: entry (data + options)
    Init->>HubI: _build_hub(timeout, retries, pacing 0)
    Init->>Init: entry.async_on_unload(end forced charge, then close hubs)
    Init->>CoI: SungrowEmsCoordinator(scan_interval, failure_threshold)
    opt ihm_enabled and ihm_host
        Init->>HubH: _build_hub(pacing max(1.0, option))
        Init->>CoH: SungrowEmsCoordinator(...)
    end
    opt ac22_enabled and ac22_host
        Init->>Init: _build_hub(ac22, use_tls, pacing 0.2 s) + SungrowEmsCoordinator(Device.AC22)
    end
    alt iHM not configured
        Init->>CoI: async_config_entry_first_refresh() (failure → ConfigEntryNotReady)
    else iHM configured
        Init->>CoI: async_refresh()
        Init->>CoH: async_refresh()
        note over Init: Succeeds if at least one device answers; raises ConfigEntryNotReady only if both fail
    end
    opt ac22 configured
        Init->>Init: ac22.async_refresh() (offline logs warning; never blocks setup)
    end
    opt battery_unit / battery_2_unit > 0
        Init->>Init: SungrowEmsCoordinator(Device.BATTERY / BATTERY_2, shared inverter hub, device_id=unit) + async_refresh()
    end
    Init->>Eng: DerivedEngine(inverter, ihm).async_start()
    opt free_energy / pricing / planner enabled
        Init->>Init: start FreeEnergyTracker, PricingTracker, BatteryPlanner (loads Store)
    end
    opt pvoutput_enabled
        Init->>PV: PVOutputUploader(...).async_start()
    end
    Init->>Init: _enable_three_phase_entities_once (three-phase profile, or on first inverter poll)
    opt control_enabled
        Init->>Ctl: SungrowController(...); async_setup()
        Ctl->>Ctl: stored forced-charge session? → restore previous settings
    end
    Init->>Init: _remove_stale_control_entities
    Init->>HA: listen_once(EVENT_HOMEASSISTANT_STOP → end forced charge, save planner, close hubs)
    Init->>Plat: async_forward_entry_setups([BINARY_SENSOR, NUMBER, SELECT, SENSOR])
```

Unload: `async_unload_platforms`, then the on-unload callbacks. Ending a forced charge and closing the sockets are **one** callback, because on-unload callbacks run as concurrent tasks and the restore must finish before the sockets close. The same order runs on Home Assistant stop (entries are not unloaded on shutdown, the iHM only has one TCP slot per port, and iHM Compulsory mode has no heartbeat).

## 3. Poll cycle (data flow)

```mermaid
sequenceDiagram
    autonumber
    participant Timer as DataUpdateCoordinator timer
    participant Co as SungrowEmsCoordinator
    participant Hub as SungrowModbusHub
    participant Dev as Device (WiNet-S / iHM / AC22E-01)
    participant Reg as registers.decode_tables
    participant Ent as CoordinatorEntity entities
    participant Eng as DerivedEngine
    participant DEnt as Derived sensors

    Timer->>Co: _async_update_data()
    Co->>Co: _due_blocks(now) (refresh_interval None / 60 / 300 / 3600 s, minus profile.skip_blocks)
    Co->>Hub: async_read_blocks(due)
    loop each due block, in plan order
        Hub->>Hub: plan = learned split or (start, count)
        loop each span in plan
            Hub->>Hub: acquire asyncio.Lock, _ensure_connected(), _pace()
            Hub->>Dev: read_input_registers / read_holding_registers(wire = addr − 1, count, device_id)
            alt normal reply
                Dev-->>Hub: words → result.words[table][addr]
            else exception 0x02 / 0x03 / 0x04
                Hub->>Hub: read before? fail block, else split_span() or mark unsupported 1 h
            else timeout / socket error
                Hub->>Hub: retry (0.25 s × n), when exhausted abort cycle and skip later blocks
            end
        end
    end
    Hub-->>Co: ReadResult(words, blocks_ok, blocks_failed, blocks_skipped)
    Co->>Reg: result.decode(due)
    Reg-->>Co: DecodeResult(values, raw, invalid)
    Co->>Co: drop profile.unsupported_keys; filter lifetime drop-to-zero; update _values/_raw/_updated, streaks, drop keys at threshold
    Co->>Co: _async_maybe_update_device_registry()
    Co-->>Ent: SungrowEmsData snapshot (frozen) → async_write_ha_state
    Co-->>Eng: listener → _update()
    Eng-->>DEnt: listeners → async_write_ha_state
```

## 4. State management

All state is in memory on the event loop, except what restore-state entities and the force-charge store persist.

| Owner | State | Lifetime |
|---|---|---|
| `SungrowModbusHub` | `_client`, `_lock`, `_last_io_end`, `_connect_failures`, `_next_connect_at`, `_consecutive_timeouts` | per entry load |
| | `_plans` / `_plan_learned_at` (learned block splits, reset after `PLAN_RESET_SECONDS` = 6 h) | per entry load |
| | `_unsupported` (span → retry time, `UNSUPPORTED_RETRY_SECONDS` = 1 h), `_confirmed`, `_rejection_streak` | per entry load |
| | `stats: HubStats` (requests, writes, timeouts, connects, rejections, last error …) | per entry load |
| `SungrowEmsCoordinator` | `_values`, `_raw`, `_updated` (last-known-good per key) | per entry load |
| | `_invalid_streak`, `_block_last_read`, `_block_fail_streak`, `_failures`, `_last_change`, `_identity_seen`, `_last_positive_lifetime`, `_lifetime_drop_streak`, `_lifetime_drops_ignored` | per entry load |
| | `data: SungrowEmsData` (immutable snapshot handed to entities) | replaced each poll and after a verified write |
| `DerivedEngine` | `import_safe`, `export_safe`, `daily_import`, `daily_export`, `daily_charge_total`, `charge_cumulative`, `battery_average`, `_grid_charge_max`, `_ready`, `values` | per load; the stateful ones are **restored** |
| `FreeEnergyTracker` | `used_kwh`, `period`, `last_source`, `_ready` | per load; **restored** via `FreeEnergyUsedSensor` (`RestoreSensor`) |
| `PricingTracker` | `daily_import_cost`, `daily_export_credit`, `yesterday_net_cost`, `total_electricity_cost`, `total_export_credit`, cap counters, `period`, `supply_applied_date`, `_ready` | per load; **restored** via `PricingDailyImportCostSensor` (`RestoreSensor`) |
| `BatteryPlanner` | `profile` (24 h weekday/weekend EMA buckets + counts), `calibrator` (PV forecast ratio + samples), current-hour accumulator, `metrics`, `refill` | profile & calibrator persisted in `.storage/sungrow_ems.planner.<entry_id>` (saved on hour roll, calibration change, unload and HA stop) |
| `SafeWriter` | per-target lock, last write time, 24 h write history; write log (last 50) | 24 h write timestamps persisted in `.storage/sungrow_ems.write_budget.<entry_id>` via `SungrowController` (cooldowns start fresh on load) |
| `ForceChargeManager` | `state`, `session` (method, target, power, previous settings, applied steps, schedule record), `last_reason` | session persisted in `.storage/sungrow_ems.force_charge.<entry_id>` while active |
| Restore-state entities | `SungrowSafeTotalSensor`, `SungrowDailyMeterSensor`, `SungrowIntegralSensor`, `PVOutputLastUploadSensor`, `FreeEnergyUsedSensor`, `PricingDailyImportCostSensor` | HA restore-state storage |
| `PVOutputUploader` | `last_success`, `last_result`, rate limit fields, `blocked_until`, donation fields, `_peak` | per load |
| Config entry | `data` (connection, `three_phase_entities_enabled`), `options` (tuning, control, PVOutput), `unique_id` = serial, version 1.5 | persistent |

**Readiness gate.** A stateful derived component ignores updates until its entity has restored its saved value (`DerivedEngine.mark_ready`), so a restart never feeds a reading into an empty meter.

## 5. Concurrency and async model

- Everything runs on the Home Assistant event loop. No threads, no executor jobs.
- **One request in flight per socket.** `_transact` and `_transact_write` hold `self._lock` for connect, pacing, request and response. Polls, writes, read-backs and config-flow probes queue on the lock.
- **Coordinators are independent.** The inverter, the optional iHM, and the optional AC22E-01 each have their own hub and timer. Optional Battery / Battery 2 stack coordinators have their own timers but share the inverter's hub lock with per-unit `device_id` overrides (never opening a second TCP connection to WiNet-S).
- **Pacing.** iHM: at least 1.0 s between transactions (`MIN_IHM_REQUEST_INTERVAL`), writes included. AC22E-01: 0.2 s (`AC22_REQUEST_INTERVAL`). Inverter: none.
- **No background reconnects.** pymodbus is created with `retries=0` and `reconnect_delay=0`.
- **AC22.** Direct AC22E-01 telemetry uses its own read-only hub (`use_tls=True`, port 516, unit 248). Direct AC22E-01 writes are not exposed; EV charging mode is controlled through the iHomeManager (`HR 8048`).
- **Writes** are serialised per register by the SafeWriter's per-target lock, which is held across the pre-read, write and read-back.
- **Force charge** monitoring is a coordinator listener (`@callback`) plus an `async_call_later` timeout; finishing runs as a task guarded by `_finishing`.
- **Derived engine** runs synchronously in coordinator listener callbacks; it does no I/O.
- **PVOutput** uploads run as entry background tasks under the uploader's own `asyncio.Lock`.

## 6. Polling loops

| Loop | Driver | Interval | Notes |
|---|---|---|---|
| Inverter poll | `DataUpdateCoordinator` | `inverter_scan_interval` (10 s, 5–300) | Every-poll blocks each cycle; identity hourly; settings (FC03) every 300 s |
| iHM poll | `DataUpdateCoordinator` | `ihm_scan_interval` (10 s, 5–300) | ~3 paced requests per fast poll; identity/software hourly; settings every 60 s |
| AC22E-01 poll | `DataUpdateCoordinator` | follows `inverter_scan_interval` (default 10 s) | `ac22_realtime` every poll; `ac22_config` / `ac22_settings` every 60 s; `ac22_info` hourly |
| Battery / Battery 2 poll | `DataUpdateCoordinator` | follows `inverter_scan_interval` (default 10 s) | `bat_realtime` / `bat2_realtime` (`IR 10741–10749`), shares inverter hub lock |
| Force charge timeout | `async_call_later` | session time limit (default 240 min) | Plus a check on every coordinator update |
| Restore retry | `async_call_later` | 60 s | Only while a restore failed (device offline) |
| Midnight roll | `async_track_time_change(hour=0, minute=0, second=0)` | daily | Daily meters, free-energy and pricing counters reset |
| Tariff / window boundaries | `async_track_time_change` | window start / end times | Free-energy and pricing rate/active transitions |
| Planner refresh | `async_track_time_change` + forecast state listener | every 5 min (`:00`, `:05`, …) | Smoothly updates predicted load and flushes hourly EMA buckets at `:00:00` |
| PVOutput live / daily | `async_track_time_change` | 5/10/15 min (or, under *Auto*, the system's Status Interval when it divides 60) / daily | |
| Block refresh | `Block.refresh_interval` in `_due_blocks` | None / 60 / 300 / 3600 s | A failed slow block is retried on the next poll |

## 7. Write path (control, opt-in)

```mermaid
sequenceDiagram
    autonumber
    participant E as Entity / action
    participant C as SungrowController
    participant W as SafeWriter
    participant H as SungrowModbusHub
    participant D as Device
    participant Co as Coordinator

    E->>C: async_write(key, value, bounds)
    C->>W: async_write
    W->>W: allowlist → device configured → model profile → evidence → value/bounds
    W->>W: device healthy? (skipped for restores)
    W->>H: async_read_raw (FC03) current value
    alt already that value
        W-->>C: WriteResult(changed=False), nothing written
    else
        W->>W: cooldown and 24 h budget (skipped for restores)
        W->>H: async_write_holding (FC06 1 word / FC16 2 words)
        H->>D: write
        W->>W: sleep readback_delay (2 s)
        W->>H: async_read_raw (FC03); if it differs, again after 4 s
        alt matches
            W->>Co: on_written → async_apply_write(read_key, raw)
            W-->>C: WriteResult(changed=True, verified=True)
        else mismatch
            W-->>C: ReadbackMismatch
        end
    end
    C-->>E: ServiceValidationError (refused) / HomeAssistantError (failed)
```

Forced charge / discharge (`force_charge.py`): read every setting the method touches fresh (FC03), persist the session, apply in order (iHM: 8026 power → 8025 0xAA charge or 0xBB discharge → 8024 = 5), monitor SoC, then restore in reverse order (mode first) with `restore=True`. Ends on target, timeout, cancel, HA stop or unload; a stored session is restored at the next setup. If the mode changes outside HA for 2 polls in a row, it stops without writing back. A failed restore keeps the session, raises a persistent notification and retries every 60 s.

## 8. Error handling and retry boundaries

| Layer | Failure | Handling | Escalates to |
|---|---|---|---|
| `_ensure_connected` | connect refused / timeout | Exponential backoff 1, 2, 4 … 60 s (`RECONNECT_BACKOFF_MAX`); first failure logged as warning | `SungrowConnectionError` / `SungrowBackoffError` |
| `_transact` | our timeout guard (`timeout × 2 + 1`) fires | socket dropped (pymodbus state unknown) | `SungrowTimeoutError` |
| | `ModbusIOException` (no response) | socket dropped after 2 in a row or if disconnected | `SungrowTimeoutError` |
| | `ConnectionException`, `OSError`, other `ModbusException` | socket dropped | `SungrowConnectionError` |
| | reply `isError()` | — | `SungrowExceptionResponse(code)` |
| `_transact_retry` | timeout / connection error / busy-gateway codes 0x05 0x06 0x0A 0x0B | up to `retries` (2) more attempts | after exhaustion: `SungrowConnectionError` |
| `async_write_holding` | busy-gateway codes | retried (the device did not take it) | `SungrowConnectionError` |
| | timeout / dropped socket | **not** retried (may have been applied) | caller reads back |
| | codes 0x01–0x04 | not retried | `SungrowExceptionResponse` → `WriteFailed` |
| `SafeWriter` | validation, cooldown, budget, unhealthy device | refused before any traffic | `WriteRefused` (logged) |
| | read-back differs (twice) | — | `ReadbackMismatch` |
| | write timed out but read-back matches | treated as success | — |
| `_read_block` | 0x02 / 0x03 / 0x04 on a span never read before | split: gap-free runs → trimmed run → halves → single registers; plan remembered | single register still rejected → unsupported for 1 h |
| | rejection of a span read before | block fails this cycle (`SungrowTransientRejection`) | after 10 in a row treated as never read |
| `async_read_blocks` | `SungrowConnectionError` in a block | cycle aborted; remaining blocks skipped | raises only if **no** block was read |
| Coordinator, per key | sentinel / out of range | last good value kept, `_invalid_streak` +1 | key dropped at `failure_threshold` |
| Coordinator, per block | block failed or skipped | values kept, warning at threshold | block's keys dropped at `failure_threshold` |
| Coordinator, whole cycle | hub raised | previous snapshot returned | `UpdateFailed` at `failure_threshold` cycles, or on the first refresh |
| Setup | all configured devices fail first refresh | — | `ConfigEntryNotReady` (succeeds if at least one of inverter / iHM answers) |
| Force charge | start write fails | restore what changed, state `aborted` | `HomeAssistantError` |
| | restore fails | session kept, persistent notification, retry every 60 s | — |
| Derived engine | input missing | value `None` → entity unavailable | — |
| PVOutput | HTTP/timeout/400/401/403/429 | caught, logged once per message | rate limit pause |

The Connection binary sensor goes off exactly when the coordinator raises `UpdateFailed` (default 6 × 10 s = 1 minute).

## 9. Hardware and protocol assumptions

| Assumption | Source | Consequence in code |
|---|---|---|
| Documented addresses are 1-based; wire = address − 1 | INV / iHM PDFs | `registers.to_wire()` is the only place that subtracts 1 |
| 32-bit values are low word first, bytes big-endian | INV / iHM | `combine_u32(low, high)`; writes split the same way (`writer.words_for`) |
| Sentinels: U16 0xFFFF, S16 0x7FFF, U32 0xFFFFFFFF, S32 0x7FFFFFFF | INV / iHM | `SENTINELS`, never published |
| WiNet-S rejects large reads | SunGather experience | `MAX_BLOCK_WORDS = 60` |
| Read-write registers must not be read often through WiNet-S | INV §1.2 rule 6 | inverter FC03 blocks every 300 s; verified writes pushed in with `async_apply_write` |
| iHM: one TCP connection per port, ≥ 1000 ms between requests, unit 247 | iHM §1, §1.2 | pacing (writes too), no auto-reconnect, probe reuses socket |
| Input and holding tables reuse addresses (13050 …) | INV | words kept per table |
| Model differences (phases, MPPTs, unsupported registers) by device type code | INV Table 10 and Table 3/4 remarks | `profiles.profile_for`: SH10RS 1 phase / 4 MPPT (`33042` unsupported); SH20T 3 phase / 3 MPPT (MPPT4 skipped, `13039` and `33042` unsupported, phase B/C enabled once) |
| Behind an iHM the inverter runs External EMS (13050 = 3) | field observation | inverter 13050–13052 never written when an iHM is configured: both `SafeWriter` and `ForceChargeManager.async_start` refuse them, and no entity writes them |
| iHM 8024: 1 Self-consumption, 5 Compulsory (app "Forced mode"); 4 VPP needs a heartbeat | iHM Table 4, §3.3.1 | VPP not allowed; AI mode / Time plan codes unknown, select shows `unknown` with `raw_code` / `raw_hex` attributes |
| iHM 8048 codes 0xA4–0xA7 on SV930.001.00.P014 / P023 | live-verified on SH20T + iHM `P023` + AC22E-01 | Fast / ECO & fast / ECO & economic / Time plan all writable (0xA7 confirmed to restore saved Time plan schedule; see `docs/TESTED_HARDWARE.md`) |
| Backup reserve: on grid, SoC below it is emergency-charged up to it | INV §3.3.2 | `method: reserve` forced charge; the inverter holds the level itself |
| AC22E-01 direct telemetry: Modbus TCP over TLS 1.2 (self-signed cert), port 516, unit 248, standard MBAP | live probe 2026-12-22 (`LE-01.1E1.001.101.50`) | optional 3rd read-only hub (`use_tls=True`, `CERT_NONE`, 0.2 s pacing); 4 blocks (`ac22_info`/`config`/`realtime`/`settings`) |
| Grid metering is done by the iHM | site wiring, INV note 1 | inverter meter-dependent registers off by default with an iHM |
| 5214 battery power: + discharge, − charge | field use | derived split, PVOutput b1 sign flip, mock server |
| Reported SoC runs 0 % at Min SoC to 100 % at Max SoC | observed | `battery_energy()` scales capacity by the SoC window |
| Off grid = running state exactly 0x1000 | INV Appendix 2 | never a bitmask |
| WiNet-S may repeat cached values for ~2 min | observed | `seconds_since_value_change` on the poll status sensor |
| A second Modbus client on the same WiNet-S causes timeouts and rejections | observed (another Modbus integration alongside) | transient-rejection logic; stop other clients before write tests |

## 10. Data schemas

```text
Register(frozen)    key, device: Device{inverter,ihm,ac22,battery,battery_2}, table: Table{input,holding}, address (1-based),
                    dtype: DataType{U16,S16,U32,S32,UTF8}, scale, unit, length (UTF8 only), options,
                    valid_min, valid_max, extra_invalid, verified, note
Block(frozen)       name, device, table, start, end, refresh_interval, registers
ModelProfile(frozen) family: ModelFamily, model, device_type_code, phases, mppt_count,
                    skip_blocks, unsupported_keys, write_targets → three_phase, known
WriteTarget(frozen) key, device: WriteDevice{inverter,ihm,ac22}, address, dtype, scale, unit,
                    min_value, max_value, allowed, allowed_unverified, cooldown, daily_budget,
                    readback_delay, evidence: Evidence{documented,field,unverified}, read_key, note
WriteResult         key, value, words, previous, changed, verified
WriteRecord         at, key, value, outcome (written/unchanged/refused:<reason>/failed/mismatch), detail, priority
Session (force)     method, target_soc, power_kw, started, deadline, start_soc, direction, previous{key: value},
                    applied[keys], schedule[12 words] | None, ev_charger_mode, restore_pending
ReadResult          words{Table: {addr: word}}, blocks_ok, blocks_failed, blocks_skipped,
                    unsupported_spans, requests, duration → decode(blocks)
DecodeResult        values, raw, invalid
SungrowEmsData      values, raw, updated, last_success, consecutive_failures, last_error,
                    stale_blocks, last_change → get(), get_float(), age()
SungrowEmsRuntimeData  inverter, ihm | None, ac22 | None, battery | None, battery_2 | None, hubs, derived,
                       free_energy | None, pricing | None, planner | None, pvoutput | None, controller | None
```

Unique ID: `{entry_id}_{key}_ems`. Device identifier: `(sungrow_ems, f"{entry.unique_id}_{device}")`.

## 11. Known edge cases and technical debt

Ordered by impact. Items resolved in the final 0.2.0 are kept struck through for history.

1. **Control hardware coverage:** `ihm_charger_mode` (including `0xA7` Time plan restore), `ihm_ems_mode`, `force_charge_start` (`ihm_compulsory` + auto-restore) and `force_discharge_start` (`ihm_compulsory` `0xBB` + reverse-order restore + `force_charge_set_power`) are live-verified on SH20T + iHM `P023` (see `docs/TESTED_HARDWARE.md`). Unverified AC22 direct writes and export-limit writes have been removed until verified on hardware.
2. **iHM 8024 codes for the app's AI mode and Time plan are unknown.** They show as `unknown` with `raw_code` and `raw_hex` attributes; a forced charge or discharge refuses to start from an unmapped mode.
3. ~~Daily consumption formula under validation~~ — **resolved in 0.2.0**: `pv + import − export − 13040 + 13026`, no efficiency (validated within 1–2 % of the iHM load integral, 19–20 Nov 2026).
4. ~~`discharge_efficiency` option obsolete~~ — **resolved in 0.2.0**: removed by the 1.3 → 1.4 migration.
5. ~~`daily_battery_charge_from_grid` flickers by 0.1 kWh~~ — **resolved in 0.2.0**: never decreases within a day (`DerivedEngine._grid_charge_max`).
6. **Inverter replacement**: on the same host and port no action is needed: after a restart the device registry shows the new model and serial, entity unique IDs are unchanged, and the lifetime counters (`total_increasing`) drop to the new inverter's values, which Home Assistant's statistics treat as a meter reset (`tests/test_inverter_swap.py`). On a new address, **Reconfigure** asks for an explicit "inverter replaced" confirmation (`reconfigure_replaced` step) and keeps the entry unique ID (the first inverter's serial). A swap *without* a restart is handled too: when the profile changes, `SungrowEmsCoordinator._apply_profile` clears the fail streak of blocks the new profile skips and drops the last values of `ModelProfile.excluded_keys` (skipped blocks plus unsupported keys). Only the first poll after the change reads MPPT 4 with the old profile (one transient rejection).
7. ~~Write budgets are in memory~~ — **resolved in 0.2.7**: 24 h write budgets persist across restarts in `.storage/sungrow_ems.write_budget.<entry_id>`, and priority restores count towards the 24 h budget without triggering a cooldown block.
8. ~~`PowerAverager` is sample-weighted, not time-weighted~~ — **resolved in 0.2.1**: now time-weighted by elapsed seconds.
9. ~~Single-phase assumptions left~~ — **resolved in 0.2.6 / 0.2.7**: PVOutput `v6` falls back to inverter phase A voltage on three-phase iHM installs, and iHM meter phase B/C sensors (`ihm_meter_voltage_b/c`, `ihm_meter_phase_a/b/c_power`) are now in `THREE_PHASE_KEYS`.
10. **`mb_battery_power` sign** still carries a "confirm against 13001 bits" note in `registers.py`.
11. ~~iHM 8052 validation noise while 8051 is off~~ — **resolved in 0.2.1 / 0.2.2**: `coordinator.py` ignores `8052` invalid readings whenever `8051 != 0xAA`.
12. ~~Deprecated device registry lookup~~ — **resolved in 0.2.1**: `coordinator.py` uses `device_registry.async_get_device_by_identifier` when available (HA 2026.10+), falling back to `async_get_device` on older test HA.
13. **Block abort order**: a connection error in one block skips every later block of that cycle; the order in `_BLOCK_SPECS` decides which values go stale first.
