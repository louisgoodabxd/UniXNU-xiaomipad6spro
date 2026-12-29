#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Apply Linux portability fixes, board/XNU/GPU patches, and resolved identity onto UniXNU checkouts."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tooling.common import REPO_ROOT, RepoError, deep_merge_dicts, load_toml, write_text_lf
from tooling.config.resolve_profile import resolve_profile

OLD_AEA = """    if platform.system() != 'Darwin':
        raise Error(f'{path.name} is AEA encrypted; decrypting it needs macOS /usr/bin/aea')"""

NEW_AEA = """    if platform.system() != 'Darwin':
        ipsw = tool('ipsw', 'install blacktop/ipsw Linux binary to decrypt .dmg.aea on Linux')
        log(f'ipsw: decrypting {path.name} on Linux via ipsw fw aea')
        result = subprocess.run([ipsw, 'fw', 'aea', str(path), '--output', str(path.parent)], capture_output=True, text=True)
        if result.returncode or not out.is_file():
            raise Error(f'ipsw fw aea failed for {path.name}: {result.stderr.strip()[-300:]}')
        source = json.loads(path.with_suffix(path.suffix + '.json').read_text())
        record.write_text(json.dumps({'member': source.get('member'), 'aea_sha256': source.get('sha256'),
                                      'size': out.stat().st_size, 'sha256': sha256_file(out)}, indent=2) + '\\n')
        return out"""

OLD_VERIFIED_ROOT = """subprocess.run(['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-dynamiclib',
                '-I', ROOT / 'include', '-I', args.openssl_prefix / 'include', ROOT / 'src/verified_root.c',
                ROOT / 'tests/openssl_provider.c', '-L', args.openssl_prefix / 'lib', '-lcrypto', '-o', library], check=True)"""

NEW_VERIFIED_ROOT = """import platform as _pf
if _pf.system() == 'Linux':
    _cc = '/usr/bin/cc' if Path('/usr/bin/cc').is_file() else 'cc'
    subprocess.run([_cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    '-I', ROOT / 'include', '-I', args.openssl_prefix / 'include', ROOT / 'src/verified_root.c',
                    ROOT / 'tests/openssl_provider.c', '-lcrypto', '-o', library], check=True)
else:
    subprocess.run(['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-dynamiclib',
                    '-I', ROOT / 'include', '-I', args.openssl_prefix / 'include', ROOT / 'src/verified_root.c',
                    ROOT / 'tests/openssl_provider.c', '-L', args.openssl_prefix / 'lib', '-lcrypto', '-o', library], check=True)"""


def patch_unixnu_core(core: Path) -> None:
    ipsw_py = core / "scripts/unixnu/ipsw.py"
    if ipsw_py.is_file():
        s = ipsw_py.read_text(encoding="utf-8")
        if NEW_AEA not in s:
            if OLD_AEA not in s:
                raise RepoError(f"Unexpected scripts/unixnu/ipsw.py format at {ipsw_py}")
            write_text_lf(ipsw_py, s.replace(OLD_AEA, NEW_AEA, 1))

    chk_py = core / "kits/VerifiedRoot/tests/check.py"
    if chk_py.is_file():
        c = chk_py.read_text(encoding="utf-8")
        if "_pf.system() == 'Linux'" not in c:
            if OLD_VERIFIED_ROOT not in c:
                raise RepoError(f"Unexpected VerifiedRoot check.py format at {chk_py}")
            write_text_lf(chk_py, c.replace(OLD_VERIFIED_ROOT, NEW_VERIFIED_ROOT, 1))

    # 12/16 GiB RAM window ceiling (upstream UniXNU 8d507ace / DarwinBoot e27fa7b0 already allow up to 16 GiB)
    for rel_p, old_s, new_s, ok_marker in (
        ("drivers/DarwinBoot/DarwinBootPkg/Driver/WindowSize.h", "size <= 0x200000000ULL", "size <= 0x400000000ULL", "size <= 0x340000000ULL"),
        ("scripts/unixnu/devicetree.py", "0x10000000 <= size <= 0x200000000", "0x10000000 <= size <= 0x400000000", "0x10000000 <= size <= 0x340000000"),
    ):
        fp = core / rel_p
        if fp.is_file():
            ft = fp.read_text(encoding="utf-8")
            if new_s not in ft and ok_marker not in ft and old_s in ft:
                write_text_lf(fp, ft.replace(old_s, new_s, 1))


def _apply_git_patch_idempotent(repo_dir: Path, patch_file: Path) -> None:
    chk = subprocess.run(
        ["git", "-c", "safe.directory=*", "-C", str(repo_dir), "apply", "--check", "--whitespace=nowarn", str(patch_file)],
        capture_output=True,
        text=True,
    )
    if chk.returncode == 0:
        subprocess.run(
            ["git", "-c", "safe.directory=*", "-C", str(repo_dir), "apply", "--whitespace=nowarn", str(patch_file)],
            check=True,
        )
        return
    rev = subprocess.run(
        ["git", "-c", "safe.directory=*", "-C", str(repo_dir), "apply", "--reverse", "--check", "--whitespace=nowarn", str(patch_file)],
        capture_output=True,
        text=True,
    )
    if rev.returncode == 0:
        return
    raise RepoError(f"Patch {patch_file.name} failed cleanly check against {repo_dir}: {chk.stderr.strip()}")


def patch_sheng_board(
    device_dir: Path,
    resolved: dict,
    core_dir: Path | None = None,
    *,
    gpu_backend: str = "native",
    lid_cover_gate: bool = False,
    native_metal_no_fsync: bool = False,
) -> None:
    # 1. Apply rebased default board patches cleanly
    for patch_file in sorted((REPO_ROOT / "patches/board").glob("*.patch")):
        _apply_git_patch_idempotent(device_dir, patch_file)

    # 2. Legacy Mesa Turnip + AdrenoMetal patches apply only when explicitly requesting deprecated m2v backend
    if gpu_backend == "m2v":
        for src_dir, rel_dst in (
            (REPO_ROOT / "patches/legacy/adreno-mesa", "patches/adreno-mesa"),
            (REPO_ROOT / "patches/legacy/adreno-metal", "patches/adreno-metal"),
        ):
            if src_dir.is_dir():
                dst_dir = device_dir / rel_dst
                dst_dir.mkdir(parents=True, exist_ok=True)
                for p in src_dir.glob("*.patch"):
                    shutil.copyfile(p, dst_dir / p.name)

    xnu_patch_src = REPO_ROOT / "patches/xnu/01-sheng-deny-exec.patch"
    if xnu_patch_src.is_file() and device_dir.is_dir():
        xnu_dir = device_dir / "patches/xnu-12377"
        xnu_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(xnu_patch_src, xnu_dir / "sheng-deny-exec.patch")
        series_path = xnu_dir / "series"
        if series_path.is_file():
            series_lines = [line.strip() for line in series_path.read_text(encoding="utf-8").splitlines()]
            if "sheng-deny-exec.patch" not in series_lines:
                raw_series = series_path.read_text(encoding="utf-8")
                sep = "" if (not raw_series or raw_series.endswith("\n")) else "\n"
                write_text_lf(series_path, raw_series + sep + "sheng-deny-exec.patch\n")

    # 3. Optional lid-hall cover gate (opt-in so smart-folio covers stay supported by default)
    if lid_cover_gate:
        _apply_git_patch_idempotent(device_dir, REPO_ROOT / "patches/optional/lid-cover-gate/01-lid-hall-cover-gate.patch")

    # 4. Optional NativeMetal AIR cache fsync gate (skip fsync unless NATIVE_METAL_AIR_CACHE_FSYNC=1)
    if native_metal_no_fsync and core_dir is not None:
        nm_dir = core_dir / "drivers/NativeMetal"
        if (nm_dir / ".git").exists() or (nm_dir / "cpp/air-to-nir/src/air_cache.cpp").is_file():
            _apply_git_patch_idempotent(nm_dir, REPO_ROOT / "patches/optional/native-metal/0001-air-cache-skip-sync-fsync.patch")

    # 5. Legacy AWDL probe & camera scaffolding are superseded upstream by awdl=1 (WifiAwdl.cpp) and QcomCamera (cam=1).
    if resolved["macos"].get("awdl_probe"):
        print("NOTE: patches/optional/awdl-probe is superseded by upstream UniXNU-sheng awdl=1 (WifiAwdl.cpp); skipped.", file=sys.stderr)
    if int(resolved["macos"].get("camera_mode", 0)) > 0:
        print("NOTE: patches/optional/camera is superseded by upstream drivers/QcomCamera (cam=1); not overwriting CameraProbe.cpp.", file=sys.stderr)

    # 5. Patch ShengUfs RootLayout.h (and NativeUfs if present) for dual/tri-boot (`macos` instead of `userdata`)
    st = resolved["storage"]
    if st["mode"] in ("dualboot", "triboot"):
        root_layout = device_dir / "drivers/ShengUfs/RootLayout.h"
        if root_layout.is_file():
            rtxt = root_layout.read_text(encoding="utf-8")
            old_w = 'static const char wanted[] = "userdata";'
            new_w = f'static const char wanted[] = "{st["macos_part_label"]}";'
            if new_w not in rtxt and old_w in rtxt:
                write_text_lf(root_layout, rtxt.replace(old_w, new_w, 1))
        if core_dir is not None:
            native_ufs = core_dir / "drivers/NativeUfs/src/NativeUfs.cpp"
            if native_ufs.is_file():
                txt = native_ufs.read_text(encoding="utf-8")
                want = f'"{st["macos_part_label"]}"'
                if want not in txt and '"userdata"' in txt:
                    write_text_lf(native_ufs, txt.replace('"userdata"', want))

    # 6. Merge resolved board.override.toml cleanly into device/board.toml
    board_path = device_dir / "board.toml"
    if board_path.is_file():
        from tooling.config.resolve_profile import emit_resolved_artifacts

        tmp_out = REPO_ROOT / "out" / "resolved"
        paths = emit_resolved_artifacts(resolved, tmp_out)
        override_tbl = load_toml(paths["board_override"])
        board_tbl = load_toml(board_path)
        merged = deep_merge_dicts(board_tbl, override_tbl)
        import json as _json
        write_text_lf(device_dir / ".resolved-board.json", _json.dumps(merged, indent=2) + "\n")
        # Append clean explicit override block at EOF of board.toml (TOML last-key-wins on tables is tricky,
        # so copy board.override.toml alongside for unixnu build scripts / explicit profile apply).
        shutil.copyfile(paths["board_override"], device_dir / "board.override.toml")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--unixnu", type=Path, required=True, help="Path to fetched UniXNU core repo")
    ap.add_argument("--device", type=Path, required=True, help="Path to fetched UniXNU-sheng device repo")
    ap.add_argument("--config", type=Path, default=None)
    ap.add_argument("--gpu-backend", choices=["native", "m2v"], default="native")
    ap.add_argument("--lid-cover-gate", action="store_true", help="Apply opt-in lid Hall cover-attach gate")
    ap.add_argument("--native-metal-no-fsync", action="store_true", help="Apply opt-in NativeMetal AIR cache fsync gate")
    args = ap.parse_args(argv)

    resolved = resolve_profile(config_path=args.config)
    patch_unixnu_core(args.unixnu)
    patch_sheng_board(
        args.device,
        resolved,
        core_dir=args.unixnu,
        gpu_backend=args.gpu_backend,
        lid_cover_gate=args.lid_cover_gate,
        native_metal_no_fsync=args.native_metal_no_fsync,
    )
    print(
        f"PATCHED OK: core={args.unixnu} device={args.device} "
        f"serial={resolved['identity']['serial_number']} wifi_mac={resolved['identity']['wifi_mac_hex']} "
        f"ram={resolved['hardware']['ram_gb']}G mode={resolved['storage']['mode']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
