#!/usr/bin/env python3
"""Fetch only the pinned boot sources and prebuilt SG2002 DDR initialization."""
from hashlib import sha256
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
base = "https://raw.githubusercontent.com/sophgo/fiptool/master/"
urls = {
    "u-boot-2026.04.tar.bz2": "https://sources.buildroot.net/uboot/u-boot-2026.04.tar.bz2",
    "opensbi-1.7.tar.gz": "https://sources.buildroot.net/opensbi/opensbi-1.7.tar.gz",
    "cv181x.bin": base + "data/fsbl/cv181x.bin",
    "ddr_param.bin": base + "data/ddr_param.bin",
    "fiptool": base + "fiptool",
    "LICENSE": base + "LICENSE",
}
cache = ROOT / "build" / "downloads"
cache.mkdir(parents=True, exist_ok=True)
for line in (ROOT / "boot" / "sources.sha256").read_text().splitlines():
    if not line.strip():
        continue
    digest, name = line.split()
    target = cache / name
    incoming = cache / (name + ".part")
    if target.exists():
        src = target
    else:
        if incoming.exists() and sha256(incoming.read_bytes()).hexdigest() != digest:
            incoming.unlink()
        if not incoming.exists():
            print(f"Downloading {name}", flush=True)
            subprocess.run(["curl", "-fLsS", "--retry", "3", "--connect-timeout", "20",
                            "-o", str(incoming), urls[name]], check=True)
        src = incoming
    actual = sha256(src.read_bytes()).hexdigest()
    if actual != digest:
        raise SystemExit(f"SHA-256 mismatch: {src} ({actual}). Check the source before replacing it.")
    if src == incoming:
        incoming.replace(target)
    print(f"verified {name}")
