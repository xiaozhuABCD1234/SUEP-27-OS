# PH1P100 上的 rCore 实验

这里从[第二章](../ch2/README.md)的陷阱入口、SBI 和用户库出发，针对单核片上 RAM 实现后续实验。每章对应一个可独立构建的镜像。沿用 [GPL-3.0](../LICENSE) 许可。

在仓库根目录执行以下命令。下载会覆盖易失配置，断电后失效，Flash 保持不变。板卡环境见 [RV64 构建说明](../../mlk-f9p-ca05-ph1p100/rv64/README.md)。

~~~bash
make -C rcore/labs CHAPTER=3 qemu
make -C mlk-f9p-ca05-ph1p100/rv64 CHAPTER=3 sim
make -C mlk-f9p-ca05-ph1p100/rv64 CHAPTER=3 load
~~~

load 会先跑 Verilator 两次启动，再综合、检查建立和保持裕量、下载并验收串口。复用位流可用 reload。日志在板卡目录的 build-rv64-ch3 下，reset.log 为仿真输出，uart.log 为实板输出。

## 第三章 · 多任务和时间片调度

- [板级定时器](../../mlk-f9p-ca05-ph1p100/rv64/rtl/soc_top.v) 每拍递增，0x10012008 接收 64 位比较值。[SBI](../../mlk-f9p-ca05-ph1p100/rv64/firmware/sbi.S) 将 MTIP 转成 STIP，下一次 TIME 调用清除 STIP 并重设截止时间。中断返回保留原 PC。
- [调度器](os/src/main.rs) 使用 1 ms 时间片。PH1P100 的时钟为 50 MHz，QEMU virt 的 timebase 为 10 MHz。陷阱入口保存整数寄存器、sstatus 和 sepc，在内核关闭抢占期间轮转到下一个就绪任务，再从该任务的上下文返回用户态。单核共用 8 KiB 内核栈，系统调用无内核态续执行点。
- 三个[用户任务](user/src/bin/schedule.rs)共享 0x80210000 处的裸程序，各占独立的 8 KiB 栈。每个先调用 yield，再只通过 rdtime 和整数运算忙等，最后核验算术和毫秒时钟。只有定时器确实切换到其他任务，抢占计数才会增加。[验收](check.py)要求三个计数都大于零，主动让权共三次，三个任务均成功。先后次序可以变化。
- 此章未开启分页，限可信程序。实验参考 [rCore-Tutorial-v3 ch3](https://github.com/rcore-os/rCore-Tutorial-v3/tree/9ca4aedb66f626dcc72f835a5946742a82b61c7c)。

## 第四章 · Sv39 虚拟内存

上面的三个命令换用 CHAPTER=4。构建另需 GNU patch。参考 [rCore-Tutorial-v3 ch4](https://github.com/rcore-os/rCore-Tutorial-v3/tree/f384222b9b5bf33c4eb6b1a87ad5a7a2b8122c79)。

[页表实现](os/src/vm.rs)给四个任务各分三页页表和六个私有页帧。每次换地址空间都写 satp 并执行 sfence.vma。内核恒等映射 384 KiB，代码 RX、常量 R、数据 RW，所有内核映射均清除 U 位。0x80230000 起的物理区域保留给页表与用户帧。当前使用固定分区，无按需调页或交换。

| 用户虚拟地址（左闭右开） | 权限和用途 |
| --- | --- |
| 0x400000–0x403000 | RX，入口、代码和常量 |
| 0x403000–0x404000 | RW，数据与 BSS |
| 0x404000–0x405000 | 未映射的栈保护页 |
| 0x405000–0x407000 | RW，用户栈 |

[隔离测试](user/src/bin/isolation.rs)的四个实例把不同的值写入 0x403000，让权后验证各自的值。系统调用按页检查缓冲区，拒绝内核地址、跨保护页和溢出范围。随后 B 写代码，C 读内核，D 跳到栈。验收逐一核对实际 scause（15、13、12）与 stval，任务 A 必须正常退出。

## 第五章 · 进程管理

用 CHAPTER=5 运行。参考 [rCore-Tutorial-v3 ch5](https://github.com/rcore-os/rCore-Tutorial-v3/tree/a55bd5598a19cd5878af9bd8211540cff48dd4d1)。

[进程表](os/src/process.rs)包含四个槽，PID 从 1 单调分配。fork 复制用户页和陷阱上下文，父进程得到子 PID，子进程得到 0。exec 按名字重新装载裸程序，入口、寄存器和用户栈重新初始化。exit 将退出码留在僵尸进程中，孤儿由 PID 1 接管。waitpid 支持指定 PID 和 -1，尚未退出时返回 -2，[用户库](user/src/lib.rs)让权再试。状态写回通过页表校验，失败时保留僵尸供重试。

[init 测试](user/src/bin/init.rs)验证内存独立、exec 失败后原进程仍能运行、成功替换并收到 42、只读地址写回失败、重复回收、进程表耗尽、逆序回收、负退出码和孤儿接管。PID 1 成功退出后才关机。

## 第六章 · 文件系统

用 CHAPTER=6 运行，另可执行 `make -C rcore/labs disk-test` 在主机验证目录填满、重复创建、数据块耗尽、截断回收和跨块覆盖。

[磁盘实现](os/src/disk.rs)参考 [rCore-Tutorial-v3 ch6 easy-fs](https://github.com/rcore-os/rCore-Tutorial-v3/tree/47bbec297476f0009b8b3ac99fc9fb11743bd837/easy-fs) 的超级块、位图、128 字节 inode 和 32 字节目录项布局，针对片上 RAM 只实现直接块和单层根目录。80 KiB RAM 盘含 160 个 512 字节块，32 个 inode（含根目录），每文件最多 28 块即 14 KiB，英文文件名最长 27 字节。启动时格式化并安装程序，运行中可以关闭、重开和跨进程读写。**复位或断电会清空用户文件**，不使用 Flash 或外部存储。

[文件描述符](os/src/fs.rs)每进程有 6 个普通文件槽。open、close、read、write 使用系统调用号 56、57、63、64。通过 open(".") 读取根目录。每次 open 有独立偏移，fork 后共享原打开文件的偏移，退出时释放引用。预装程序只读，exec 通过目录和 inode 装入对应用户页。

[用户态验收](user/src/bin/fstest.rs)写入 1301 字节，重新打开分两次读取并逐字节比较，检查 EOF、权限、非法缓冲区和重复关闭。子进程从继承的描述符读取，随后从磁盘 exec 并返回 42。父进程核对共享偏移、截断后重写的结果和目录内容。

## 用户态 Shell

[Shell](user/src/bin/shell.rs) 是 PID 1，在 U 态运行。键盘输入走 UART RX、SBI getchar 和 read(0)。命令行支持 128 字节 ASCII、退格、Delete、Ctrl+C 清行和 CR/LF。无输入时主动让权。外部程序先 fork，子进程经 exec 从 RAM 盘加载，父进程用 waitpid 回收并显示退出码。

在仓库根目录选用以下命令。

~~~bash
make -C rcore/labs console                              # 直接进入 QEMU 交互
make -C rcore/labs CHAPTER=shell qemu                  # 自动对话测试
make -C mlk-f9p-ca05-ph1p100/rv64 CHAPTER=shell load   # 仿真、综合、下载、对话测试、关机
make -C mlk-f9p-ca05-ph1p100/rv64 prompt               # 将已构建的 Shell 位流重新载入 SRAM
make -C mlk-f9p-ca05-ph1p100/rv64 console              # 连接已运行的板卡，不重新下载
~~~

串口为 115200 8N1，连接后按回车显示提示符。Ctrl+] 只断开主机终端。exit 使 PID 1 退出并关机，按 KEY1 即可重新启动当前 SRAM 配置。断电后需重新下载。QEMU 使用 exit 退出。

| 命令 | 效果 |
| --- | --- |
| help、ls | 查看命令、列出根目录 |
| write note hello RV64 | 新建或覆盖文件 note |
| cat note | 显示 hello RV64 |
| echo hello | 输出一行文字 |
| hello、child | 启动独立用户程序，分别返回 0 和 42 |
| exit | 退出 Shell，通知 SBI 关机 |

[对话测试](dialogue.py)在 QEMU、RTL 和板上发送相同的命令。RTL 按 8N1 将每一位送入 RX 引脚，在 TX 端解码回显。除上述常用操作外，还测试输入错误后退格修正和未知命令返回 127。Shell 对应构建目录 build-rv64-ch7，uart.log 保存完整对话，prompt.log 记录再次启动到提示符的结果。

当前为教学用单核系统，根目录下预装的程序只读，外部程序不接收参数。用户文件在本次开机期间有效。每个镜像单独构建，切换章节时会重编译共享的 Rust 目标文件，请按顺序执行各章构建。
