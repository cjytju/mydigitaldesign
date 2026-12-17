// One-byte UART echo buffer. RX and TX use the same configured baud rate.
module uart_loopback #(
    parameter BAUD_RATE = 9600,
    parameter CLK_HZ = 100_000_000
)(
    input rxd,
    output logic txd,
    input clk
);
wire [7:0] ext_uart_rx;
logic [7:0] ext_uart_buffer = 0;
wire [7:0] ext_uart_tx;
wire ext_uart_ready, ext_uart_clear, ext_uart_busy;
wire ext_uart_start;
logic ext_uart_avai = 0;

async_receiver #(.ClkFrequency(CLK_HZ), .Baud(BAUD_RATE)) ext_uart_r(
    .clk(clk), .RxD(rxd), .RxD_data_ready(ext_uart_ready),
    .RxD_clear(ext_uart_clear), .RxD_data(ext_uart_rx));

// The transmitter latches data on the same edge on which start is accepted.
assign ext_uart_tx = ext_uart_buffer;
assign ext_uart_start = ext_uart_avai && !ext_uart_busy;
// A new byte fits if the buffer is empty or its old byte is being consumed.
assign ext_uart_clear = ext_uart_ready && (!ext_uart_avai || ext_uart_start);

always_ff @(posedge clk) begin
    if (ext_uart_start)
        ext_uart_avai <= 1'b0;
    // New data wins the valid-flag update when push and pop coincide.
    // Nonblocking assignments let TX latch the OLD buffer on this same edge.
    if (ext_uart_clear) begin
        ext_uart_buffer <= ext_uart_rx;
        ext_uart_avai <= 1'b1;
    end
end

async_transmitter #(.ClkFrequency(CLK_HZ), .Baud(BAUD_RATE)) ext_uart_t(
    .clk(clk), .TxD_start(ext_uart_start), .TxD_data(ext_uart_tx),
    .TxD(txd), .TxD_busy(ext_uart_busy));
endmodule
