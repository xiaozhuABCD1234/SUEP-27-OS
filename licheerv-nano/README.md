# LicheeRV Nano 双核 AMP 移植（rCore + RVOS）

本目录是 Sipeed LicheeRV Nano（SG2002）的独立双核 AMP 移植工程。大核 C906B（1 GHz）运行 rCore（S + U 态、Sv39、进程、RAM 文件系统、用户态 Shell），小核 C906L（700 MHz）运行 RVOS（M 态、500 ms 机器定时器抢占、双任务）；启动链保留 U-Boot，通过一根 UART0 串口使用 Shell，并用片上 Mailbox 查询小核状态。原 FPGA 工程（`rcore/`、`mlk-f9p-ca05-ph1p100/` 等）保持独立，不受本目录影响。

## 当前状态

已在本机（x86_64 Ubuntu 24.04，Rust 1.92.0，`riscv64-unknown-elf-gcc` 13.2.0，QEMU 8.2.2）完成并验证：

- U-Boot 2026.04、OpenSBI 1.7、rCore Shell、RVOS 以及 `build/fip.bin`、`build/rcore.itb` 可从干净目录重新构建。
- `make check` 检查通过：ELF 入口与 program header 范围、DTB memory / reserved-memory、FIP param1/param2 校验和、RVOS/OpenSBI/U-Boot 载荷和加载/运行地址、FIT load/entry/hash、U-Boot bootcmd 与 FIT 缓冲区地址。
- `make qemu` 通过：rCore Shell（`ls`、`rvos`、`hello`、`write`、`cat`、`child`）、Mailbox 的 RUNNING / FAULT / 停止更新 / 不可用分支、RVOS 独立运行与抢占计数持续增长。
- `make selftest` 通过：rCore 第 3–6 章回归（定时器抢占、Sv39 隔离、进程管理、RAM 文件系统）。

尚未执行、需接入开发板后核对：

- 实板双核冷启动、串口日志、Shell 文件操作、子进程执行和 RVOS 抢占计数增长。

本机目前只识别到安路 FPGA 下载器 `/dev/ttyUSB1`，没有 Nano 的 USB 串口和 TF 卡读写器。因此源码、镜像和 QEMU 验证已完成，实板结果以接入开发板后的串口记录为准；在完成实板测试前，不应把 QEMU 结果当作上板结果。

## 目录结构

```text
licheerv-nano/
├── Makefile
├── README.md
├── boot/
│   ├── firmware.mk        # U-Boot / OpenSBI / DTB / FIP / FIT 规则
│   ├── nano.dtsi          # 254 MiB memory、RVOS reserved-memory、CLINT 兼容串
│   ├── rcore.its.S        # rCore FIT 镜像描述
│   ├── sources.sha256     # 启动固件来源与 SHA-256
│   └── fiptool.LICENSE    # Sophgo fiptool 及 vendor 数据许可
├── common/
│   ├── layout.h           # 物理地址与两核共享常量（汇编、C、链接脚本共用）
│   └── mailbox.h          # 32 位 Mailbox ABI
├── rcore/                 # rCore 实验内核第 7 章的独立副本 + 板级补丁
│   ├── os/                # S 态内核：Sv39、进程、RAM 磁盘、Mailbox
│   └── user/              # U 态程序：shell、hello、child 及各章回归程序
├── rvos/                  # 小核 M 态内核（RV64IMAC，BSD-2-Clause）
│   ├── entry.S            # 启动与 64 位上下文保存/恢复
│   ├── rvos.c             # 双任务、500 ms 定时器、Mailbox 发布
│   ├── link.ld.S          # 链接到 0x8FE00000，预留 2 MiB
│   └── LICENSE
├── scripts/
│   ├── fetch.py           # 下载并校验固定版本的启动源码
│   ├── toolchain.py       # 准备 build/tools 下的 riscv64-linux-gnu-
│   ├── pack.py            # 生成 FIP，修正小核运行地址
│   ├── check_image.py     # 镜像结构、地址、校验和与哈希检查
│   ├── console.py         # UART0 115200 8N1 串口终端
│   ├── clean.py           # 清理 build 与旧构建目录
│   ├── qemu_test.py       # Shell + Mailbox AMP smoke test
│   ├── qemu_fault.py      # FAULT / 不可用 Mailbox 分支
│   ├── qemu_rvos.py       # RVOS 独立运行与抢占计数增长
│   └── qemu_selftest.py   # rCore 第 3–6 章回归
└── build/                 # 编译产物（.gitignore；不提交）
```

## 启动链与内存布局

```text
BootROM
  └─ fip.bin ── FSBL (vendor cv181x.bin) ── 初始化 DDR
        ├─ 小核 C906L：BLCP_2ND (rvos.bin) 加载/运行于 0x8FE00000 → RVOS
        └─ 大核 C906B：OpenSBI 1.7 @0x80000000 → U-Boot 2026.04 @0x80200000
                                                       ├─ BOOTDELAY=3，可串口打断
                                                       └─ fatload mmc 0:1 0x81000000 rcore.itb
                                                          → bootm → rCore @0x80200000
```

- `fip.bin` 由 `scripts/pack.py` 调用 Sophgo 官方 `fiptool` 生成；只把默认小核运行地址 `0x83F40000` 改为 `0x8FE00000`（`build/rvos.bin` 链接地址）。
- `build/nano.dtb` 由 U-Boot 构建时通过 `DEVICE_TREE_INCLUDES` 合并 `boot/nano.dtsi`，再用于 OpenSBI 的 `FW_FDT_PATH`。OpenSBI 会把内嵌 DT 搬到 FSBL 传入的 FDT 地址，再交给 U-Boot，因此 U-Boot 看到的内存上限是 254 MiB 且 RVOS 区域标记为 `no-map`。
- U-Boot 初始入口为 `0x80200000`，重定位到 254 MiB 以内，不会覆盖 `0x8FE00000` 起的 RVOS；启动命令固定为 `fatload mmc 0:1 0x81000000 rcore.itb; bootm 0x81000000`。
- `rcore.itb` 的 kernel load/entry 均为 `0x80200000`，`os = "linux"`，由 U-Boot 按 RISC-V Linux 启动约定传入 hartid 和 FDT 地址；rCore 不使用传入的 DT。

| 区域 | 地址 | 大小/说明 |
| --- | --- | --- |
| DDR | `0x80000000` | 256 MiB；U-Boot 可见 254 MiB |
| OpenSBI 1.7 | `0x80000000` | `fw_dynamic.bin`，约 273 KB；FSBL 传入的 FDT 地址为 `0x80080000` |
| U-Boot 初始入口 | `0x80200000` | 重定位后低于 `0x8FE00000` |
| rCore | `0x80200000`–`0x8021E8B0` | kernel + BSS 末尾，必须低于页表区 `0x80230000` |
| rCore 页表与用户帧 | `0x80230000`–`0x80256FFF` | 4 个任务根表 + 共享页表/帧；恒等映射上限 `0x80260000` |
| FIT 加载缓冲区 | `0x81000000` | `rcore.itb`（约 42 KB）由 `fatload` 读入 |
| RVOS | `0x8FE00000`–`0x8FFFFFFF` | 独占 2 MiB；`reserved-memory` 标 `no-map`；链接脚本断言结束不超过 `0x90000000` |
| 片上 Mailbox | `0x01900400` | 12 个使用中的 32 位字（48 B）；见下文 |
| CLINT | `0x74000000` | `mtimecmp`（hart 0）在 `0x74004000`；时基 25 MHz |
| UART0 | `0x04140000` | 115200 8N1；FSBL/OpenSBI/U-Boot 使用，rCore 经 SBI 控制台访问 |

rCore 的地址空间（Sv39）：内核恒等映射 `0x80200000`–`0x80260000`；用户任务占据 `0x400000`–`0x407000`（三页 RX 文本、一页 RW 数据、一页保护页、两页栈）；Mailbox 页以 supervisor-only 身份映射到虚拟地址 `0x83000400` → 物理 `0x01900400`（QEMU 构建用恒等地址 `0x84000400`）。

## 核间通信（Mailbox）

`common/mailbox.h` 定义 16 个 32 位字，目前使用前 12 个。两个核都只做 32 位对齐访问，多核间顺序由 RISC-V 屏障和序列号保证。

| 字偏移 | 名称 | 含义 |
| --- | --- | --- |
| 0 | `MAGIC` | `0x4c4e414d`（ASCII `LNAM`） |
| 1 | `VERSION` | 协议版本，当前为 1 |
| 2 | `SEQUENCE` | 写者更新时先置奇数，写完置偶数；读者要求前后相同且为偶数 |
| 3 | `STATE` | 0=STARTING，1=RUNNING，2=FAULT，3=OFFLINE |
| 4 | `HEARTBEAT` | 每次定时器中断递增 |
| 5 | `CURRENT` | 当前任务：0=A，1=B |
| 6 | `TASK_A` | 任务 A 循环计数 |
| 7 | `TASK_B` | 任务 B 循环计数 |
| 8 | `SWITCHES` | 抢占切换次数 |
| 9 | `MCAUSE` | 异常时 mcause 低 32 位 |
| 10 | `MEPC` | 异常时 mepc 低 32 位 |
| 11 | `FLAGS` | bit 0：rCore 检测到心跳停止（`SG_MB_FLAG_STALE`） |
| 12–15 | 保留 | 当前未使用 |

- 写者（RVOS）格式：`seq|1` → `fence iorw, iorw` → 写字段 → `fence iorw, iorw` → `seq+2`。
- 读者（rCore `syscall 500`）：检查偶数序列号、`fence acquire`、读取 12 个字、`fence acquire`、重读序列号；最多重试 8 次；再校验 magic 与 version 后复制到用户缓冲区。
- 该页仅在内核页表中映射且 `U=0`，用户态不能直接访问。
- RVOS 启动时会清空 Mailbox 32 位窗口，避免 FSBL 遗留数据。
- 状态显示：
  - 小核从未初始化（magic 不匹配）：Shell 输出 `small core mailbox unavailable` 并继续工作。
  - `FAULT`：Shell 输出 `Status: FAULT` 及 `Fault: cause=... pc=...`。
  - `RUNNING` 但序列号连续 2 s 没变化：下一次查询显示 `Status: OFFLINE` 与 `Heartbeat: stalled`，Shell 继续工作。

## rCore 板级适配

内核与用户程序是 `rcore/labs` 第 7 章源码的独立副本（GPL-3.0），改动集中在板级差异：

- **时基与定时器**：真实板 25 MHz（`ticks_per_ms = 25_000`），QEMU 10 MHz（`10_000`）；S 态通过 SBI `set_timer` 设下一次中断。
- **串口**：SBI legacy `console_putchar` / `console_getchar`；Shell 模式下换行前补 CR。
- **Sv39 / C906 页表**：PTE 使用 `(pa >> 12) << 10 | flags | V`，预置 A/D 位；内核页 RX/R/RW 分区、清除 U 位；用户页文本 RX、数据 RW、保留一页保护页、两页栈；换地址空间写 `satp` 并 `sfence.vma`。
- **入口**：`_start` 设置内核栈；`rust_main` 清 `sstatus.SIE`，非 0 hart 直接 `wfi` 停驻，清零 `sbss..ebss`。
- **Mailbox 查询**：新增只读系统调用 500，读取并做 seqlock 校验后写入用户提供的 12 字缓冲区；不修改 Mailbox。
- **Shell**：保持第 7 章功能（PID 1，RAM 文件系统，`ls`/`cat`/`write`/`echo`/`hello`/`child`/`exit`，fork+exec+waitpid），增加 `rvos` 命令；`APPS` 只安装 `shell hello child`。
- **回归程序**：`init.rs`、`fstest.rs`、`isolation.rs`、`schedule.rs` 保留在源码树中，但不在 Shell 镜像里；`make selftest` 用对应章节的 `CHAPTER`/`APPS` 重新编译并验证，避免把要求 PID 1 的测试程序放进 Shell 镜像。

## RVOS 小核内核

`rvos/` 基于仓库原有 RVOS 调度器的双任务抢占设计移植到 RV64IMAC，保留 BSD-2-Clause 许可。

- M 态，链接并运行在 `0x8FE00000`，独占 2 MiB；`entry.S` 设置栈、`mtvec`，随后进入 C。
- 链接脚本把 boot/trap 栈（各 4 KiB）放在 `_bss_start` 之前；`rvos_c_start` 主动把 `.bss` 其余部分清零，适配 FSBL 只拷贝裸二进制、不清 BSS 的真实启动路径。
- 两个任务（A/B）永不主动让出 CPU；机器定时器每 500 ms 触发一次，保存/恢复全部 32 个整数寄存器、`mstatus` 与 `mepc` 后切换。
- 定时器驱动直接编程 `0x74004000` 的 `mtimecmp`；QEMU 目标使用 `0x02004000` 与 10 MHz 时基。
- 每次定时器中断发布 `RUNNING`、心跳、当前任务、两任务计数与切换次数；异常时发布 `FAULT`（含 mcause/mepc）后进入 `wfi`。
- 任务 A/B 均为忙等循环，不发起任何系统调用或让权；QEMU 下采样 mailbox 可观察到两任务计数与 heartbeat/switches 持续增长。

## 构建

### 依赖

在 x86_64 Ubuntu 24.04 上验证。主要需要：

- GNU make、Python 3、gcc、bison、flex、libssl-dev、device-tree-compiler（`dtc`/`fdtget`）、curl、bzip2、xz-utils；
- Rust 1.92.0 与 target `riscv64imac-unknown-none-elf`（`rcore/rust-toolchain.toml` 已固定版本；缺失时执行 `rustup target add riscv64imac-unknown-none-elf --toolchain 1.92.0`）；
- 裸机 RISC-V GCC 前缀 `riscv64-unknown-elf-`（验证环境位于 `~/.local/opt/rv32-tools/usr/bin`；Makefile 自动加入 `PATH`，也可用 `CROSS=.../riscv64-unknown-elf-` 覆盖）；
- PIE 交叉工具链 `riscv64-linux-gnu-`：仅构建 U-Boot/OpenSBI 时需要；`make toolchain` 会用 `apt-get download` 获取 Ubuntu 的 `gcc-13-riscv64-linux-gnu` 等包并解包到 `build/tools`，已缓存的 `.deb` 位于 `build/downloads`。系统若已有可用 `riscv64-linux-gnu-`，也可设置 `BOOT_CROSS=riscv64-linux-gnu-`；
- QEMU：`qemu-system-riscv64`（验证环境为 8.2.2，位于 `~/.local/opt/rv64-tools/usr/bin`，自带 OpenSBI 1.3 默认固件）。脚本优先用该路径，否则回退到 `PATH`。

### 命令

```bash
make -C licheerv-nano fetch      # 下载并校验固定版本启动源码与 vendor 数据
make -C licheerv-nano toolchain  # 准备 build/tools 下的 riscv64-linux-gnu-
make -C licheerv-nano all        # 构建并检查全部镜像（等价于 image）
make -C licheerv-nano rcore      # 仅 rCore：build/rcore.elf、build/rcore.bin
make -C licheerv-nano rvos       # 仅 RVOS：build/rvos.elf、build/rvos.bin
make -C licheerv-nano image      # 生成 build/fip.bin、build/rcore.itb 并运行检查
make -C licheerv-nano check      # 只检查已有镜像
make -C licheerv-nano firmware   # 仅构建 U-Boot、DTB、OpenSBI
make -C licheerv-nano test       # image + qemu + selftest
make -C licheerv-nano clean      # 删除镜像、固件与 cargo 构建，保留 downloads/tools
```

首次 `make all` 会下载 U-Boot 2026.04 和 OpenSBI 1.7（`build/downloads`，SHA-256 见 `boot/sources.sha256`），准备 `build/tools` 工具链，编译 U-Boot/OpenSBI，再编译 rCore/RVOS 并打包。Rust 产物统一放在 `build/cargo/`，不会污染 `rcore/` 源码目录。

`make clean` 后再次 `make all` 会重新解包源码并构建固件，但复用的 `build/downloads` 与 `build/tools` 不需要重新联网。

## QEMU 验证

`make qemu` 依次运行三个脚本：

1. `scripts/qemu_test.py`：QEMU virt + OpenSBI 启动 rCore Shell，Loader 设备预置 Mailbox 快照。测试内容：`ls`、`rvos`（`Status: RUNNING`、A/B 计数和抢占数）、`hello`、`write note hello`、`cat note`、`child`；然后等待超过 2 s 再查询，验证静态 Mailbox 被报告为 `OFFLINE` + `Heartbeat: stalled`，随后 `echo alive` 仍可执行。
2. `scripts/qemu_fault.py`：分别以 `STATE=FAULT` 和无有效 Mailbox 启动，验证 `Status: FAULT` / `Fault: cause=2 pc=0x8fe00042` 与 `small core mailbox unavailable`，且 Shell 继续响应 `echo alive`。
3. `scripts/qemu_rvos.py`：`-bios none` 单独启动 RVOS，通过 QMP `pmemsave` 在 1.4 s 和再 1.2 s 后各读一次 Mailbox，要求序列号、heartbeat、switches 以及 A/B 计数都增长。

一次完整 `make test` 的关键输出：

```text
image checks passed
QEMU AMP smoke test passed
QEMU FAULT/unavailable mailbox handling passed
QEMU RVOS smoke test passed heartbeat=2->4 switches=2->4 A=126819->253337 B=128870->256903
PASS ch3 (worker A OK)
PASS ch4 (private A OK)
PASS ch5 (child exec OK)
PASS ch6 (reopen 1301 bytes, EOF, permissions OK)
rCore chapter self-tests passed
```

`make check` 的典型输出：

```text
rvos.elf OK (entry 0x8fe00000, image ends 0x8fe036c0)
rcore.elf OK (entry 0x80200000, image ends 0x8021e8b0)
nano.dtb OK (memory ends at 0x8fe00000, RVOS reserved 0x200000)
fip.bin OK (550400 bytes), RVOS run 0x8fe00000, FIT buffer 0x81000000
rcore.itb OK (42248 bytes, load 0x80200000, sha256 verified)
image checks passed
```

`make selftest` 编译并启动四个独立章节内核（均带 `RCORE_QEMU=1`）：

- 第 3 章：三个任务仅靠定时器抢占，要求三个 `preemptions` 均非零且 `yields 3`；
- 第 4 章：Sv39 私有页隔离，校验 `private A..D OK` 与预期三个异常（cause 15/13/12，stval 0x400000/0x80200000/0x405000）；
- 第 5 章：fork/exec/waitpid、僵尸回收、孤儿接管；
- 第 6 章：1301 字节文件写入/重开/EOF/权限、共享偏移、磁盘 exec、截断与根目录。

说明：QEMU 用自带的 OpenSBI 1.3 默认固件，板上使用 1.7；rCore 只依赖标准 SBI 调用。QEMU 不模拟 SG2002 Mailbox/C906L，所以 AMP 测试用预置 Mailbox 验证内核读取路径，真正的双核启动和抢占增长需结合 `qemu_rvos.py` 与实板结果判断。

## 上板步骤（待接入开发板执行）

### 1. TF 卡

把 `build/fip.bin` 与 `build/rcore.itb` 放到 TF 卡第一个 FAT32 启动分区根目录，文件名保持不变。建议沿用官方 LicheeRV Nano 启动卡的 FAT32 引导分区布局。本环境没有 TF 卡读写器，未验证分区步骤。

### 2. 串口接线

UART0 为 **3.3V TTL、115200 8N1**：

| 开发板引脚 | USB 转串口模块 |
| --- | --- |
| A16（UART0_TX） | RXD |
| A17（UART0_RX） | TXD |
| GND | GND |

不要接 5V 电平；板子由 USB-C 供电，两端需共地。

### 3. 串口终端

```bash
make -C licheerv-nano console PORT=/dev/ttyUSB0
```

`scripts/console.py` 使用原始终端模式；退出按 `Ctrl+]`。也可使用 `screen /dev/ttyUSB0 115200,cs8,-parenb,-cstopb,-crtscts` 或其他 115200 8N1 串口工具。若提示权限不足，把当前用户加入 `dialout` 组后重新登录。

### 4. 上电与验收

1. 插入 TF 卡并上电。预期串口先出现 OpenSBI 1.7、U-Boot 2026.04（`DRAM: 254 MiB`）；`BOOTDELAY=3`，默认自动执行 `fatload ... rcore.itb; bootm ...`，期间可按任意键进入 U-Boot 命令行。
2. 等待 `[shell] rCore RV64` 与 `rcore$` 提示符。
3. 在 Shell 中依次验证：

```text
rcore$ rvos
Core: C906L 700MHz
Status: RUNNING
Current: A
Task A: 126
Task B: 125
Preemptions: 250

rcore$ write note hello
saved 5 bytes
rcore$ cat note
hello
rcore$ child
child exec OK
exit 42
rcore$
```

数字随运行速度变化。间隔 1 s 以上再次执行 `rvos`，`Task A/B` 与 `Preemptions` 应继续增长（小核每 500 ms 发布一次）；若超过 2 s 序列号不变，Shell 会显示 `Status: OFFLINE` 和 `Heartbeat: stalled`，此时检查小核是否真正运行。

4. 验收清单：

- [ ] U-Boot 报告 254 MiB，自动加载 `rcore.itb` 并进入 rCore Shell（或能手动串口打断后 `bootm`）。
- [ ] Shell 的 `ls`、`write`、`cat` 正常。
- [ ] `child` 输出 `child exec OK` 与 `exit 42`，返回父 Shell。
- [ ] `rvos` 显示 `RUNNING`，连续两次查询间 A/B 计数与 `Preemptions` 增长。
- [ ] 记录完整串口日志，保存到本目录或汇报材料中；目前尚未有实板日志。

如果小核从未运行，`rvos` 会显示 `small core mailbox unavailable`，Shell 仍可继续操作；如果小核异常，会显示 `FAULT` 及 cause/pc。

## 已知限制

- 本环境没有 Nano 硬件，**实板双核启动尚未验证**；`fip.bin` 地址、参数和校验逻辑经过静态检查与 QEMU 等价路径验证，但实板仍需按上面的清单验收。
- QEMU 不模拟 SG2002 的片上 Mailbox、双核复位和小核启动；AMP 测试用 Loader 预置 Mailbox，RVOS 的真实定时抢占由 `qemu_rvos.py` 单独验证。
- Shell 镜像只含 `shell`、`hello`、`child`；各章回归程序通过 `make selftest` 单独构建，不放进最终 FIT。
- RAM 文件系统在启动时格式化并安装程序，复位或断电会清空用户文件。
- 停止更新检测依赖至少一次间隔 ≥2 s 的重复 `rvos` 查询；首次查询无法区分“刚发布的快照”和“早已停止更新但 Mailbox 仍保留 RUNNING 的快照”。
- 仅支持单核（hart 0）运行 rCore；其他 hart 在入口处停驻。

## 许可与第三方来源

- rCore 部分来自本仓库 `rcore/labs` 第 7 章，沿用仓库根目录 GPL-3.0 许可。
- RVOS 部分基于 PLCT RVOS 的双任务抢占设计，沿用 `rvos/LICENSE` 的 BSD-2-Clause 许可（源文件带 SPDX 标识）。
- 构建时下载并打入镜像的 U-Boot 2026.04（GPL-2.0+）、OpenSBI 1.7（BSD-2-Clause）、Sophgo fiptool 及 vendor FSBL / DDR 参数数据由 `boot/sources.sha256` 固定校验；fiptool 的许可文本保留在 `boot/fiptool.LICENSE`。
