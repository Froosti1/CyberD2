"""Set a known password for the stand's operator account for the T8 browser check.

Run on the lab stand with AIPAF_CONFIG pointing at the live panel config. The old
password of the single admin account is unknown, so it is replaced (the operator
is told the new one) instead of being guessed.
"""

from __future__ import annotations

import os
import sys

from aipaf.auth import AuthStore


def main() -> int:
    password = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("AIPAF_T8_PASSWORD", "")
    if len(password) < 12:
        print("password too short", file=sys.stderr)
        return 2
    store = AuthStore()
    store.set_admin("admin", password, reset=True)
    print("admin password updated; configured =", store.configured())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
