`timescale 1ns / 1ps
// Independent UART stimulus. SIMULATION is a simulation compiler option.
module tb_async_receiver;
logic sys_clk = 0;
always #5 sys_clk = ~sys_clk;
logic rx = 1;
wire [7:0] rx_data;
wire rx_flag;
logic auto_clear = 1, manual_clear = 0;
wire rx_clear = auto_clear ? rx_flag : manual_clear;
logic [7:0] expected [0:511];
realtime sent_at [0:511];
integer queued=0, received=0, checks=0;
logic previous_flag=0;
`ifdef SIMULATION
localparam real BIT_NS=10.0;
`else
localparam real BIT_NS=1.0e9/9600.0;
`endif
async_receiver async_receiver_inst(
 .clk(sys_clk), .RxD(rx), .RxD_data_ready(rx_flag),
 .RxD_clear(rx_clear), .RxD_data(rx_data));

// Scoreboard observes only public outputs and compares independent input bytes.
always @(posedge sys_clk) begin
 #0.001;
 if(rx_flag !== 0 && rx_flag !== 1) $fatal(1,"Ready is unknown");
 if(rx_flag && !previous_flag) begin
  if(received>=queued) $fatal(1,"Unexpected/spurious received frame");
  if(rx_data !== expected[received])
   $fatal(1,"RX #%0d expected=%02h received=%02h",received+1,expected[received],rx_data);
  $display("PASS RX #%0d expected=%02h received=%02h latency_ns=%0.3f",received+1,expected[received],rx_data,$realtime-sent_at[received]);
  received=received+1;
 end
 previous_flag=rx_flag;
end

task automatic raw_frame(input logic [7:0] value,input real bit_ns,input logic good_stop);
 rx=0; #(bit_ns);
 for(integer b=0;b<8;b++) begin rx=value[b]; #(bit_ns); end
 rx=good_stop; #(bit_ns);
 rx=1;
endtask

task automatic send_and_check(input logic [7:0] value,input real bit_ns);
 expected[queued]=value; sent_at[queued]=$realtime; queued=queued+1;
 raw_frame(value,bit_ns,1'b1);
 #(2.0*BIT_NS);
 if(received!=queued) $fatal(1,"Frame missing: queued=%0d received=%0d",queued,received);
endtask

initial begin
 #40;
 if(rx_flag !== 0) $fatal(1,"Ready must initially be zero");
`ifndef SIMULATION
 #37; // Input is deliberately asynchronous to the 100 MHz clock.
`endif
 for(integer i=0;i<8;i++) send_and_check(i,BIT_NS);
 send_and_check(8'h55,BIT_NS); send_and_check(8'haa,BIT_NS);
 send_and_check(8'hff,BIT_NS); send_and_check(8'h80,BIT_NS);
 send_and_check(8'h01,BIT_NS); send_and_check(8'hfe,BIT_NS);
`ifdef SIMULATION
 for(integer i=0;i<256;i++) send_and_check(i,BIT_NS);
`else
 // Sweep arrival phase relative to the 8x sampling tick.
 for(integer i=0;i<16;i++) begin
  #(i*813+3);
  send_and_check((8'h96 ^ i),BIT_NS);
 end
 // Independent sender runs 1% faster/slower in bit duration.
 send_and_check(8'h55,BIT_NS*0.99);
 send_and_check(8'haa,BIT_NS*0.99);
 send_and_check(8'h55,BIT_NS*1.01);
 send_and_check(8'haa,BIT_NS*1.01);
 // Short idle-line glitch must not become a frame.
 rx=0; #2000; rx=1; #(3.0*BIT_NS);
 if(received!=queued || rx_flag!==0) $fatal(1,"Glitch was accepted");
 checks++; $display("PASS CHECK short idle glitch rejected");
`endif
 // A low stop bit must never assert data-ready.
 raw_frame(8'h00,BIT_NS,1'b0);
 #(3.0*BIT_NS);
 if(received!=queued || rx_flag!==0) $fatal(1,"Invalid stop bit accepted");
 checks++; $display("PASS CHECK low stop bit rejected");
 // The next valid frame must still work.
 send_and_check(8'h3c,BIT_NS);
 // Ready must stay asserted until explicitly cleared (no next frame here).
 auto_clear=0;
 send_and_check(8'ha6,BIT_NS);
 repeat(5) begin
  @(negedge sys_clk);
  if(rx_flag!==1 || rx_data!==8'ha6) $fatal(1,"Ready/data did not hold");
 end
 manual_clear=1;
 @(negedge sys_clk); manual_clear=0;
 if(rx_flag!==0) $fatal(1,"Clear did not acknowledge data");
 checks++; $display("PASS CHECK ready holds until clear");
 auto_clear=1;
 send_and_check(8'hc3,BIT_NS);
 // Adjacent frames, exactly one stop bit and no extra idle between them.
 expected[queued]=8'h12; sent_at[queued]=$realtime; queued++;
 raw_frame(8'h12,BIT_NS,1'b1);
 expected[queued]=8'h69; sent_at[queued]=$realtime; queued++;
 raw_frame(8'h69,BIT_NS,1'b1);
 #(3.0*BIT_NS);
 if(received!=queued) $fatal(1,"Back-to-back frames missing");
 checks++; $display("PASS CHECK back-to-back frames");
 $display("ALL %0d RX FRAMES AND %0d CHECKS PASSED",received,checks);
 $finish;
end
initial begin
 #100000000;
 $fatal(1,"Timeout: receiver did not finish");
end
endmodule
