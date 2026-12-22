"""Check observable results for each boot, including live-task preemption."""
import argparse
from pathlib import Path
import re

parser = argparse.ArgumentParser()
parser.add_argument("--chapter", type=int, required=True, choices=[3, 4, 5, 6, 7])
parser.add_argument("--boots", type=int, default=1)
parser.add_argument("--fpga", action="store_true")
parser.add_argument("log", type=Path)
args = parser.parse_args()
text = args.log.read_bytes().decode().replace("\r", "")
if any(s in text for s in ("panic", "[sbi] FAIL", "Timeout")):
    raise SystemExit("Boot failed")
header = {3: "[ch3] round robin 1 ms", 4: "[ch4] Sv39", 5: "[ch5] processes", 6: "[ch6] easy-fs RAM disk", 7: "[shell] rCore RV64"}[args.chapter] + "\n"
banner = "[sbi] RV64 -> S\n" if args.fpga else header
logs = text.split(banner)[1:]
if len(logs) != args.boots:
    raise SystemExit(f"Expected {args.boots} boots, saw {len(logs)}")
for log in logs:
    if args.fpga:
        if log.count("[sbi] shutdown OK\n") != 1:
            raise SystemExit("Missing successful shutdown")
        if not log.startswith(header):
            raise SystemExit("Wrong chapter header")
        log = log.split("[sbi] shutdown OK\n")[0][len(header):]
    lines = log.strip().splitlines()
    if args.chapter == 7:
        from dialogue import verify
        verify(log)
        continue
    if args.chapter == 6:
        if lines != [
            "reopen 1301 bytes, EOF, permissions OK", "child exec OK",
            "shared offset and disk exec OK", "truncate and root directory OK",
            "[kernel] init exited 0",
        ]:
            raise SystemExit(f"Filesystem tests failed: {lines}")
        continue
    if args.chapter == 5:
        if lines != [
            "child exec OK", "fork isolation, exec, wait 42 OK",
            "zombies, reuse, orphan adoption OK", "[kernel] init exited 0",
        ]:
            raise SystemExit(f"Process tests failed: {lines}")
        continue
    if args.chapter == 4:
        expected = [f"private {name} OK" for name in "ABCD"] + [
            "fault task=1 cause=15 va=0x400000",
            "fault task=2 cause=13 va=0x80200000",
            "fault task=3 cause=12 va=0x405000",
        ]
        if sorted(lines[:-1]) != sorted(expected) or lines[-1:] != ["[ch4] all tasks retired"]:
            raise SystemExit(f"Isolation checks failed: {lines}")
        continue
    if sorted(lines[:-1]) != [f"worker {name} OK" for name in "ABC"]:
        raise SystemExit(f"Unexpected worker output: {lines}")
    if not re.fullmatch(r"\[ch3\] preemptions( [1-9]\d*){3} yields 3", lines[-1]):
        raise SystemExit("Expected all workers to be preempted")
print(f"PASS ch{args.chapter} ({args.boots} boot(s))")
