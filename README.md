# 数字系统设计 · 第 3 组

## 实验一　逻辑门与 32 位 ALU

在 Vivado 2018.3 中打开下列工程。保留各工程与平台 IP 的相对位置，目标板为 PYNQ-Z2（xc7z020clg400-1）。

| 工程 | 行为仿真顶层 |
| --- | --- |
| [逻辑门](Lab1/vivado_project/logic_gates/logic_gates.xpr) | logic_gates_tb |
| [32 位 ALU](Lab1/vivado_project/ALU_32bits/ALU_32bits.xpr) | ALU_32bits_tb |

设计源码位于各工程的 *.srcs/sources_1/new，测试平台位于 *.srcs/sim_1/new。打开工程后选择 Run Behavioral Simulation。仓库不保存综合、实现和仿真缓存。首次打开时若提示缺少生成结果，请为 design_1.bd 执行 Generate Output Products，再重新运行综合和实现。
原工程的 ALU 仅向平台 32 位 gpio_led 接口输出低 2 位。Vivado 会报告位宽警告，未接入的平台输入也可能提示自动置零。

## 实验二　UART 收发与回环

打开 [UART.xpr](Lab2_UART/project/UART.xpr)，保持 project 与 platform_ip 同级。工程使用 100 MHz 时钟，串口为 9600 波特、8 位数据、无校验、1 位停止位。

默认仿真顶层为 tb_uart_loopback。单独验证收发时，切换到 tb_async_receiver 或 tb_async_transmitter。仅快速仿真定义 SIMULATION。也可在 Vivado Tcl Console 中用 source 执行 [verification](Lab2_UART/verification) 中对应的脚本。运行前先保存当前工程，脚本会关闭工程并创建临时验证工程。

## 实验三　MiniMIPS32_Lite

[进入 TEMU](TEMU) · 第 3 组的随机指令为 slt、srlv、blez。在 Linux 或 WSL 的 TEMU 目录下运行 make test 验证启动流程。
