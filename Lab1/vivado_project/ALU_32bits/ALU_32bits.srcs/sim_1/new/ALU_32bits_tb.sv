`timescale 1ns / 1ps

module ALU_32bits_tb();

    logic [31:0] A;
    logic [31:0] B;
    logic [3:0]  aluop;
    logic [31:0] alures;
    logic        ZF;
    logic        OF;

    alu dut(
        .A     (A),
        .B     (B),
        .aluop (aluop),
        .alures(alures),
        .ZF    (ZF),
        .OF    (OF)
    );

    integer fd;
    integer code;
    integer tests  = 0;
    integer errors = 0;

    logic [31:0] exp_res;
    logic        exp_zf;
    logic        exp_of;

    initial begin
        // 向量文件必须与仿真工作目录一致：
        // ALU_32bits.sim/sim_1/behav/xsim/alu_vectors.txt
        fd = $fopen("alu_vectors.txt", "r");
        if (fd == 0) begin
            $display("ERROR: cannot open alu_vectors.txt");
            $display("Copy it into ALU_32bits.sim/sim_1/behav/xsim/");
            $finish;
        end

        $display("=== ALU automated test start ===");

        while (!$feof(fd)) begin
            code = $fscanf(fd, "%h %h %h %h %b %b",
                           A, B, aluop, exp_res, exp_zf, exp_of);
            if (code == 6) begin
                #1;
                tests = tests + 1;

                if ((alures !== exp_res) || (ZF !== exp_zf) || (OF !== exp_of)) begin
                    errors = errors + 1;
                    $display("FAIL #%0d: A=%h B=%h op=%h | got res=%h ZF=%b OF=%b | expect res=%h ZF=%b OF=%b",
                             tests, A, B, aluop, alures, ZF, OF, exp_res, exp_zf, exp_of);
                end
            end
        end

        $fclose(fd);

        $display("========================================");
        if (errors == 0)
            $display("ALL %0d TESTS PASSED", tests);
        else
            $display("TESTS FAILED: %0d errors in %0d tests", errors, tests);

        $finish;
    end

endmodule
