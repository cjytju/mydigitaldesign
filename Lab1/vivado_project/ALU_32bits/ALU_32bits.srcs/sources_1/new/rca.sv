`timescale 1ns / 1ps

module rca(
    input  [31:0] A,
    input  [31:0] B,
    input         cin,
    output [31:0] S,
    output        cout
);

    logic [32:0] c;
    assign c[0] = cin;

    genvar i;
    generate
        for (i = 0; i < 32; i = i + 1) begin : gen_fa
            fulladder fa(
                .A   (A[i]),
                .B   (B[i]),
                .Cin (c[i]),
                .S   (S[i]),
                .Cout(c[i+1])
            );
        end
    endgenerate

    assign cout = c[32];

endmodule