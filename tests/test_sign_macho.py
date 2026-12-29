#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Unit tests for the pure-Python 16 KiB / 4 KiB-page Mach-O signer (`sign_macho.py`)."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.test_sign_macho_4k import make_synthetic_macho
from tooling.linux.sign_macho import DEFAULT_PAGE_SIZE, main as signer_main, sign_macho, verify_macho


class SignMachoTests(unittest.TestCase):
    def test_default_16k_sign_verify_and_resign_determinism(self) -> None:
        raw = make_synthetic_macho()
        plist = b"<plist><dict><key>CFBundleIdentifier</key><string>org.unixnu.test16k</string></dict></plist>"
        res = b"<plist><dict/></plist>"

        self.assertEqual(DEFAULT_PAGE_SIZE, 16384)
        signed1, cdhash1 = sign_macho(raw, "org.unixnu.test16k", info_plist=plist, code_res=res)
        meta1 = verify_macho(signed1)
        self.assertEqual(meta1["identifier"], "org.unixnu.test16k")
        self.assertEqual(meta1["cdhash"], cdhash1)
        self.assertEqual(meta1["page_size"], 16384)
        self.assertEqual(meta1["n_special_slots"], 3)
        self.assertEqual(meta1["n_code_slots"], (meta1["code_limit"] + 16383) // 16384)

        signed2, cdhash2 = sign_macho(signed1, "org.unixnu.test16k", info_plist=plist, code_res=res)
        self.assertEqual(cdhash1, cdhash2)
        self.assertEqual(signed1, signed2)

    def test_detects_tampered_16k_code_page(self) -> None:
        raw = make_synthetic_macho()
        signed, _ = sign_macho(raw, "org.unixnu.tamper16k")
        corrupted = bytearray(signed)
        corrupted[0x1000] ^= 0xFF
        with self.assertRaises(ValueError):
            verify_macho(bytes(corrupted))

    def test_4k_option_and_page_size_mismatch_rejected(self) -> None:
        raw = make_synthetic_macho()
        signed_4k, cdhash_4k = sign_macho(raw, "org.unixnu.test4k", page_size=4096)
        meta_4k = verify_macho(signed_4k, expected_page_size=4096)
        self.assertEqual(meta_4k["cdhash"], cdhash_4k)
        self.assertEqual(meta_4k["page_size"], 4096)
        self.assertEqual(meta_4k["n_code_slots"], (meta_4k["code_limit"] + 4095) // 4096)
        self.assertEqual(verify_macho(signed_4k, expected_page_size=None)["page_size"], 4096)

        with self.assertRaises(ValueError):
            verify_macho(signed_4k, expected_page_size=16384)

        signed_16k, _ = sign_macho(raw, "org.unixnu.test16k", page_size=16384)
        with self.assertRaises(ValueError):
            verify_macho(signed_16k, expected_page_size=4096)

    def test_cli_defaults_to_16k(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "demo.macho"
            out = Path(td) / "demo.signed"
            inp.write_bytes(make_synthetic_macho())
            self.assertEqual(signer_main([str(inp), "--identifier", "org.unixnu.cli", "--output", str(out)]), 0)
            self.assertEqual(signer_main([str(out), "--verify"]), 0)
            self.assertEqual(verify_macho(out.read_bytes())["page_size"], 16384)


if __name__ == "__main__":
    unittest.main()
