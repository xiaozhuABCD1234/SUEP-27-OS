"""Check observable results for each boot, including live-task preemption."""
import argparse
from pathlib import Path
import re

parser = argparse.ArgumentParser()
parser.add_argument("--chapter", type=int, required=True, choices=[3])
parser.add_argument("--boots", type=int, default=1)
parser.add_argument("--fpga", action="store_true")
parser.add_argument("log", type=Path)
args = parser.parse_args()
text = args.log.read_text().replace("\r", "")
if any(s in text for s in ("panic", "[sbi] FAIL", "Timeout")):
    raise SystemExit("Boot failed")
banner = "[sbi] RV64 -> S\n" if args.fpga else "[ch3] round robin 1 ms\n"
logs = text.split(banner)[1:]
if len(logs) != args.boots:
    raise SystemExit(f"Expected {args.boots} boots, saw {len(logs)}")
for log in logs:
    if args.fpga:
        if log.count("[sbi] shutdown OK\n") != 1:
            raise SystemExit("Missing successful shutdown")
        log = log.split("[sbi] shutdown OK\n")[0].removeprefix("[ch3] round robin 1 ms\n")
    lines = log.strip().splitlines()
    if sorted(lines[:-1]) != [f"worker {name} OK" for name in "ABC"]:
        raise SystemExit(f"Unexpected worker output: {lines}")
    if not re.fullmatch(r"\[ch3\] preemptions( [1-9]\d*){3} yields 3", lines[-1]):
        raise SystemExit("Expected all workers to be preempted")
print(f"PASS ch{args.chapter} ({args.boots} boot(s))")
