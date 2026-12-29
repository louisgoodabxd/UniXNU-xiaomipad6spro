#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Backwards-compatible 4 KiB-page shim delegating to `tooling.linux.sign_macho`."""
from __future__ import annotations

from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tooling.linux.sign_macho import (
    CS_ADHOC,
    LC_SEGMENT_64,
    MH_EXECUTE,
    MH_MAGIC_64,
    VM_PAGE_SIZE,
    main as _sign_macho_main,
    parse_macho,
    sign_macho,
    strip_sig,
    verify_macho,
)

PAGE_SIZE = 4096
PAGE_SHIFT = 12


def sign_macho_4k(
    raw: bytes,
    ident: str,
    info_plist: bytes | None = None,
    code_res: bytes | None = None,
    flags: int = CS_ADHOC,
) -> tuple[bytes, str]:
    """Attach a legacy 4 KiB-page ad-hoc LC_CODE_SIGNATURE to a 64-bit LE Mach-O image."""
    return sign_macho(
        raw,
        ident,
        info_plist=info_plist,
        code_res=code_res,
        flags=flags,
        page_size=PAGE_SIZE,
    )


def verify_macho_4k(raw: bytes) -> dict:
    """Verify embedded legacy 4 KiB-page CodeDirectory page hashes against the Mach-O image."""
    return verify_macho(raw, expected_page_size=PAGE_SIZE)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    return _sign_macho_main(["--pagesize", str(PAGE_SIZE), *args])


__all__ = [
    "CS_ADHOC",
    "LC_SEGMENT_64",
    "MH_EXECUTE",
    "MH_MAGIC_64",
    "PAGE_SHIFT",
    "PAGE_SIZE",
    "VM_PAGE_SIZE",
    "main",
    "parse_macho",
    "sign_macho_4k",
    "strip_sig",
    "verify_macho_4k",
]


if __name__ == "__main__":
    raise SystemExit(main())
