# Patch Series Catalog (Updated 2026-12-29)

All repository deltas against the pinned upstream checkouts (`pins.toml`) are maintained as clean, modular patches that apply cleanly with `git apply --check --whitespace=error` in GitHub Actions CI.

---

## Default Board Series (`patches/board/`, applied onto `UniXNU-sheng @ 989cd27e`)

| Patch | Targets | Summary |
|---|---|---|
| `01-board-storage-appex.patch` | `board.toml` | Rebased 8-location arm64e binary text fixups for `Storage.appex` (`System Settings -> Storage`) with zero personal serials/MACs. |
| `02-make-sheng-adt-16g-guard.patch` | `scripts/make-sheng-adt.py` | Raises `--owned-memory-size` cap from 8 GiB (`0x200000000`) to 16 GiB (`0x400000000`), matching `UniXNU/scripts/unixnu/devicetree.py` and `DarwinBoot/WindowSize.h`. |
| `03-sparse-delta-alias-guard.patch` | `scripts/make-sparse-delta.py`, `scripts/check-sparse-delta.py` | Rejects aliased input/output files (`samefile`) before opening output for write, plus 6 unit tests. |
| `04-thermal-reject-invalid-mmio.patch` | `package/ThermalProbe.h` | Rejects `0xffffffff` bus-error TSENS MMIO words and out-of-range temperatures outside `[-40, 150] °C` in `thermal_pick()`. |
| `05-keyboard-cover-lp64-withnumber.patch` | `package/KeyboardCover.cpp` | Uses `static_cast<uint64_t>(0)` instead of `0ULL` in `OSNumber::withNumber()` so Linux x86_64 LP64 Clang host tests compile unambiguously. |

### Retired Board Patches (Absorbed / Superseded Upstream)

The following earlier `patches/board/01..07` patches from the 2026-12-04 baseline were superseded by `UniXNU/UniXNU-sheng @ 989cd27e` and `UniXNU/UniXNU @ 8d507ace`:

- Old `01-audio-low-latency.patch` -> Upstream `SafetyOffset` + `audio-lead` + 8-speaker Dolby DAP / CS35L43 HALO DSP HAL.
- Old `02-qcomiris-vthost-stability.patch` -> Moved to `drivers/QcomIris` submodule (H.264/HEVC/VP9/AV1 hardware decode).
- Old `03-smc-standin.patch` -> Superseded by upstream platform power/thermal stack.
- Old `04-power-thermal-cpufreq-battery.patch` -> Superseded by upstream dual-gauge battery, PD/MiPPS, `ThermalPolicy.h`, GPU DCVS (`0xffffffff` guard kept as `04-thermal-reject-invalid-mmio.patch`).
- Old `05-boot-watchdog-vmm-hide-and-campo.patch` -> Upstream `BootWatchdogPolicy.c` now carries the full `vmm-hide` list (`ControlCenter`, `wifip2pd`, `Weather`, `WeatherWidget`, `WindowServer`, etc.), `acm_fastsim=1`, and does not disable `com.apple.campo`.
- Old `06-wifi-events-rodata-and-wifip2pd-grant.patch` -> Superseded by upstream `WifiAwdl.cpp`, `awdl=1`, working AirDrop (Everyone only), and `Ath12kWifi @ 247804bd`.
- Old `07-lid-hall-gate.patch` -> Upstream now includes `LidClamshell.h` + `TouchLid.h` + DarkWake defer + wake-frame confirmation. Rebased as opt-in `patches/optional/lid-cover-gate/` so magnetic folio covers continue working by default.

---

## XNU Kernel Series (`patches/xnu/`)

| Patch | Targets | Summary |
|---|---|---|
| `01-sheng-deny-exec.patch` | `bsd/kern/kern_exec.c` | Weak hook `sheng_deny_exec_path()` allowing clean kernel-level execution gating for unsupported background daemons without modifying read-only APFS root files (`xnu @ ac9718fb`). |

---

## Optional Series (`patches/optional/`)

- [`patches/optional/lid-cover-gate/`](optional/lid-cover-gate/README.md): Opt-in lid Hall cover-attach gate (`lid_clamshell_effective()`), verified against `UniXNU-sheng @ 989cd27e`.
- [`patches/optional/native-metal/`](optional/native-metal/README.md): Opt-in `NATIVE_METAL_AIR_CACHE_FSYNC=1` gate for `NativeMetal @ 46e522aa`.
- [`patches/optional/awdl-probe/`](optional/awdl-probe/README.md): Historical reference (superseded upstream by `awdl=1` / `WifiAwdl.cpp`).
- [`patches/optional/camera/`](optional/camera/README.md): Historical Stage-1 reference (superseded upstream by `drivers/QcomCamera` / `cam=1`).

---

## Legacy Archived Series (`patches/legacy/`)

[`patches/legacy/`](legacy/README.md) retains deprecated `adreno-mesa/` and `adreno-metal/` (`metal2vulkan` / Turnip) patches solely for `--gpu-backend m2v` fallback history. Mainline builds use `UniXNU/NativeMetal @ 46e522aa` directly.
