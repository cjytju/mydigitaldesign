`timescale 1ns / 1ps
// Define SIMULATION with compiler options for fast simulation only.
module tb_async_transmitter;
logic sys_clk = 0;
always #5 sys_clk = ~sys_clk;
logic [7:0] tx_data = 0;
logic tx_start = 0;
wire tx, tx_busy;
logic [7:0] rx_data = 0;
logic rx_done = 0;
integer tests = 0;
realtime start_time, frame_time;
`ifdef SIMULATION
localparam real BIT_NS = 10.0;
localparam real FRAME_TOL_NS = 0.01;
`else
localparam real BIT_NS = 1.0e9/9600.0;
localparam real FRAME_TOL_NS = 10.0*BIT_NS*0.002;
`endif
async_transmitter async_transmitter_inst(
    .clk(sys_clk), .TxD_start(tx_start), .TxD_data(tx_data),
    .TxD(tx), .TxD_busy(tx_busy));
task automatic send_and_check(input logic [7:0] value);
    logic [9:0] expected_frame;
    logic [7:0] decoded;
    expected_frame = {1'b1,value,1'b0};
    @(negedge sys_clk);
    if (tx_busy !== 0 || tx !== 1) $fatal(1,"Idle output/busy incorrect");
    rx_done=0; tx_data=value; tx_start=1;
    @(posedge sys_clk);
    start_time=$realtime;
    #0.001;
    if (tx_busy !== 1 || tx !== 0) $fatal(1,"Start not accepted");
    // Sample at bit centres without referencing the DUT's state or BitTick.
    #(BIT_NS/2.0-0.001);
    tx_start=0;
    for(integer b=0;b<10;b++) begin
        if(tx !== expected_frame[b])
            $fatal(1,"Data %h bit %0d expected %b got %b",value,b,expected_frame[b],tx);
        if(tx_busy !== 1) $fatal(1,"Busy dropped before stop-bit centre");
        if(b>=1 && b<=8) decoded[b-1]=tx;
        // Deliberately change data and pulse start during an active frame.
        if(b==2) begin tx_data=~value; tx_start=1; end
        if(b==3) tx_start=0;
        if(b!=9) #(BIT_NS);
    end
    rx_data=decoded; rx_done=1;
    @(negedge tx_busy);
    frame_time=$realtime-start_time;
    if(frame_time<10.0*BIT_NS-FRAME_TOL_NS || frame_time>10.0*BIT_NS+FRAME_TOL_NS)
        $fatal(1,"Frame length incorrect: %0.3f ns, nominal %0.3f ns",frame_time,10.0*BIT_NS);
    #0.001;
    if(tx !== 1) $fatal(1,"Idle must be high");
    tests++;
    $display("PASS #%0d expected=%02h received=%02h frame_ns=%0.3f",tests,value,rx_data,frame_time);
    @(negedge sys_clk); rx_done=0;
endtask
initial begin
    #30;
    for(integer i=0;i<8;i++) send_and_check(i);
    send_and_check(8'h55); send_and_check(8'haa); send_and_check(8'hff);
    send_and_check(8'h80); send_and_check(8'h01); send_and_check(8'hfe);
`ifdef SIMULATION
    for(integer i=0;i<256;i++) send_and_check(i);
`endif
    $display("ALL %0d TX TESTS PASSED",tests);
    $finish;
end
initial begin
    #20000000;
    $fatal(1,"Timeout: transmitter did not finish");
end
endmodule
