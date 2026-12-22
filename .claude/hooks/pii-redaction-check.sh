#!/usr/bin/env bash
set -euo pipefail
# Guardrail: fail if logger statements appear to log plaintext PII fields (NFR-03)
if grep -rniE "(logger|log)\.(info|debug|warn|error).*(shipping_address|phone|email)" src/ 2>/dev/null; then
  echo "BLOCKED: Potential plaintext PII logged (NFR-03)."
  exit 1
fi
echo "OK: PII redaction check passed."
