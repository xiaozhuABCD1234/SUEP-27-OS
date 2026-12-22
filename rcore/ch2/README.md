# 第二章 · 在 U 态依次运行五个应用

同一个 RV64IMAC 内核可以运行在 QEMU 和 PH1P100 上。它把用户程序逐个装入同一块内存。每个程序主动退出或触发指定异常后，内核才会运行下一个程序。本章没有时钟抢占或虚拟内存。

## 动手验证

在仓库根目录执行。需要 [Rust 和 QEMU 环境](../README.md)，以及 [FPGA 工具链](../../mlk-f9p-ca05-ph1p100/rv64/README.md)。第二章的 RTL 仿真使用 Verilator 5、GNU Make 和 C++ 编译器。

~~~bash
make -C rcore/ch2 qemu
cd mlk-f9p-ca05-ph1p100/rv64
make CHAPTER=2 sim          # 按板上串口速率仿真上电和 KEY1 复位
make CHAPTER=2 load         # 仿真、生成位流、临时下载 SRAM 并验收串口
make CHAPTER=2 reload       # 用已有第二章位流重新下载并验收
make CHAPTER=2 check-uart   # 仅监听串口，15 秒内按下并松开 KEY1
make CHAPTER=1 reload       # 用已有第一章位流切回第一章
~~~

板上程序只跑一轮。看到最后的 `All applications completed!` 和 `[sbi] shutdown OK` 后，LED 引脚保持 0101。QEMU 日志在 rcore/build/ch2-riscv64imac-unknown-none-elf.log，仿真和实板日志在板卡目录 build-rv64-ch2 下的 reset.log、uart.log。[验收脚本](check.py) 核对输出顺序和每个计算结果。若修改示例输出，记得同步调整验收期望。

本次两次独立的 SRAM 下载都通过验收。实板、QEMU 和两轮 RTL 仿真的内核日志一致。50 MHz 布线后占用 4,805 个 Slice（6.70%）、72 个 RAM 块和 16 个 DSP，建立和保持裕量分别为 +8.252 ns、+0.020 ns。

## 如何读串口日志

| 顺序 | 应用 | 应当观察到的行为 |
| --- | --- | --- |
| 0 | [hello_world](user/src/bin/00hello_world.rs) | 用户态打印 Hello, world!，退出码为 0。前面带 [kernel] 的问候来自内核 |
| 1 | [store_fault](user/src/bin/01store_fault.rs) | 向零地址写一个字节，触发存储访问异常。内核终止该应用并继续 |
| 2 | [power](user/src/bin/02power.rs) | 完成十万次迭代，最后得到 3^100000 mod 10007 = 2749，退出码为 0 |
| 3 | [priv_inst](user/src/bin/03priv_inst.rs) | 在 U 态执行 sret，内核收到非法指令异常 |
| 4 | [priv_csr](user/src/bin/04priv_csr.rs) | 在 U 态尝试修改 sstatus，内核再次收到非法指令异常 |

最值得观察的是应用 1 和 2 的衔接。应用 1 触发异常后，CPU 进入 S 态，内核丢弃这个应用的上下文。随后应用 2 能完成计算，说明内核仍能加载并运行下一个程序。日志中 ERROR 级别的 .bss 地址是教程的日志演示。

## 一次打印经过哪些代码

1. [批处理器](os/src/batch.rs) 清空用户栈和应用区，复制程序，执行 fence.i，再构建 [TrapContext](os/src/trap/context.rs)。SPP 设为 User，sepc 指向应用入口。
2. [trap.S](os/src/trap/trap.S) 中的 __restore 恢复寄存器并执行 sret，CPU 进入 U 态。用户库通过 [ecall](user/src/syscall.rs) 请求 write（a7 = 64），a0、a1、a2 分别传递文件描述符、缓冲区地址和长度。
3. [板级固件](../../mlk-f9p-ca05-ph1p100/rv64/firmware/sbi.S) 将原因码 2、7、8 委托给 S 态。U 态 ecall 的原因码是 8。[陷阱入口](os/src/trap/mod.rs) 校验保存的 SPP，令 sepc 前进 4 字节，交给 [系统调用分发器](os/src/syscall/mod.rs)。
4. [sys_write](os/src/syscall/fs.rs) 检查缓冲区范围并调用 SBI。S 态 ecall 的原因码是 9，由 M 态固件写串口。内核随后把返回值写入 a0，再用 sret 回到用户程序。exit（a7 = 93）则直接启动下一个应用。

## 内存和构建

| 区间（左闭右开） | 用途 |
| --- | --- |
| 0x80000000–0x80001000 | 独立 4 KiB M 态固件及陷阱栈 |
| 0x80200000–0x80218000 | 预留给内核及内嵌的五个裸程序，含启动栈、内核栈、用户栈，各 8 KiB。当前 ekernel 为 0x80211000，共 68 KiB |
| 0x80218000–0x8021c000 | 16 KiB 用户应用区，一次只放一个程序，含其 .bss |
| 0x8021c000–0x80220000 | 16 KiB 余量 |

[构建脚本](os/build.rs) 对每个用户 ELF 运行 objcopy，提取裸二进制后按文件名顺序生成应用表。链接器分别检查 [内核末端](os/src/linker-qemu.ld) 和 [用户程序末端](user/src/linker.ld)。打包时不引入 ELF 文件头或调试信息，不需要 DDR3。

本章没有启用 Sv39 或为用户程序配置独立的 PMP 边界。零地址异常来自无效物理访问。这项测试只能说明指定异常得到处理，不能证明 U 态无法访问所有内核数据。请只运行可信教学程序。

## 源码来源

基于 [rCore-Tutorial-v3 ch2 的 fc4af33](https://github.com/rcore-os/rCore-Tutorial-v3/tree/fc4af3367b7feebb2287b15fe3ff23757471e571)，沿用 [GPL-3.0 许可](../LICENSE)。本地修改覆盖 RV64IMAC 构建、片上内存布局、用户程序打包、异常识别与输出校验。非法写入实验用汇编明确发出一次字节存储。可对照[教程的特权级切换章节](https://rcore-os.cn/rCore-Tutorial-Book-v3/chapter2/4trap-handling.html)阅读。
