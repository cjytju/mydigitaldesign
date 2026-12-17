`timescale 1ns / 1ps

module alu(
    input        [31 : 0] A,
    input        [31 : 0] B,
    input        [3  : 0] aluop,
    output logic [31 : 0] alures,
    output logic          ZF,
    output logic          OF
);

    localparam AND  = 4'b0000;
    localparam OR   = 4'b0001;
    localparam XOR  = 4'b0010;
    localparam NAND = 4'b0011;
    localparam NOT  = 4'b0100;
    localparam SLL  = 4'b0101;
    localparam SRL  = 4'b0110;
    localparam SRA  = 4'b0111;
    localparam MULU = 4'b1000;
    localparam MUL  = 4'b1001;
    localparam ADD  = 4'b1010;
    localparam ADDU = 4'b1011;
    localparam SUB  = 4'b1100;
    localparam SUBU = 4'b1101;
    localparam SLT  = 4'b1110;
    localparam SLTU = 4'b1111;

    logic [31:0] b_adder;
    logic        cin_adder;
    logic [31:0] sum;
    logic        cout;
    logic [31:0] product;
    logic signed [31:0] sproduct;

    // 减法复用同一个加法器：A + ~B + 1
    assign b_adder   = (aluop == SUB || aluop == SUBU || aluop == SLT || aluop == SLTU) ? ~B : B;
    assign cin_adder = (aluop == SUB || aluop == SUBU || aluop == SLT || aluop == SLTU);

    rca u_rca(
        .A   (A),
        .B   (b_adder),
        .cin (cin_adder),
        .S   (sum),
        .cout(cout)
    );

    assign product  = A * B;
    assign sproduct = $signed(A) * $signed(B);

    always_comb begin
        OF = 1'b0;

        case (aluop)
            AND:  alures = A & B;
            OR:   alures = A | B;
            XOR:  alures = A ^ B;
            NAND: alures = ~(A & B);
            NOT:  alures = ~A;
            SLL:  alures = A << B[4:0];
            SRL:  alures = A >> B[4:0];
            SRA:  alures = $signed(A) >>> B[4:0];
            MULU: alures = product;
            MUL:  alures = sproduct;

            ADD: begin
                alures = sum;
                OF = (A[31] & B[31] & ~sum[31]) | (~A[31] & ~B[31] & sum[31]);
            end

            ADDU: alures = sum;

            SUB: begin
                alures = sum;
                OF = (A[31] & ~B[31] & ~sum[31]) | (~A[31] & B[31] & sum[31]);
            end

            SUBU: alures = sum;

            SLT:  alures = (((A[31] & ~B[31]) | (~(A[31] ^ B[31]) & sum[31])) ? 32'd1 : 32'd0);
            SLTU: alures = ((~cout) ? 32'd1 : 32'd0);

            default: alures = 32'd0;
        endcase

        ZF = (alures == 32'd0);
    end

endmodule