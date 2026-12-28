# TEMU · MiniMIPS32_Lite 第 3 组

基于[课程框架](https://gitee.com/wjztju/minimip32-lite/tree/56fc62280ba4af2e56fc61bdbd5b23385e76788a/TEMU)的 TEMU 子目录。第 3 组已实现 14 条必做指令和 slt、srlv、blez。

## 图形调试器

在 Ubuntu 或 WSL Ubuntu 的 TEMU 目录准备核心和第 3 组示例。以下命令使用 Ubuntu 的 MIPS 小端工具链，若已配置课程工具链，省去 export 一行。编译示例会替换当前的 inst.bin 和 data.bin，请先保存自定义输入。

    export CROSS_COMPILE=mipsel-linux-gnu-
    make build/temu
    make -C mips_sc USER_PROGRAM=group3

Windows 下在同一目录用带 Tk 的 Windows Python 运行 python gui.py，程序通过 wsl.exe -d Ubuntu 调用核心。Linux 桌面安装 python3-tk 后运行 python3 gui.py。两种方式均直接使用编译出的 TEMU，不需要网络服务。

1. 点击单步，PC 应变为 0x80000004，$s0 为 0x80010000。浅绿色标出发生变化的寄存器行。
2. 添加 $t0 监视点，点击运行，检查在 0x80000008 暂停。选中该监视点并删除。
3. 内存输入框填写 $s0，点击运行至结束。检查首字 0x0000ff80、$v0 为 0x0000002a、golden_trace.txt 共 13 行。底部可输入表达式求值。
4. 运行按每批最多 256 条执行，每条均检查监视点。手动暂停在批次间生效。复位会重启核心，重新加载两个 bin 文件，清空监视点并重写 Trace。

使用上述 group3 输入时，Windows 执行 python tests/gui_smoke.py 可启动真实窗口并自动验证上述操作及循环暂停。Linux 图形环境使用 python3。测试在 build 下的临时副本中执行。

## 启动测试

在 Ubuntu 或 WSL 安装 gcc、make、libreadline-dev 和 python3，在此目录运行 make test。测试在临时目录生成小端机器码，执行 lui、ori 和课程结束指令，检查结束 PC 为 0x80000008，并覆盖空数据段、段大小上限和非法文件。无需交叉编译器。测试还会验证连续单步、批量执行、寄存器写入、非法参数和程序结束后的行为。

复位 PC 为 0x80000000。代码段与数据段分别从 0x80000000 和 0x80010000 开始，均为 64 KiB。取指时清除虚拟地址最高位。inst.bin 必须包含完整的 32 位指令，data.bin 允许为空。

## 分支执行约定

当前按无延迟槽模型执行 beq、bne 和 blez。条件成立时，下一条指令地址为 PC + 4 + 4 × 有符号 16 位偏移量，否则为 PC + 4。blez 按有符号数判断寄存器值是否小于等于零。课程框架的两个汇编示例没有分支，后续需与课程功能测试程序核对这个约定。

## Golden Trace

成功加载程序后，TEMU 在当前目录新建或覆盖 `golden_trace.txt`。单步、暂停、继续和结束时会刷新输出。每次写入非零通用寄存器记录一行，即使写入值未变。分支、存储、写入 $zero 和结束指令不产生记录。PC 为执行该指令时的虚拟地址。

```text
reference: PC = 0x80000000, wb_rf_wnum = 0x10, wb_rf_wdata = 0x80010000
```

字段、十六进制宽度及过滤条件对照课程框架版本 56fc6228 的 Scpu 和 Mcpu 测试平台 tb_MiniMIPS32_Lite_FullSyS.sv。只保留 reference 行。课程资料未指定文件名或提供独立的文件解析器，尚未验证外部工具兼容性。

在 TEMU 目录配置交叉工具链后执行 `make test-asm`。除 logic.S 和 mem.S 外，group3.S 覆盖第 3 组全部 17 条指令。测试逐行检查 13 条预期记录、最终 $v0 和数据段首字。三个跳转后的标记写入用于区分延迟槽行为，只验证当前无延迟槽实现，不能代替课程参考结果。

## 单步调试

在 TEMU 提示符下输入 `si` 执行一条指令，或输入 `si 2` 连续执行两条。步数须为 1 到 4294967295 的十进制整数。程序遇到结束指令时提前停止。

输入 `info r` 查看 32 个通用寄存器和 PC 的十六进制及无符号十进制值。输入 `c` 继续执行，输入 `q` 退出。

## 表达式求值

输入 p EXPR 同时查看十进制和十六进制结果。表达式使用 32 位无符号运算，支持十进制、十六进制、寄存器名和括号。按优先级从高到低依次为一元正负号、逻辑非与解引用，乘除，加减，大小比较，相等与不等，逻辑与，逻辑或。逻辑与和或会短路。除零、未知寄存器、非法语法和越界解引用会报错并返回命令行。

示例：p *($s0 + 4) 读取该地址的一个小端 32 位字。p $t0 != 0 && 100 / $t0 > 2 在 $t0 为零时跳过除法。

## 监视点与地址断点

用 w EXPR 保存表达式的当前值，info w 查看编号、表达式和值，d N 删除对应编号。最多同时设置 32 个，删除后编号可复用。连续运行和单步执行都会在每条普通指令执行后检查全部监视点，同时列出发生变化的表达式与新旧值，再暂停。表达式暂时无法求值或恢复有效时也会暂停一次。

例如，w $t0 监视寄存器，w *0x80010000 监视数据段首字。执行 w $pc == 0x80000004 后输入 c，可以在该地址的指令执行前暂停。比较结果从真变假时也会触发。若只需停一次，先用 d 删除该监视点，再用 c 继续。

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

