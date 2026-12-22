#!/usr/bin/env bash
set -euo pipefail
# Guardrail: fail if obvious unsafe non-atomic stock subtraction is introduced
if grep -rnE "stock\s*=\s*stock\s*-" src/ 2>/dev/null | grep -vq "WHERE"; then
  echo "BLOCKED: Detected non-atomic stock subtraction without guard."
  exit 1
fi
echo "OK: inventory non-negative check passed."
