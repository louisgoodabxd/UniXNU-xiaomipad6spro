# Opt-In NativeMetal AIR Cache Sync Gate (`patches/optional/native-metal/`)

`0001-air-cache-skip-sync-fsync.patch` gates `fsync_fd()` and parent-directory `fsync()` in `NativeMetal/cpp/air-to-nir/src/air_cache.cpp` behind `NATIVE_METAL_AIR_CACHE_FSYNC=1` (skipping synchronous flush by default for lower shader-cache store latency).

Apply via `patch_unixnu_linux.py --native-metal-no-fsync` against `UniXNU/NativeMetal @ 46e522aa`.
