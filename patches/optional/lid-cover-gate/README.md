# Opt-In Lid Hall Cover-Attach Gate (`patches/optional/lid-cover-gate/`)

Upstream `UniXNU-sheng @ 989cd27e` includes full `LidClamshell.h` + `TouchLid.h` + DarkWake defer + wake-frame confirmation and supports magnetic folio covers without requiring the pogo keyboard cover to be attached.

Apply `01-lid-hall-cover-gate.patch` (via `patch_unixnu_linux.py --lid-cover-gate`) only if stray magnets or bare-tablet handling trigger unwanted lid-closed blanking on your unit.
