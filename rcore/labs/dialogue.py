"""One deterministic UART conversation for QEMU, Verilator and PH1P100."""
import os
import subprocess
import sys

PROMPT = b"rcore$ "
# Input (including a DEL), echoed text and output. End every command with CR.
CASES = [
    (b"help", "help", "help ls cat FILE | write FILE TEXT | echo TEXT | hello child | exit"),
    (b"ls", "ls", "shell\nhello\nchild"),
    (b"write note hello RV64", "write note hello RV64", "saved 10 bytes"),
    (b"cat notx\x7fe", "cat notx\b \be", "hello RV64"),
    (b"hello", "hello", "Hello from user process 2\nexit 0"),
    (b"child", "child", "child exec OK\nexit 42"),
    (b"missing", "missing", "unknown command\nexit 127"),
    (b"exit", "exit", "bye\n[kernel] init exited 0"),
]
COMMANDS = [key + b"\r" for key, _, _ in CASES]


def verify(log):
    expected = "Type help for commands\n" + "".join(
        f"{PROMPT.decode()}{echo}\n{output}\n" for _, echo, output in CASES
    )
    if log != expected:
        raise SystemExit(f"Unexpected shell conversation: {log!r}")


def drive_qemu(command):
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as qemu:
        responses = iter(COMMANDS)
        pending = b""
        while data := os.read(qemu.stdout.fileno(), 4096):
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
            pending += data
            if pending.endswith(PROMPT):
                qemu.stdin.write(next(responses))
                qemu.stdin.flush()
                pending = b""
        return qemu.wait()


if __name__ == "__main__":
    if sys.argv[1] == "hex":
        data = b"".join(COMMANDS)
        if len(data) >= 256:
            raise SystemExit("RTL stimulus too large")
        print(data.ljust(256, b"\0").hex(" "))
    elif sys.argv[1] == "run":
        sys.exit(drive_qemu(sys.argv[2:]))
