#!/bin/bash
# Verify local isolation before testing real inference. No setup or downloads.
set -euo pipefail
cd "$(dirname "$0")/.."
export COMRADE_HOME="$PWD/.local/check-home" COMRADE_WORKSPACE="$PWD/.local/check-workspace"
sandbox-exec -f scripts/offline.sb backend/.venv/bin/python - <<'PY'
import socket, errno
for family, ip in [(socket.AF_INET, "192.0.2.1"), (socket.AF_INET6, "2001:db8::1")]:
    with socket.socket(family) as sock:
        sock.settimeout(0.5)
        code = sock.connect_ex((ip, 443))
        if code not in (errno.EPERM, errno.EACCES, errno.ENETUNREACH, errno.EHOSTUNREACH):
            raise RuntimeError(f"Unexpected external socket result {code}")
        print(f"External test address {ip} unavailable (errno {code})")
PY
sandbox-exec -f scripts/offline.sb backend/.venv/bin/python -m unittest discover -s backend/tests
scripts/local.sh --test
