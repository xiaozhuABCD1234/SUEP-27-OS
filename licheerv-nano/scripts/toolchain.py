#!/usr/bin/env python3
"""Prepare the PIE-capable RISC-V Linux cross compiler for U-Boot/OpenSBI."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(os.environ.get("TOOLCHAIN_DIR", ROOT / "build" / "tools"))
DOWNLOADS = ROOT / "build" / "downloads"
GCC = TOOLS / "usr/bin/riscv64-linux-gnu-gcc"
PACKAGES = (
    "binutils-riscv64-linux-gnu",
    "gcc-13-riscv64-linux-gnu",
    "cpp-13-riscv64-linux-gnu",
    "libgcc-13-dev-riscv64-cross",
    "gcc-riscv64-linux-gnu",
    "cpp-riscv64-linux-gnu",
)


def works() -> bool:
    if not GCC.exists():
        return False
    return subprocess.run([str(GCC), "--version"], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def main() -> int:
    if works():
        print(f"Using existing RISC-V Linux toolchain in {TOOLS}")
        return 0
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    debs = []
    for package in PACKAGES:
        matches = sorted(DOWNLOADS.glob(f"{package}_*.deb"))
        if not matches:
            if not shutil.which("apt-get"):
                raise SystemExit(f"missing {package}: install it or place its .deb in {DOWNLOADS}")
            print(f"Downloading {package}")
            subprocess.run(["apt-get", "download", package], cwd=DOWNLOADS, check=True)
            matches = sorted(DOWNLOADS.glob(f"{package}_*.deb"))
        if not matches:
            raise SystemExit(f"could not obtain a package for {package}")
        debs.extend(matches)
    if not shutil.which("dpkg-deb"):
        raise SystemExit("dpkg-deb is required to unpack the toolchain")
    TOOLS.mkdir(parents=True, exist_ok=True)
    for deb in debs:
        print(f"Extracting {deb.name}")
        subprocess.run(["dpkg-deb", "-x", str(deb), str(TOOLS)], check=True)
    if not works():
        raise SystemExit(f"toolchain unpacked but {GCC} does not run")
    print(f"RISC-V Linux toolchain ready in {TOOLS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
