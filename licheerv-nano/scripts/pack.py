#!/usr/bin/env python3
"""Build a LicheeRV Nano FIP without modifying the vendor copy."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
vendor = ROOT / "build" / "downloads" / "fiptool"
patched = ROOT / "build" / "fiptool-local.py"
text = vendor.read_text()
default_run = "('BLCP_2ND_RUNADDR', p32(0x83F40000)),"
fixed_run = "('BLCP_2ND_RUNADDR', p32(0x8FE00000)),"
# Keep the vendor tool otherwise untouched, but make sure the secondary-core
# entry actually moved to the reserved RVOS slot.
if text.count(default_run) != 1:
    raise SystemExit("unexpected fiptool layout: cannot patch BLCP_2ND_RUNADDR")
text = text.replace(default_run, fixed_run)
patched.write_text(text)
patched.chmod(0o755)
cmd = [sys.executable, str(patched),
       "--fsbl", str(ROOT / "build" / "downloads" / "cv181x.bin"),
       "--ddr_param", str(ROOT / "build" / "downloads" / "ddr_param.bin"),
       "--rtos", str(ROOT / "build" / "rvos.bin"),
       "--opensbi", str(ROOT / "build" / "fw_dynamic.bin"),
       "--uboot", str(ROOT / "build" / "ub" / "u-boot.bin"),
       str(ROOT / "build" / "fip.bin")]
subprocess.run(cmd, check=True)
