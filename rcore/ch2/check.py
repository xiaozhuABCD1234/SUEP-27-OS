"""Check every chapter 2 application, including traps followed by recovery."""
import argparse
from pathlib import Path
import re


def check(output, fpga=False, boots=1):
    text = re.sub(rb"\x1b\[[0-9;]*m", b"", output).replace(b"\r", b"")
    if b"Panicked" in text or b"[sbi] FAIL" in text:
        raise SystemExit("Kernel/user panic or SBI failure")
    parts = text.split(b"[kernel] Hello, world!\n")
    if boots < 1 or len(parts) != boots + 1:
        raise SystemExit(f"Expected {boots} kernel boot(s)")
    if fpga and text.count(b"[sbi] RV64 -> S\n") != boots:
        raise SystemExit("Missing or duplicate firmware banner")
    exited = "[kernel] Application exited with code 0"
    illegal = "[kernel] IllegalInstruction in U mode, app terminated."
    warning = "Kernel should kill this application!"
    expected = [
        "[kernel] Loading app_0", "Hello, world!", exited,
        "[kernel] Loading app_1",
        "Into Test store_fault, we will insert an invalid store operation...",
        warning, "[kernel] StoreAccessFault in U mode, app terminated.",
        "[kernel] Loading app_2",
        *(f"3^{i}={pow(3, i, 10007)}(MOD 10007)" for i in range(10000, 100001, 10000)),
        "Test power OK!", exited,
        "[kernel] Loading app_3", "Try to execute privileged instruction in U Mode",
        warning, illegal,
        "[kernel] Loading app_4", "Try to access privileged CSR in U Mode",
        warning, illegal, "All applications completed!",
    ]
    if fpga:
        expected.append("[sbi] shutdown OK")
    for index, part in enumerate(parts[1:], 1):
        if fpga and not parts[index - 1].endswith(b"[sbi] RV64 -> S\n"):
            raise SystemExit(f"Boot {index}: missing SBI entry")
        lines = part.decode("utf-8").splitlines()
        if "[kernel] num_app = 5" not in lines or "[kernel] Loading app_0" not in lines:
            raise SystemExit(f"Boot {index}: missing app table or first app")
        actual = lines[lines.index("[kernel] Loading app_0"):]
        for i, line in enumerate(expected):
            if i >= len(actual) or actual[i] != line:
                raise SystemExit(f"Boot {index}: expected {line!r}, got {actual[i:i+1]}")
        if any(line.startswith(("[kernel]", "[sbi] shutdown")) for line in actual[len(expected):]):
            raise SystemExit(f"Boot {index}: unexpected trailing output")
    print(f"PASS: rCore ch2 x{boots}, 5 apps, 2 exits, 1 store fault, 2 illegal instructions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("--fpga", action="store_true")
    parser.add_argument("--boots", type=int, default=1)
    args = parser.parse_args()
    check(args.log.read_bytes(), args.fpga, args.boots)
