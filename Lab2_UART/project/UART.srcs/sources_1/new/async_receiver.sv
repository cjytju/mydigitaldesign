// RS-232 RX module, based on the supplied framework.
// (c) fpga4fun.com & KNJN LLC - 2003 to 2016
// Completed for Lab2: 8 data bits, one stop bit, no parity, LSB first.
module async_receiver(
    input clk,
    input RxD,
    output logic RxD_data_ready,
    input RxD_clear,
    output logic [7:0] RxD_data
);
parameter ClkFrequency = 100000000;
parameter Baud = 9600;
parameter Oversampling = 8;
localparam [3:0] IDLE=4'h0, START=4'h1,
    D0=4'h8, D1=4'h9, D2=4'ha, D3=4'hb,
    D4=4'hc, D5=4'hd, D6=4'he, D7=4'hf, STOP=4'h2;
// Shared by both compilation modes (unlike the original skeleton).
logic [3:0] RxD_state = IDLE;
logic [7:0] shift_reg = 0;
logic data_ready = 0;
assign RxD_data_ready = data_ready;
`ifdef SIMULATION
wire RxD_bit = RxD;
wire sampleNow = 1'b1;
`else
// Supplied front end: 8x tick, sample phase, two-stage sync, saturating filter.
logic OversamplingTick;
BaudTickGen #(ClkFrequency, Baud, Oversampling) tickgen(.clk(clk), .enable(1'b1), .tick(OversamplingTick));

function integer log2(input integer v); begin log2=0; while(v>>log2) log2=log2+1; end endfunction
localparam l2o = log2(Oversampling);
logic [l2o-2:0] OversamplingCnt = 0;
always_ff @(posedge clk) if(OversamplingTick) OversamplingCnt <= (RxD_state==0) ? 1'd0 : OversamplingCnt + 1'd1;
logic sampleNow;assign sampleNow = OversamplingTick && (OversamplingCnt==Oversampling/2-1);
logic [1:0] RxD_sync = 2'b11;
always_ff @(posedge clk) if(OversamplingTick) RxD_sync <= {RxD_sync[0], RxD};
logic [1:0] Filter_cnt = 2'b11;
logic RxD_bit = 1'b1;
always_ff @(posedge clk)
if(OversamplingTick)
begin
	if(RxD_sync[1]==1'b1 && Filter_cnt!=2'b11)
	   Filter_cnt <= Filter_cnt + 1'd1;
	else if(RxD_sync[1]==1'b0 && Filter_cnt!=2'b00)
	   Filter_cnt <= Filter_cnt - 1'd1;
	if(Filter_cnt==2'b11) RxD_bit <= 1'b1;
	else if(Filter_cnt==2'b00) RxD_bit <= 1'b0;
end
`endif

always_ff @(posedge clk) begin
    case (RxD_state)
        IDLE: if (!RxD_bit)
`ifdef SIMULATION
            RxD_state <= D0; // Fast mode consumes the start bit immediately.
`else
            RxD_state <= START;
`endif
        START: if (sampleNow)
            RxD_state <= RxD_bit ? IDLE : D0; // Reject a false start.
        D0,D1,D2,D3,D4,D5,D6:
            if (sampleNow) RxD_state <= RxD_state + 1'b1;
        D7: if (sampleNow) RxD_state <= STOP;
        STOP: if (sampleNow) RxD_state <= IDLE;
        default: RxD_state <= IDLE;
    endcase
end

// Incoming bits arrive d0 first. Insert at MSB and shift right; after eight
// samples the register contains {d7,d6,d5,d4,d3,d2,d1,d0}.
always_ff @(posedge clk)
    if (sampleNow && RxD_state[3])
        shift_reg <= {RxD_bit, shift_reg[7:1]};
assign RxD_data = shift_reg;

// Data is valid only after sampling a HIGH stop bit. Hold until acknowledged.
// Preserve the supplied clear-first priority when clear and completion coincide.
always_ff @(posedge clk) begin
    if (RxD_clear) data_ready <= 1'b0;
    else if (sampleNow && RxD_state == STOP && RxD_bit)
        data_ready <= 1'b1;
end
endmodule
