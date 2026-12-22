#!/usr/bin/env bash
# Only program the volatile FPGA configuration. Never select an SPI operation.
set -euo pipefail
cd "$(dirname "$0")/../${1:-build}"
td=$(command -v td)
server_bin="$(dirname "$(readlink -f "$td")")/hwserver"
head -c 250 soc.bit | grep -Fx '# Package: PH1P100SBG484'
head -c 250 soc.bit | grep -Fx '# Design name: soc_top'
grep -q 'Generate file ./soc.bit' synth.log
if grep -E 'ERROR:|CRITICAL-WARNING:' synth.log; then exit 1; fi
for kind in SWNS HWNS; do
    grep -E "^[[:space:]]*$kind: [0-9]+[.][0-9]+ns" timing.rpt
done
"$server_bin" -l | grep -Fx 'List all adapters, count: 1'
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
"$server_bin" -r -f 1 -s "$port" >hwserver.log 2>&1 &
server=$!
cleanup() {
    kill -TERM "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
}
trap cleanup EXIT
listening() { ss -H -ltnp "sport = :$port" | grep -Fq "pid=$server,"; }
for ((i=0; i<50; i++)); do
    if listening; then break; fi
    sleep 0.1
done
listening || { cat hwserver.log; exit 1; }
run_td() {
    printf 'connect_cable -host_name 127.0.0.1:%s -open -time_out 5000\n%s\nexit\n' "$port" "$1" |
        timeout 165 "$td" | tee "$2"
    if grep -q 'ERROR:' "$2"; then exit 1; fi
}
run_td read_device_id id.log
grep -qx 'PH1P100' id.log
run_td 'download -mode jtag -bit ./soc.bit' sram.log
grep -Fq 'finish command "download -mode jtag' sram.log
