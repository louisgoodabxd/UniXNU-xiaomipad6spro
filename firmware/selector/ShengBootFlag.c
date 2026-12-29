/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/** @file
  Sheng tri-boot flag writer for UniXNULib (FD side of selector.c/bootflag.h).
  Staged into UniXNULib by tooling/firmware/apply_uefi_patches.py; not part
  of the bare-metal selector build. Flag byte: SPMI SDAM PPID 0x071 offset
  0x49; ABL restart reason at 0x48. Reads on the EE0 observer channel,
  writes on the owner channel of an EE0-owned APID. A byte that is not
  ours is never overwritten; every write is read back before success.
**/
#include "Internal.h"
#include "ShengBootFlag.h"

#define SHENG_CORE   0x0C400000UL
#define SHENG_CNFG   0x0C42D000UL
#define SHENG_OBS    0x0C440000UL
#define SHENG_CHNL   0x0C500000UL
#define SHENG_DONE   0x1u
#define SHENG_ERRORS 0xEu
#define SHENG_POLLS  5000

typedef struct {
  UINT32   Apid;
  UINT32   Owner;
  BOOLEAN  Found;
} SHENG_SPMI_APID_INFO;
STATIC
EFI_STATUS
ShengSpmiWaitDone (
  IN volatile UINT32  *Channel
  )
{
  UINTN  Poll;

  for (Poll = 0; Poll < SHENG_POLLS; Poll++) {
    UINT32  Status = Channel[0x08 / sizeof (UINT32)];

    if ((Status & SHENG_DONE) != 0) {
      return ((Status & SHENG_ERRORS) != 0) ? EFI_DEVICE_ERROR : EFI_SUCCESS;
    }
    gBS->Stall (1);
  }
  return EFI_TIMEOUT;
}

STATIC
EFI_STATUS
ShengSpmiFindSdam (
  OUT SHENG_SPMI_APID_INFO  *Info
  )
{
  volatile UINT32  *Core;
  volatile UINT32  *Cnfg;
  UINT32           Apids;
  UINT32           Index;

  Info->Found = FALSE;
  Info->Apid  = 0;
  Info->Owner = 0;
  Core        = (volatile UINT32 *)SHENG_CORE;
  Cnfg        = (volatile UINT32 *)SHENG_CNFG;
  if ((Core[0] >> 28) != 7) {
    return EFI_UNSUPPORTED;
  }
  Apids = Core[0x04 / sizeof (UINT32)] & 0x7FFu;
  if ((Apids == 0) || (Apids > 1024)) {
    return EFI_UNSUPPORTED;
  }
  for (Index = 0; Index < Apids; Index++) {
    UINT32  Map = Core[(0x2000 + 4 * Index) / sizeof (UINT32)];

    if ((Map == 0) || ((Map >> 8) & 0xFFFu) != PIANO_BOOTFLAG_PPID) {
      continue;
    }
    if (!Info->Found || (Info->Owner != 0)) {
      Info->Found = TRUE;
      Info->Apid  = Index;
      Info->Owner = Cnfg[Index] & 7u;
    }
    if (Info->Owner == 0) {
      break;
    }
  }
  return Info->Found ? EFI_SUCCESS : EFI_NOT_FOUND;
}

STATIC
EFI_STATUS
ShengSpmiRead8 (
  IN UINT32   Apid,
  IN UINT32   Reg,
  OUT UINT8   *Value
  )
{
  volatile UINT32  *Channel;
  EFI_STATUS       Status;

  Channel = (volatile UINT32 *)(SHENG_OBS +
                                 (0x20UL * (UINT64)Apid));
  Channel[0x00 / sizeof (UINT32)] =
    (1u << 27) | (Reg << 4);
  __asm__ volatile ("dsb sy" ::: "memory");
  Status = ShengSpmiWaitDone (Channel);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  *Value = (UINT8)Channel[0x18 / sizeof (UINT32)];
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ShengSpmiWrite8 (
  IN SHENG_SPMI_APID_INFO  *Info,
  IN UINT32                Reg,
  IN UINT8                 Value
  )
{
  volatile UINT32  *Channel;

  if (Info->Owner != 0) {
    return EFI_ACCESS_DENIED;
  }
  Channel = (volatile UINT32 *)(SHENG_CHNL +
                                 (0x1000UL * (UINT64)Info->Apid));
  Channel[0x10 / sizeof (UINT32)] = Value;
  Channel[0x00 / sizeof (UINT32)] = (Reg << 4);
  __asm__ volatile ("dsb sy" ::: "memory");
  return ShengSpmiWaitDone (Channel);
}

/**
  Boot HyperOS next, and keep HyperOS as the persistent default.

  Applies DEFAULT_ANDROID then ONCE_ANDROID via piano_bootflag_apply()
  (encoded byte 0xA5 from the 0x00 baseline); the selector consumes the
  ONCE bit on the next boot, leaving DEFAULT_ANDROID (0xA4), so following
  cold boots go straight to HyperOS. Hold Vol+ at power-on to flip back
  to this menu. A write whose read-back differs is an error: the caller
  must not reset.
**/
EFI_STATUS
ShengBootFlagAction (
  VOID
  )
{
  SHENG_SPMI_APID_INFO  Info;
  UINT8                 Old;
  UINT8                 Back;
  unsigned int          Wanted;
  unsigned int          Next;
  EFI_STATUS            Status;

  Status = ShengSpmiFindSdam (&Info);
  if (EFI_ERROR (Status)) {
    UniXNULog ("sheng-bootflag: SDAM APID lookup failed\n");
    return Status;
  }
  Status = ShengSpmiRead8 (Info.Apid, PIANO_BOOTFLAG_OFFSET, &Old);
  if (EFI_ERROR (Status)) {
    UniXNULog ("sheng-bootflag: flag read failed\n");
    return Status;
  }
#if defined(SHENG_MENU_FIRST) && SHENG_MENU_FIRST
  if (piano_bootflag_apply (Old, PIANO_REQ_ONCE_ANDROID, &Wanted) != 0) {
    UniXNULog ("sheng-bootflag: byte %02x is not ours, refusing to write\n", Old);
    return EFI_ACCESS_DENIED;
  }
  if (piano_bootflag_apply (Wanted, PIANO_REQ_DEFAULT_MACOS, &Next) != 0) {
    return EFI_DEVICE_ERROR;
  }
#else
  if (piano_bootflag_apply (Old, PIANO_REQ_DEFAULT_ANDROID, &Wanted) != 0) {
    UniXNULog ("sheng-bootflag: byte %02x is not ours, refusing to write\n", Old);
    return EFI_ACCESS_DENIED;
  }
  if (piano_bootflag_apply (Wanted, PIANO_REQ_ONCE_ANDROID, &Next) != 0) {
    return EFI_DEVICE_ERROR;
  }
#endif
  if (((UINT8)Next) == Old) {
    return EFI_SUCCESS;
  }
  Status = ShengSpmiWrite8 (&Info, PIANO_BOOTFLAG_OFFSET, (UINT8)Next);
  if (EFI_ERROR (Status)) {
    UniXNULog ("sheng-bootflag: flag write failed\n");
    return Status;
  }
  Status = ShengSpmiRead8 (Info.Apid, PIANO_BOOTFLAG_OFFSET, &Back);
  if (EFI_ERROR (Status) || (Back != (UINT8)Next)) {
    UniXNULog ("sheng-bootflag: read-back mismatch, not resetting\n");
    return EFI_DEVICE_ERROR;
  }
#if defined(SHENG_MENU_FIRST) && SHENG_MENU_FIRST
  UniXNULog ("sheng-bootflag: %02x -> %02x (HyperOS once, menu default)\n", Old, Back);
#else
  UniXNULog ("sheng-bootflag: %02x -> %02x (HyperOS once + default)\n", Old, Back);
#endif
  return EFI_SUCCESS;
}

/**
  Restart into ABL fastboot: set the bootloader restart reason at 0x48
  (preserving bit 0, exactly as the selector's fastboot road does),
  read back, and only then let the caller reset. The boot flag byte at
  0x49 is left untouched.
**/
EFI_STATUS
ShengFastbootAction (
  VOID
  )
{
  SHENG_SPMI_APID_INFO  Info;
  UINT8                 Old;
  UINT8                 Back;
  UINT8                 Wanted;
  EFI_STATUS            Status;

  Status = ShengSpmiFindSdam (&Info);
  if (EFI_ERROR (Status)) {
    UniXNULog ("sheng-bootflag: SDAM APID lookup failed\n");
    return Status;
  }
  Status = ShengSpmiRead8 (Info.Apid, 0x48, &Old);
  if (EFI_ERROR (Status)) {
    UniXNULog ("sheng-bootflag: restart-reason read failed\n");
    return Status;
  }
  Wanted = (UINT8)((Old & 0x01u) | (0x02u << 1));
  if (Wanted != Old) {
    Status = ShengSpmiWrite8 (&Info, 0x48, Wanted);
    if (EFI_ERROR (Status)) {
      UniXNULog ("sheng-bootflag: restart-reason write failed\n");
      return Status;
    }
  }
  Status = ShengSpmiRead8 (Info.Apid, 0x48, &Back);
  if (EFI_ERROR (Status) || (Back != Wanted)) {
    UniXNULog ("sheng-bootflag: fastboot read-back mismatch\n");
    return EFI_DEVICE_ERROR;
  }
  UniXNULog ("sheng-bootflag: %02x -> %02x (fastboot)\n", Old, Back);
  return EFI_SUCCESS;
}

