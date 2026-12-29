# Development

Local test suite, linting, register snapshot CLI and Modbus TCP mock server for developing and testing Sungrow EMS without live hardware.

## Running tests and lint

```bash
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
node --check custom_components/sungrow_ems/frontend/sungrow-ems-cards.js
bash precheck.sh
```

- `pytest` runs the full unit, integration, config-flow, write-safety, blueprint, frontend and mock-server test suite.
- `ruff` checks Python lint and formatting rules (`ruff.toml`, target Python 3.13+).
- `precheck.sh` verifies there is no personal/site data in the repo, validates HACS/manifest metadata, and checks write-safety invariants.

## Register snapshot and mock server

`scripts/dump_registers.py` reads every documented register block of the inverter, iHM (and optionally the battery and AC22 units behind the WiNet-S) and writes a JSON + CSV snapshot. `tests/mock_modbus_server.py` serves such a snapshot over Modbus TCP, keeps written settings and simulates the battery (SoC, power, forced charge, emergency charge below the reserve), so the integration can be developed with the hardware disconnected:

```bash
python3 scripts/dump_registers.py --inverter <winet-ip> --ihm <ihm-ip> --redact
python3 tests/mock_modbus_server.py snapshots/snapshot_SH10RS_<time>.json --speed 10
```

Snapshots contain the serial number and IP addresses unless `--redact` is used; don't commit them (`snapshots/` is gitignored).

See [Architecture](ARCHITECTURE.md) for the module layering, async model and write-safety architecture.
