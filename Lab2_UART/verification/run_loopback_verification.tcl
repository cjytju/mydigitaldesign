# Run in Vivado 2018.3 Tcl Console using: source <absolute path to this file>
# Uses a separate complete UART loopback project. Returns to UART.xpr afterwards.
set evidence [file dirname [file normalize [info script]]]
set main_project [file normalize $evidence/../project/UART.xpr]
set source_root [file normalize $evidence/../project/UART.srcs]
catch {close_sim}
if {[llength [get_projects -quiet]]} {close_project}
set run_dir $evidence/runs/[clock format [clock seconds] -format %Y%m%d_%H%M%S]
create_project loopback_verification $run_dir -part xc7z020clg400-1
add_files [list $source_root/sources_1/new/async_receiver.sv $source_root/sources_1/new/async_transmitter.sv $source_root/sources_1/new/BaudTickGen.sv $source_root/sources_1/new/uart_loopback.sv $source_root/sources_1/new/top.v]
add_files -fileset sim_1 $source_root/sim_1/new/tb_uart_loopback.sv
set_property top tb_uart_loopback [get_filesets sim_1]
set_property -name xsim.elaborate.xelab.more_options -value {-timescale 1ns/1ps} -objects [get_filesets sim_1]
set_property xsim.simulate.runtime 0ns [get_filesets sim_1]
foreach mode {fast real} {
    if {$mode eq "fast"} {
        set_property verilog_define SIMULATION [get_filesets sim_1]
    } else {
        set_property verilog_define {} [get_filesets sim_1]
    }
    launch_simulation
    log_wave /tb_uart_loopback/rxd /tb_uart_loopback/txd /tb_uart_loopback/echo_data /tb_uart_loopback/echo_done /tb_uart_loopback/dut/U0/ext_uart_rx /tb_uart_loopback/dut/U0/ext_uart_buffer /tb_uart_loopback/dut/U0/ext_uart_ready /tb_uart_loopback/dut/U0/ext_uart_clear /tb_uart_loopback/dut/U0/ext_uart_avai /tb_uart_loopback/dut/U0/ext_uart_start /tb_uart_loopback/dut/U0/ext_uart_busy
    open_vcd $evidence/loopback_${mode}.vcd
    log_vcd /tb_uart_loopback/rxd /tb_uart_loopback/txd /tb_uart_loopback/echo_data /tb_uart_loopback/echo_done /tb_uart_loopback/dut/U0/ext_uart_rx /tb_uart_loopback/dut/U0/ext_uart_buffer /tb_uart_loopback/dut/U0/ext_uart_ready /tb_uart_loopback/dut/U0/ext_uart_clear /tb_uart_loopback/dut/U0/ext_uart_avai /tb_uart_loopback/dut/U0/ext_uart_start /tb_uart_loopback/dut/U0/ext_uart_busy
    run all
    close_vcd
    close_sim
    file copy -force $run_dir/loopback_verification.sim/sim_1/behav/xsim/simulate.log $evidence/loopback_${mode}.log
}
close_project
open_project $main_project
