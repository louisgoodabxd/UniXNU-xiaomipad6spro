# Hardware & System Status (`sheng` / Xiaomi Pad 6S Pro, SM8550)

Target OS build: **macOS 27.3 (`26C5035r`, XNU 12377)** paired with **Debian Linux** and **stock HyperOS** on `slot a` (`boot_a`).

## Legend

- ✅ **Verified (Installed)** — Built cleanly, passed automated gates, and verified in persistent cold-boot `boot_a` usage on hardware.
- 🟡 **Experimental / Opt-In / Partial** — Scaffolding or partial bringup exists; either gated behind an opt-in config toggle, tested only in RAM boot, or missing upper-layer daemons.
- ❌ **Unsupported / Hardware-Limited** — Hardware or cryptographic silicon boundaries prevent support.

---

## Detailed Subsystem Matrix

| Area | Feature | Status | Implementation & Verification Scope |
|---|---|---|---|
| **Boot & Storage** | Persistent 3-OS cold boot (`boot_a`) | ✅ Verified (Installed) | `firmware/selector/selector.c` + `PIANO-UEFI-SEL1` + SPMI SDAM `0x7149`/`0x7148` |
| **Boot & Storage** | Open-source UEFI UFS block access (`SHENG_VENDOR_HW=0`) | ✅ Verified (Installed) | `firmware/drivers/ShengUfsBlockIoDxe/ShengUfsBlockIoDxe.c` (apps_smmu stream `0x60`) |
| **Boot & Storage** | Hardware Vol-Up HyperOS bypass / Vol-Down Fastboot | ✅ Verified (Installed) | 4-sample debounced SPMI button poll in pre-UEFI selector |
| **Boot & Storage** | Unified UEFI menu (`action` tags, custom logo/splash) | ✅ Verified (Installed) | `tooling/firmware/apply_uefi_patches.py` (Stage 2b + Stage 3 unified `TypeTag`) |
| **Boot & Storage** | Persistent `macos` partition (`SHNGROOT` v2 + APFS Data) | ✅ Verified (Installed) | Protected dual/tri-boot layout (`NativeUfs` / `ShengUfs` `RootLayout.h` -> `macos`) |
| **Boot & Storage** | System Settings -> Storage reporting (`Storage.appex`) | ✅ Verified (Installed) | 8 arm64e slice fixups in `board.override.toml` / `patches/board/01-board-storage-appex.patch` (rebased on `989cd27e`) |
| **Build Pipeline** | Zero-macOS / Zero-Xcode Linux `SHNGROOT` v2 rootfs | ✅ Verified | `blacktop/ipsw` (`ipsw fw aea`) + pure-Python `udif.py` + `lzfse` + Linux ELF `VerifiedRoot` |
| **Build Pipeline** | Zero-macOS Linux GPU / Metal / Audio / XNU / UEFI build | ✅ Verified | `cctools-port 1030.6.3-ld64-956.6` + `lld-24` + `sign_macho.py` (16 KiB default, 4 KiB shim) + `toolchain` wrappers |
| **Kernel Page Size** | 16 KiB CPU / 4 KiB GPU hybrid (`sheng_macos_defconfig`) | ✅ Upstream Default (`989cd27e`) | `CONFIG_XNU_ARM64_16K_PAGES=y`, `CONFIG_XNU_NATIVE_CS_HASH_CACHE=n`, `pageSize=14` (UFS LBA & `ArmSmmu4K` stay `4096` B) |
| **Memory** | 12 GiB LPDDR5x SKU (`0x280000000` owned window) | ✅ Verified (Installed) | `configs/profiles/ram-12g.toml`, `kern.maxvnodes = 163840`, optional `ShengInitrd` |
| **Memory** | 8 GiB & 16 GiB LPDDR5x SKUs | 🟡 Community / Opt-In | Parameterized in `ram-8g.toml` (`78848` vnodes) & `ram-16g.toml` (`0x340000000` within `13 GiB` DarwinBoot ceiling); awaiting per-SKU unit feedback |
| **Input** | Open-source UEFI Magnetic Keyboard Cover (`ShengCoverKeyboardDxe`) | ✅ Verified (Installed) | Polled 1 MHz GENI I2C9 (`QUP2 SE1`), `/EFI/UniXNU/MCU_Upgrade.bin`, multi-instance `ConIn`, macOS handoff `stage=7 err=0 i2c_fail=0` |
| **Input** | macOS Magnetic Keyboard Cover + Precision Touchpad | ✅ Verified (Installed) | WN8030 QTEE/MCU auth + lone-contact touchpad smoothing |
| **Input** | Lid Hall Sensor cover-attach gating (opt-in) | 🟡 Opt-In (`patches/optional/lid-cover-gate/`) | Upstream `989cd27e` includes `LidClamshell.h` + `TouchLid.h` + DarkWake defer (supports magnetic folio covers by default); optional cover-attach gate rebased for bare-tablet stray-magnet suppression |
| **Display & GPU** | Internal Panel 3048x2032 120 Hz + External DP Alt Mode | ✅ Verified (Upstream `989cd27e`) | DPU 9.0 4-layer scanout, UBWC 4.0, HW VSync (`dpu-vblank=1`), USB-C DP Alt Mode (`dp=3`) |
| **Display & GPU** | Adreno 740 Metal (`NativeMetal @ 46e522aa`) | ✅ Verified (Upstream Mainline) | Direct `AIR -> NIR -> ir3 -> PM4` (zero Turnip/`metal2vulkan`; legacy `AdrenoMetal` archived) |
| **Audio & Media** | 8-speaker Dolby/CS35L43 ADSP Audio + 4-mic SoundWire | ✅ Verified (Upstream `989cd27e`) | Upstream low-latency audio HAL |
| **Audio & Media** | QcomIris H.264 / HEVC / VP9 / AV1 Hardware Decode | ✅ Verified (Upstream `d037ff98`) | `drivers/QcomIris` submodule |
| **Audio & Media** | QcomIris H.264 / HEVC Hardware Encode | 🟡 Partial / Dormant | Latent encoder paths inside `VtHost.cpp`; VideoToolbox encoder inventory (`E2+`) tracked in [`docs/TODO.md`](TODO.md) |
| **Power & Thermal** | AppleSMC Stand-In (`MSHP=1`, HighPowerMode) + Thermal Guard | ✅ Verified | `patches/board/03-smc-standin.patch` + `patches/board/04-power-thermal-cpufreq-battery.patch` (`0xffffffff` sentinel reject) |
| **Power & Thermal** | UEFI/macOS `Power off` shutdown | ✅ Verified (Unplugged) | Clean PMIC cold shutdown when USB-C cable is disconnected (Qualcomm PMIC VBUS auto-reboots when powered over USB-C) |
| **Power & Thermal** | `platform-sleep` full S2R suspend/wake | ❌ Disabled (`0`) | Disabled by default because DarkWake/sleep loops enter fastboot after ~7 cycles; tracked in [`docs/TODO.md`](TODO.md) |
| **Wireless & UX** | WCN7850 Wi-Fi (`ath12k` + `ShengEthernet`) | ✅ Verified (Installed) | Compile-time FNV-1a matched `/chosen/mac-address-wifi0` eliminates 5 s MobileGestalt stalls + `wpa_supplicant` + BPF tap |
| **Wireless & UX** | QCA WCN7850 Bluetooth (`UART14` `0x898000`) | ✅ Verified (Installed) | SMMU bypass DMA (`bluetoothd` patched in addon) |
| **Wireless & UX** | Dock `Apps.app` / Spotlight AI (`com.apple.campo`) + Quiet `rapportd` | ✅ Verified (Installed) | `05-boot-watchdog-vmm-hide-and-campo.patch` + `tooling/macos/disable-local-network-prompt.sh` |
| **Ecosystem** | Apple Continuity ("Apple 全家桶" — AirDrop, Handoff, Sidecar, AirPlay, iCloud) | 🟡 Partial / In Progress | Detailed breakdown in [`docs/APPLE-CONTINUITY-TODO.md`](APPLE-CONTINUITY-TODO.md) |
| **Peripherals** | Rear `S5KJN1` & Front `OV32D40` Cameras | 🟡 Opt-In (`sheng-camera=1\|2`) | `patches/optional/camera/` MMCX/CAMCC/CCI Stage-1 probe only; CSI-2/ISP/CMIOExtension tracked in [`docs/TODO.md`](TODO.md) |
| **Peripherals** | Xiaomi Focus Stylus / Apple Silicon SEP (FaceTime, iMessage activation) | ❌ Unsupported | No open stylus protocol stack / no physical Apple Silicon SEP factory keys |
