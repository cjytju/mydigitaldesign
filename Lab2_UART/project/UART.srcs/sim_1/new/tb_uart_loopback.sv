`timescale 1ns / 1ps
module tb_uart_loopback;
logic sys_clk=0;
always #5 sys_clk=~sys_clk;
logic rxd=1;
wire txd;
top dut(.clk(sys_clk),.rxd(rxd),.txd(txd));
`ifdef SIMULATION
localparam real BIT_NS=10.0;
localparam real GAP_NS=20.0;
`else
localparam real BIT_NS=1.0e9/9600.0;
localparam real GAP_NS=0.0;
`endif
logic [7:0] expected[0:1023];
realtime sent_at[0:1023];
integer queued=0, returned=0, rx_accepted=0, tx_accepted=0, simultaneous=0;
logic [7:0] echo_data=0;
logic echo_done=0;
realtime echo_start, echo_latency;
string message="Hello UART 123!";

// Observe the actual buffer handshakes at the edge that consumes them.
always @(posedge sys_clk) begin
 if(dut.U0.ext_uart_clear) rx_accepted=rx_accepted+1;
 if(dut.U0.ext_uart_start) tx_accepted=tx_accepted+1;
 if(dut.U0.ext_uart_clear && dut.U0.ext_uart_start)
  simultaneous=simultaneous+1;
end

// Independent host decoder: inspect only txd at nominal bit centres.
initial forever begin
 @(negedge txd);
 echo_start=$realtime;
 echo_done=0;
 #(BIT_NS/2.0);
 if(txd !== 0) $fatal(1,"Echo start bit invalid");
 for(integer b=0;b<8;b++) begin
  #(BIT_NS);
  echo_data[b]=txd;
 end
 #(BIT_NS);
 if(txd !== 1) $fatal(1,"Echo stop bit invalid");
 if(returned>=queued) $fatal(1,"Unexpected duplicate echo");
 if(echo_data !== expected[returned])
  $fatal(1,"Echo #%0d expected=%02h got=%02h",returned+1,expected[returned],echo_data);
 echo_latency=$realtime-sent_at[returned];
 $display("PASS ECHO #%0d expected=%02h returned=%02h latency_ns=%0.3f",returned+1,expected[returned],echo_data,echo_latency);
 returned++;
 echo_done=1;
end

task automatic send_byte(input logic [7:0] value,input real gap_ns);
 expected[queued]=value;sent_at[queued]=$realtime;queued++;
 rxd=0; #(BIT_NS);
 for(integer b=0;b<8;b++) begin rxd=value[b]; #(BIT_NS); end
 rxd=1; #(BIT_NS);
 #(gap_ns);
endtask

task automatic drain;
 wait(returned==queued);
 #(2.0*BIT_NS);
 if(txd !== 1 || dut.U0.ext_uart_busy !== 0 || dut.U0.ext_uart_avai !== 0)
  $fatal(1,"Pipeline did not return to idle");
 if(rx_accepted!=queued || tx_accepted!=queued)
  $fatal(1,"Handshake counts wrong: queued=%0d rx=%0d tx=%0d",queued,rx_accepted,tx_accepted);
 // Keep fast-mode input changes on falling clock edges.
 @(negedge sys_clk);
endtask

initial begin
 #40;
`ifndef SIMULATION
 #37;
`endif
 send_byte(8'h05,GAP_NS); drain;
 $display("PASS GROUP single 0x05 echo");
 for(integer i=0;i<8;i++) send_byte(i,GAP_NS);
 send_byte(8'h55,GAP_NS);send_byte(8'haa,GAP_NS);
 send_byte(8'h00,GAP_NS);send_byte(8'hff,GAP_NS);
 send_byte(8'h01,GAP_NS);send_byte(8'h80,GAP_NS);
 drain;
 $display("PASS GROUP directed bytes");
 for(integer i=0;i<message.len();i++) send_byte(message[i],GAP_NS);
 drain;
 $display("PASS GROUP ASCII Hello UART 123!");
`ifdef SIMULATION
 for(integer i=0;i<256;i++) send_byte(i,GAP_NS);
 drain;
 $display("PASS GROUP all 256 byte values");
 // Finite zero-gap burst reaches the simultaneous consume/refill case.
 for(integer i=0;i<11;i++) send_byte((8'hb0+i),0.0);
 drain;
 if(simultaneous==0) $fatal(1,"Consume/refill collision was not exercised");
 $display("PASS GROUP 11 adjacent frames and simultaneous consume/refill");
`else
 // Real 9600 baud: 32 adjacent frames with exactly one stop bit each.
 for(integer i=0;i<32;i++) send_byte((8'h90^i),0.0);
 drain;
 $display("PASS GROUP 32 adjacent frames at 9600 baud");
`endif
 $display("ALL %0d LOOPBACK BYTES PASSED rx=%0d tx=%0d simultaneous=%0d",returned,rx_accepted,tx_accepted,simultaneous);
 $finish;
end
initial begin
 #200000000;
 $fatal(1,"Timeout: full loopback did not finish");
end
endmodule
