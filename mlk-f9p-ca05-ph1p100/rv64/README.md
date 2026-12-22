# PH1P100 · RV64IMAC + rCore

[第三至六章与用户态 Shell](../../rcore/labs/README.md) 分别使用 CHAPTER=3、4、5、6、shell。第三章起有 1 ms 时间片。第四章起使用 384 KiB 片上 RAM 和 Sv39。

## 使用板上 Shell

在此目录运行 `make CHAPTER=shell load` 生成并验收位流。自动测试最后执行 exit 关机。运行 `make prompt` 复用位流，重新下载并停在提示符。已配置的板子可直接运行 `make console` 连接，按回车显示提示符，Ctrl+] 断开。按 KEY1 会清空 RAM 盘并重新进入 Shell。整套操作只写易失 SRAM。

RX 使用 P16 引脚、两级同步、位中心采样和 64 字节 FIFO。读取 0x10000004 的位 1 可查询 RX 是否有数据，读取 0x10000000 的低字节出队。状态位 0 仍表示 TX 就绪。固件实现非阻塞 legacy getchar，空队列返回 -1。

## 第二章 · U 态、系统调用与批处理

在本目录执行 `make CHAPTER=2 sim` 运行两轮 Verilator 仿真，执行 `make CHAPTER=2 load` 构建并下载到 SRAM。已有位流时用 `make CHAPTER=2 reload`。第二章使用独立的 ../build-rv64-ch2 目录，复用第一章的 CPU 和 128 KiB RAM。详见[第二章实验与串口日志说明](../../rcore/ch2/README.md)。

## 第一章 · S 态启动（默认）

这套独立工程用 VexiiRiscv 软核在 50 MHz 下启动 [rCore-Tutorial-v3 第一章](../../rcore/README.md)。芯片为 PH1P100SBG484-3，复用上一级的板卡引脚、时钟约束和 SRAM 下载脚本。RV32IM 的流水灯和 RVOS 工程仍在上一级，三个构建目录互不覆盖。

## 怎么运行

从本目录执行。构建依赖 GNU Make、Python 3、rustup、riscv64-unknown-elf-gcc 和 binutils、Icarus Verilog。可选的两次启动测试使用 Verilator 5 和 C++ 编译器。生成位流和下载还需带有效许可的安路 TD、AL-LINK-FT 及相应 USB 权限，见 [板卡说明](../README.md)。

~~~bash
make -C ../../rcore qemu  # 用同一份内核在 QEMU 上验证
make sim                  # 加快串口的 RTL 仿真，检查 S 态和串行输出
make sim-full             # 原始串口分频，模拟一次上电和一次按键复位
make bit                  # 运行 sim，综合、布局布线、检查时序并生成位流
make load                 # 重新构建并下载到 SRAM，自动抓取串口
make reload               # 复用已有的 ../build-rv64/soc.bit，下载并抓取串口
make check-uart           # 只打开串口，随后在 15 秒内按下并松开 KEY1
~~~

下载时只连接一块板，关闭其他串口终端。下载脚本会短暂启动厂商 hwserver，它监听所有网络接口，请在可信网络中使用。下载会替换当前易失配置，断电失效，不写 Flash。要切回已有的 RVOS 位流，可在本目录运行以下命令。

~~~bash
bash ../scripts/load-sram.sh build-rvos
~~~

## 在板上看什么

串口为 FTDI 通道 B，115200 8N1。第一章只打印一轮，输出中应按顺序出现以下内容，中间会列出各段地址。

~~~text
[sbi] RV64 -> S
[kernel] Hello, world!
...
[sbi] shutdown OK
~~~

第一行由 [M 态启动固件](firmware/sbi.S) 打印。第二行由 [S 态 Rust 内核](../../rcore/os/src/main.rs) 打印。最后一行说明固件收到了来自 S 态的正常关机请求。教程用 ERROR 日志级别显示 .bss 地址，验收还会检查 panic 和异常关机。结束后 CPU 原地等待，LED 引脚 O_led[3:0] 保持 0101，低电平点亮。若固件检测到异常，输出 FAIL 并将四个引脚拉低。

## 为什么不需要先接 DDR3

[SoC 顶层](rtl/soc_top.v) 在两个地址区间分别映射片上 RAM，保留上游链接脚本的内核地址。两个缓存的 64 位 Wishbone 总线共用存储器，数据优先。串口和 LED 走独立的非缓存总线。

| 物理地址 | 用途 |
| --- | --- |
| 0x80000000–0x80000fff | 4 KiB M 态启动代码、字符串和陷阱栈 |
| 0x80200000–0x8021ffff | 128 KiB 内核 RAM，第一章含栈和页对齐共占 84 KiB |
| 0x10000000 / 0x10000004 | 写低字节发送字符，读状态位 0 判断能否发送 |
| 0x10012000 | LED 低四位 |

[镜像打包脚本](scripts/image.py) 校验入口和 ekernel，避免漏算不占用二进制文件空间的栈和 .bss。修改内核或固件后要重新生成位流。按 KEY1 会复位 CPU，不会重新初始化整块 RAM。

## 范围和复现

- 最终位流经两次独立 JTAG 下载，捕获的串口内容逐字节一致。去除固件输出和回车符后，内核日志与 QEMU、RTL 仿真一致。启动固件在首字符前留出一段空闲时间，避免下载后串口丢失横幅开头。KEY1 复位流程已在 Verilator 中验证。
- 本章使用 M/S 两级。软核配置包含 U 态和 Sv39，本章保持 satp 为零。未验证用户态或分页。板级固件只实现 legacy console_putchar 和 SRST 关机，暂未接入中断控制器、串口接收、DDR3、文件系统或 Shell。
- 本次 TD 2026.2 SP1 布线后使用 4,805 个 Slice（6.70%）、72 个 RAM 块、16 个 DSP。50 MHz 约束下建立裕量 +8.252 ns，保持裕量 +0.020 ns。复核文件在 ../build-rv64 下，包括 route.qor、timing.rpt、synth.log、sim.log、reset.log 和 uart.log。TD 会报告生成代码的长行、部分未使用端口、RAM 推断和寄存器初值等普通警告。
- [VexiiRiscv.v](rtl/cpu/VexiiRiscv.v) 由 [VexiiRiscv 7ccd0f3](https://github.com/SpinalHDL/VexiiRiscv/tree/7ccd0f3c0fc976315b403cae1dd16c0e3e444677) 生成，使用其固定的 SpinalHDL 和 rvls 子模块。[VexiiRiscv](rtl/cpu/LICENSE) 和 [SpinalHDL 库](rtl/cpu/LICENSE.SpinalHDL) 的 MIT 许可随附。常规构建直接读取 Verilog，无需 Scala。
- 如需重新生成软核，在上述版本的独立检出目录运行 git submodule update --init ext/SpinalHDL ext/rvls，使用 JDK 21 和 sbt 1.10.0 执行 [生成参数](rtl/cpu/generate.sbtcmd) 中的一整行 sbt 命令。本次在临时检出中移除了顶层 project/plugins.sbt 的两行 addSbtPlugin，绕开仅用于打包和重复执行的旧插件依赖。改变总线宽度、缓存或地址区间时，需同步修改 SoC 和镜像脚本。

## 第四章起的片上 RAM 和分页

[第四章](../../rcore/labs/README.md)用 CHAPTER=4。此配置把内核 RAM 扩为 384 KiB，末端为 0x80260000（不含）。构建把 [PMA 补丁](rtl/cpu/384k.patch)应用到构建目录内的软核副本。补丁来自同一版本的生成器，只需把 [sbt 命令](rtl/cpu/generate.sbtcmd) 中 80200000 区域的 size=20000 改为 size=60000。新 Verilog 的 SHA-256 为 08a1aa758923efe44efd66ed4b00a40f7ff88b107245f55f2d1c9d6b6c3c1035。第一至三章继续使用 128 KiB 地址窗口。
