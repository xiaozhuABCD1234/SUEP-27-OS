# rCore 第一章 · RV64

继续学习可进入 [第二章 · U 态、系统调用与批处理](ch2/README.md)。在仓库根目录运行 `make -C rcore/ch2 qemu`。本页命令仍构建第一章。

[第三至六章及用户态 Shell](labs/README.md) 包括抢占调度、Sv39、进程管理和片上文件系统。运行 `make -C rcore/labs console` 可在 QEMU 交互。

内核来自 [rCore-Tutorial-v3 ch1，85fe952](https://github.com/rcore-os/rCore-Tutorial-v3/tree/85fe952a04c4b671fef1beb2f470591ae7ea5123/os)。这里保留上游的 os/src、Cargo.toml 和 [GPL-3.0 许可](LICENSE)。新增的 build.rs 直接指定原链接脚本，Cargo.lock 固定依赖。Rust 版本为 1.92.0。QEMU 和 [PH1P100](../mlk-f9p-ca05-ph1p100/rv64/) 默认共用同一个 RV64IMAC 内核，入口均为 0x80200000。

## 在仓库根目录运行

需要 rustup、GNU Make、Python 3、RISC-V 裸机 binutils 和带 OpenSBI 的 qemu-system-riscv64。Ubuntu 24.04 可安装 binutils-riscv64-unknown-elf、qemu-system-misc 和 qemu-system-data。Makefile 也能找到本机用户目录中的 Rust、交叉工具链和 QEMU。首次构建需下载 Rust 目标和依赖。

~~~bash
make -C rcore qemu       # 与 FPGA 共用的 riscv64imac-unknown-none-elf
make -C rcore qemu-gc    # 上游默认的 riscv64gc-unknown-none-elf，仅用于 QEMU
make -C rcore kernel     # 只生成 RV64IMAC 内核
~~~

默认 ELF 位于 os/target/riscv64imac-unknown-none-elf/release/os。运行日志分别保存在 build 下。QEMU 使用 virt 和自带的 OpenSBI。FPGA 使用板级 M 态固件，只处理本章需要的两个 SBI 调用。

## 从打印看启动过程

1. 固件通过 mret 进入 S 态。[entry.asm](os/src/entry.asm) 把 sp 设为启动栈顶，然后调用 [rust_main](os/src/main.rs)。
2. 内核清零 .bss，初始化日志并输出 Hello, world!。[console.rs](os/src/console.rs) 逐字符调用 [sbi.rs](os/src/sbi.rs)，通过 ecall 陷入 M 态。FPGA 固件检查 mcause 等于 9，写串口并返回 S 态。
3. LOG=TRACE 会打印各段地址。教程故意用 WARN 级别打印栈范围、ERROR 级别打印 .bss 范围。正常结束时没有 panic。QEMU 退出，FPGA 输出关机标记后停在循环中。

一个小实验是在 main.rs 的问候语之后加一行 `println!("[kernel] SUEP-27-OS");`，然后运行 `make -C rcore qemu`。保留原问候语即可继续使用自动验收。
