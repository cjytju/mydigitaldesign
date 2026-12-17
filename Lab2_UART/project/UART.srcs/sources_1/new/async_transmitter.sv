// RS-232 TX module, based on the supplied framework.
// (c) fpga4fun.com & KNJN LLC - 2003 to 2016
// Completed for Lab2: 8N1, LSB first.
// Define SIMULATION through simulation compiler options only.
module async_transmitter(
    input clk, input TxD_start, input [7:0] TxD_data,
    output logic TxD, output logic TxD_busy
);
parameter ClkFrequency = 100000000;
parameter Baud = 9600;
`ifdef SIMULATION
wire BitTick = 1'b1;
`else
wire BitTick;
BaudTickGen #(ClkFrequency, Baud) tickgen(
    .clk(clk), .enable(TxD_busy), .tick(BitTick));
`endif
localparam [3:0] IDLE=4'h0, START=4'h4,
    D0=4'h8, D1=4'h9, D2=4'ha, D3=4'hb,
    D4=4'hc, D5=4'hd, D6=4'he, D7=4'hf, STOP=4'h2;
logic [3:0] TxD_state = IDLE;
wire TxD_ready = (TxD_state == IDLE);
logic [2:0] bit_cnt = 0;
logic [7:0] data_latched = 0;
assign TxD_busy = ~TxD_ready;
// Latch data and reset bit index only when accepting an idle request.
always_ff @(posedge clk) begin
    if (TxD_ready && TxD_start) begin
        data_latched <= TxD_data;
        bit_cnt <= 0;
    end else if (BitTick && TxD_state[3] && bit_cnt != 3'd7)
        bit_cnt <= bit_cnt + 1'b1;
end
always_ff @(posedge clk) begin
    case (TxD_state)
        IDLE: if (TxD_start) TxD_state <= START;
        START: if (BitTick) TxD_state <= D0;
        D0,D1,D2,D3,D4,D5,D6:
            if (BitTick) TxD_state <= TxD_state + 1'b1;
        D7: if (BitTick) TxD_state <= STOP;
        STOP: if (BitTick) TxD_state <= IDLE;
        default: TxD_state <= IDLE;
    endcase
end
// Only data states D0..D7 have bit 3 set in this encoding.
always_comb begin
    case (TxD_state)
        START: TxD = 1'b0;
        D0,D1,D2,D3,D4,D5,D6,D7: TxD = data_latched[bit_cnt];
        default: TxD = 1'b1; // STOP and IDLE
    endcase
end
endmodule
