#!/usr/bin/env bash
# Pre-release sanity check for sungrow_ems. Run from the repo root.
# Works inside a git checkout or on a plain copy (falls back to find/grep).
# Usage: ./precheck.sh [vX.Y.Z]   (defaults to v<manifest version>)
set -u
TAG="${1:-}"
fail=0

USE_GIT=0
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  USE_GIT=1
fi

PY="python3"
if [ -x .venv/bin/python ]; then
  PY=".venv/bin/python"
fi

list_files() {
  if [ "$USE_GIT" -eq 1 ]; then
    git ls-files
  else
    find . -type f \
      ! -path './.git/*' \
      ! -path './.venv/*' \
      ! -path './.venv*/*' \
      ! -path '*/__pycache__/*' \
      ! -path './.pytest_cache/*' \
      ! -path '*/.pytest_cache/*' \
      ! -path './.ruff_cache/*' \
      ! -path '*/.ruff_cache/*' \
      | sed 's|^\./||' | sort
  fi
}

echo "== 1. Personal / site data =="
# Generic patterns only in the public repo: private IPv4 ranges and MAC addresses.
# Site-specific patterns (serials, emails, etc.) can be listed one per line in
# ../reference/precheck-private.txt outside the published repository.
GENERIC_PATTERN='\b(192\.168\.[0-9]+\.[0-9]+|10\.[0-9]+\.[0-9]+\.[0-9]+|172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+)\b|([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}'
PRIVATE_PATTERNS="../reference/precheck-private.txt"

grep_args=(-nIE -e "$GENERIC_PATTERN")
private_count=0
if [ -f "$PRIVATE_PATTERNS" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in
      ''|'#'*) continue ;;
    esac
    grep_args+=(-e "$line")
    private_count=$((private_count + 1))
  done < "$PRIVATE_PATTERNS"
fi

if list_files | grep -vx 'precheck\.sh' | tr '\n' '\0' | xargs -0 -r grep "${grep_args[@]}"; then
  echo "!! Possible personal data above"; fail=1
else
  if [ "$private_count" -gt 0 ]; then
    echo "ok: no private IPs, MACs or private patterns ($private_count extra) found"
  else
    echo "ok: no private IPs or MACs found"
  fi
fi

if list_files | grep -iE '(^|/)(secrets\.yaml|configuration\.yaml|automations\.yaml|\.env|.*\.pdf|__pycache__/|.*\.pyc)$'; then
  echo "!! Files above should not be in the repo"; fail=1
else
  echo "ok: no config/secrets/PDF/pycache files"
fi

echo "== 2. Version & HACS metadata =="
mver=$("$PY" -c 'import json;print(json.load(open("custom_components/sungrow_ems/manifest.json"))["version"])')
if [ -z "$TAG" ]; then TAG="v$mver"; fi
if [ "v$mver" = "$TAG" ]; then echo "ok: manifest $mver matches $TAG"; else echo "!! manifest $mver != tag $TAG"; fail=1; fi
if [ -f hacs.json ]; then "$PY" -m json.tool hacs.json >/dev/null && echo "ok: hacs.json valid"; else echo "!! hacs.json missing at repo root"; fail=1; fi
[ -f README.md ] && echo "ok: README.md present" || { echo "!! README.md missing"; fail=1; }
[ -f LICENSE ] && echo "ok: LICENSE present" || { echo "!! LICENSE missing (check upstream licence terms)"; fail=1; }

echo "== 3. Write safety =="
# Control is opt-in (0.2.0+). pymodbus writes may only appear in modbus.py,
# and only writer.py (SafeWriter) may call the hub's write method.
if grep -rnE 'write_coils?|mask_write|readwrite_registers|encode_(value|block)' custom_components/sungrow_ems --include='*.py'; then
  echo "!! Forbidden write calls found above"; fail=1
else
  echo "ok: no coil / mask / read-write calls"
fi
if grep -rlE '\bwrite_registers?\b' custom_components/sungrow_ems --include='*.py' | grep -v '/modbus.py$'; then
  echo "!! pymodbus write calls outside modbus.py"; fail=1
else
  echo "ok: pymodbus writes only in modbus.py"
fi
if grep -rlE '\basync_write_holding\b' custom_components/sungrow_ems --include='*.py' | grep -vE '/(modbus|writer)\.py$'; then
  echo "!! hub writes outside SafeWriter"; fail=1
else
  echo "ok: hub writes only through writer.SafeWriter"
fi
if "$PY" -c 'import pytest, pymodbus, pytest_homeassistant_custom_component' >/dev/null 2>&1; then
  if "$PY" -m pytest -q tests/test_write_safety.py >/dev/null 2>&1; then
    echo "ok: write allowlist matches tests/test_write_safety.py"
  else
    echo "!! tests/test_write_safety.py fails (allowlist changed?)"; fail=1
  fi
else
  echo "skipped: test environment not found"
fi
if list_files | grep -E '(^|/)snapshots/|snapshot_.*\.(json|csv)$'; then
  echo "!! Register snapshots found (they hold the serial and IPs)"; fail=1
else
  echo "ok: no register snapshots found"
fi

[ $fail -eq 0 ] && echo "== All checks passed: tag $TAG and mark it as a pre-release ==" || echo "== Fix the items marked !! before tagging =="
exit $fail
