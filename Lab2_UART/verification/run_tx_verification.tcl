# Run in Vivado 2018.3 Tcl Console using: source <absolute path to this file>
# Uses a separate transmitter-only project. Returns to UART.xpr afterwards.
set evidence [file dirname [file normalize [info script]]]
set main_project [file normalize $evidence/../project/UART.xpr]
set source_root [file normalize $evidence/../project/UART.srcs]
catch {close_sim}
if {[llength [get_projects -quiet]]} {close_project}
set run_dir $evidence/runs/[clock format [clock seconds] -format %Y%m%d_%H%M%S]
create_project tx_verification $run_dir -part xc7z020clg400-1
add_files [list $source_root/sources_1/new/async_transmitter.sv $source_root/sources_1/new/BaudTickGen.sv]
add_files -fileset sim_1 $source_root/sim_1/new/tb_async_transmitter.sv
set_property top tb_async_transmitter [get_filesets sim_1]
set_property -name xsim.elaborate.xelab.more_options -value {-timescale 1ns/1ps} -objects [get_filesets sim_1]
set_property xsim.simulate.runtime 0ns [get_filesets sim_1]
foreach mode {fast real} {
    if {$mode eq "fast"} {
        set_property verilog_define SIMULATION [get_filesets sim_1]
    } else {
        set_property verilog_define {} [get_filesets sim_1]
    }
    launch_simulation
    log_wave -r /tb_async_transmitter
    open_vcd $evidence/tx_${mode}.vcd
    log_vcd /tb_async_transmitter/tx /tb_async_transmitter/tx_busy /tb_async_transmitter/tx_start /tb_async_transmitter/tx_data /tb_async_transmitter/rx_data /tb_async_transmitter/rx_done /tb_async_transmitter/async_transmitter_inst/TxD_state /tb_async_transmitter/async_transmitter_inst/bit_cnt /tb_async_transmitter/async_transmitter_inst/data_latched
    run all
    close_vcd
    close_sim
    file copy -force $run_dir/tx_verification.sim/sim_1/behav/xsim/simulate.log $evidence/tx_${mode}.log
}
close_project
open_project $main_project
