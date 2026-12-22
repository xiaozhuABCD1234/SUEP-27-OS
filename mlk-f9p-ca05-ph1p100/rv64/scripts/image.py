"""Pack prelinked images as little-endian 64-bit BRAM words."""
import pathlib
import struct
import subprocess
import sys

prefix, kernel, out = sys.argv[1:]
out = pathlib.Path(out)


def pack(elf, name, base, size):
    symbols = {}
    for line in subprocess.check_output([prefix + "nm", elf], text=True).splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[2] in ("_start", "ekernel"):
            symbols[fields[2]] = int(fields[0], 16)
    if symbols["_start"] != base:
        sys.exit(f"{name}: expected _start at {base:#x}")
    if name == "kernel" and symbols["ekernel"] > base + size:
        sys.exit("Kernel including stack and .bss exceeds 128 KiB")
    binary = out / (name + ".bin")
    subprocess.run([prefix + "objcopy", "-O", "binary", elf, binary], check=True)
    data = binary.read_bytes()
    if not 0 < len(data) <= size:
        sys.exit(f"{name}: invalid size {len(data)}")
    with (out / (name + ".hex")).open("w") as f:
        for word, in struct.iter_unpack("<Q", data.ljust(size, b"\0")):
            print(f"{word:016x}", file=f)


pack(out / "sbi.elf", "sbi", 0x80000000, 4096)
pack(kernel, "kernel", 0x80200000, 128 * 1024)
