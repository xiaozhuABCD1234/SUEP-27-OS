# MLK-F9P-CA05-PH1P100 · VexRiscv RV32IM

目标器件为 PH1P100SBG484-3，主频 50 MHz。工程提供 RVOS 抢占式多任务和原始裸机流水灯两种固件，构建目录相互独立。

**RV64 + rCore** 的独立工程在 [rv64](rv64/README.md)。在本目录执行 `make -C rv64 sim` 仿真第一章的 S 态启动，执行 `make -C rv64 CHAPTER=2 sim` 仿真[第二章的五个用户程序](../rcore/ch2/README.md)。RV32 的默认目标、固件和位流目录保持原样。

## RVOS 抢占式多任务

在本目录运行以下命令。默认固件仍为流水灯，RVOS 使用 `APP=rvos`。

```bash
make APP=rvos sim         # 启动、任务交替、UART 中断和 PLIC 完成应答
make APP=rvos bit         # 生成 build-rvos/soc.bit
make APP=rvos load        # 重新构建并临时加载到 SRAM
make APP=rvos check-uart  # 发送两组探测字符并核对回显及任务顺序
```

要同时验证启动横幅、任务切换和串口回显，在生成位流后运行 `python3 scripts/check-uart.py rvos --load`，该命令会重新加载 SRAM。已有位流时也可直接运行 `bash scripts/load-sram.sh build-rvos`。串口使用 115200 8N1。按下并松开 KEY1 可重新观察启动信息 `Hello, RVOS!`。任务 A、B 不主动让出 CPU，定时器约每 500 ms 抢占一次，两组 LED 交替显示，串口依次输出 `RVOS A` 和 `RVOS B`。输入字符由 UART 接收中断回显，回显可能穿插在任务日志中。

移植自 [PLCT RVOS 第 08 章](https://github.com/plctlab/riscv-operating-system-mooc/tree/5605de270007566671905f197da087886655e3ed/code/os/08-preemptive)，保留 [BSD-2-Clause 许可](firmware/rvos/LICENSE)。使用该章的任务调度器、上下文切换和陷阱处理，替换启动、计时和串口驱动。此 VexRiscv 配置没有 mscratch，单核环境保留 tp 指向当前任务上下文，外部中断另需设置 CSR 0xbc0 的位 0。两个 M 态任务各用 2 KiB 静态栈，不支持 TLS、内存隔离、动态页分配或用户态系统调用。

## 裸机流水灯

上电后从片上 RAM 执行 C 固件，先检查乘法、无符号除法和余数，再每隔约 250 ms 改写 LED 和发送串口消息。循环顺序为 1 → 2 → 4 → 8 → 4 → 2，GPIO 低四位取反输出。KEY1 为低有效复位。

## 构建与上板

在本目录运行命令。需要 GNU Make、Python 3、Icarus Verilog、RISC-V 裸机 GCC 和 binutils。Ubuntu 软件包为 `iverilog gcc-riscv64-unknown-elf binutils-riscv64-unknown-elf`。默认使用 `riscv64-unknown-elf-` 前缀，可传 `CROSS=riscv32-unknown-elf-`。本机工具链位于 `~/.local/opt/rv32-tools/usr/bin`，Makefile 自动加入搜索路径。

```bash
make sim          # 编译固件，仿真 CPU、GPIO 和 UART，检查七次写入和串行数据
make bit          # 先仿真，再用 TD 生成 build/soc.bit 和 build/timing.rpt
make load         # 重新构建并通过 JTAG 临时配置 SRAM
make check-uart   # 验证连续两轮串口输出
```

- TD Linux 2026.2 SP1 已验证。确保 `td` 指向原厂 td.sh 或其符号链接，安装目录下有可用的授权和 hwserver。构建后可用 `td -gui "$PWD/build/soc.al"` 查看工程。修改源码请编辑 rtl、firmware、constraints 下的原文件，build 下的副本会被覆盖。
- 板卡供电后连接 JTAG/UART Type-C。Linux 用户需要有安路 USB 0403:6042 的读写权限，关闭占用下载器或串口的程序。脚本要求只连接一只 AL-LINK-FT，通过本机临时 hwserver 以 1 MHz 下载，结束后退出服务。仅在可信网络上使用，厂商服务会短暂监听所有网络接口。没有擦写 Flash 的步骤。
- 如果已有有效位流，可用 `bash scripts/load-sram.sh` 直接重载。断电后需重新加载。串口为 FTDI 通道 B（if01），115200 8N1，示例输出 `RV32IM LED=1`。仿真缩短了等待时间和串口分频，使用相同的固件镜像。

## 硬件与软件接口

| 地址 | 功能 |
| --- | --- |
| 0x80000000–0x8001FFFF | 128 KiB 片上 RAM，复位入口在首地址，栈从末端向下增长 |
| 0x02000000 | Hart 0 软件中断 MSIP |
| 0x02004000 / 0x02004004 | 64 位 mtimecmp 的低、高字 |
| 0x0200BFF8 / 0x0200BFFC | 只读 mtime 的低、高字，每个系统时钟递增 |
| 0x0C000028 / 0x0C001000 / 0x0C002000 | UART 中断源 10 的优先级、挂起位、使能位 |
| 0x0C200000 / 0x0C200004 | M 态阈值、读取认领及写入完成 |
| 0x10000000 | 写低字节发送，读出并弹出一个接收字节 |
| 0x10000004 | 位 0 表示可发送，位 1 表示接收 FIFO 非空 |
| 0x10012000 | LED 寄存器，低四位可读写 |
| 0x10012004 | 32 位自由运行周期计数器 |
| 0x10012008 | 时钟频率，板上为 50000000 Hz |

指令和数据 Wishbone 总线共用同步 RAM，数据请求优先。仅实现单核 CLINT 和单源 PLIC 的必要寄存器，按对齐的 32 位访问。UART 为自定义接口，接收 FIFO 深度 16 字节，满时丢弃新字节。不支持 16550 或总线异常。当前固件通过位流初始化，修改后需要重新生成位流。复位不清除整块 RAM。

## 来源与验证

- [VexRiscv](https://github.com/SpinalHDL/VexRiscv) 的生成版 Verilog 来自 [LiteX 固定版本](https://github.com/litex-hub/pythondata-cpu-vexriscv/blob/642ecfed1c84460555d6d803d660cc60cfc1ecb6/pythondata_cpu_vexriscv/verilog/VexRiscv.v)，原文件及 MIT 许可保存在 rtl/cpu。构建时仅在生成副本里反转两处地址最高位的 I/O 判断，使高半区 RAM 可缓存、低半区外设不缓存。
- 引脚依据米联客 PH1P100 硬件手册和流水灯例程。系统时钟 H4，复位 R14，LED 为 E21、D21、E22、D22，UART TX/RX 为 R17/P16。
- 本机实测完成综合、布线、SRAM 下载和两轮串口验收。TD 对上游未使用信号、RAM 推断和寄存器初值有一般警告，构建会拦截严重警告及错误。下载前检查器件、设计名、建立和保持裕量。单个自检程序不代表完整指令集符合性测试。
