# TEMU · MiniMIPS32_Lite 第 3 组

基于[课程框架](https://gitee.com/wjztju/minimip32-lite/tree/56fc62280ba4af2e56fc61bdbd5b23385e76788a/TEMU)的 TEMU 子目录。第 3 组另需实现 slt、srlv、blez。

## 启动测试

在 Ubuntu 或 WSL 安装 gcc、make、libreadline-dev 和 python3，在此目录运行 make test。测试在临时目录生成小端机器码，执行 lui、ori 和课程结束指令，检查结束 PC 为 0x80000008，并覆盖空数据段、段大小上限和非法文件。无需交叉编译器。测试还会验证连续单步、批量执行、寄存器写入、非法参数和程序结束后的行为。

复位 PC 为 0x80000000。代码段与数据段分别从 0x80000000 和 0x80010000 开始，均为 64 KiB。取指时清除虚拟地址最高位。inst.bin 必须包含完整的 32 位指令，data.bin 允许为空。

## 分支执行约定

当前按无延迟槽模型执行 beq、bne 和 blez。条件成立时，下一条指令地址为 PC + 4 + 4 × 有符号 16 位偏移量，否则为 PC + 4。blez 按有符号数判断寄存器值是否小于等于零。课程框架的两个汇编示例没有分支，后续需与课程功能测试程序核对这个约定。

## 单步调试

在 TEMU 提示符下输入 `si` 执行一条指令，或输入 `si 2` 连续执行两条。步数须为 1 到 4294967295 的十进制整数。程序遇到结束指令时提前停止。

输入 `info r` 查看 32 个通用寄存器和 PC 的十六进制及无符号十进制值。输入 `c` 继续执行，输入 `q` 退出。

## 表达式求值

输入 p EXPR 同时查看十进制和十六进制结果。表达式使用 32 位无符号运算，支持十进制、十六进制、寄存器名和括号。按优先级从高到低依次为一元正负号、逻辑非与解引用，乘除，加减，大小比较，相等与不等，逻辑与，逻辑或。逻辑与和或会短路。除零、未知寄存器、非法语法和越界解引用会报错并返回命令行。

示例：p *($s0 + 4) 读取该地址的一个小端 32 位字。p $t0 != 0 && 100 / $t0 > 2 在 $t0 为零时跳过除法。

## 使用课程汇编程序

默认使用课程 mips-sde-elf 工具链。Ubuntu 24.04 也可安装 gcc-mipsel-linux-gnu 和 binutils-mipsel-linux-gnu，执行 `export CROSS_COMPILE=mipsel-linux-gnu-`。在 TEMU 目录执行 `make test-asm`，会在临时目录交叉编译并运行 logic.S 和 mem.S，不覆盖现有二进制文件。

手动验证时执行 `make -C mips_sc USER_PROGRAM=mem`，再执行 `make run USER_PROGRAM=mem`。输入 `c` 后用 `x 3 $s0` 检查数据段，第一个字应为 0xffeeddcc，第三个字应为 0x44556677。

`x N EXPR` 从起始地址连续读取 N 个 4 字节字。起始地址由表达式计算，例如 x 4 $pc 或 x 2 ($s0 + 4)。当前可扫描代码段和数据段，接受虚拟地址及清除最高位后的物理地址，越界请求会整体拒绝。

### 1. TEMU工程目录介绍

- 目录结构：
```txt
   +--mips_sc/              : 测试程序目录
   |        
   |--temu/			        : temu源程序目录
   |
   |--Makefile			    : make脚本
```

- 目录"mips_sc"用于保存测试程序，并对其进行编译，包含build和src文件夹，convert.c，default.ld， Makefile文件。目前测试程序仅支持汇编形式。

### 2. TEMU的使用步骤

- (1). 在终端进入目录”mips_sc“，输入“make”，编译测试程序。此时，在TEMU工程根目录下生成两个可加载的二进制文件“inst.bin”和“data.bin”，分别对应测试程序的指令段和数据段。
- (2). 在终端退回TEMU工程根目录，输入“make run”，编译temu指令集仿真器并启动。
- (3). 如果需要重新编译测试程序和temu仿真器源代码，请在TEMU工程根目录下输入“make clean”，然后重复前两步。
- (4). 如果只想编译temu仿真器源代码，请在TEMU工程根目录下输入“make clean-temu”，然后再输入“make run”即可。

