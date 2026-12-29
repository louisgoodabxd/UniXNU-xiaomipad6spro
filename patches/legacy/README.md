# Legacy GPU Patches (`metal2vulkan` / `AdrenoMetal`)

`UniXNU/AdrenoMetal` was officially deprecated upstream (`a28c12ee`) in favor of [`UniXNU/NativeMetal`](https://github.com/UniXNU/NativeMetal) (`46e522aa`, direct `AIR -> NIR -> ir3 -> PM4`).

The patches in `adreno-mesa/` and `adreno-metal/` are kept here solely as historical reference when explicitly invoking `--gpu-backend m2v`. They are **not** applied by default.
