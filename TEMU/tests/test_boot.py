from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

EMU = Path(__file__).resolve().parents[1] / "build/temu"
# lui $t0, 0x1234 / ori $t0, $t0, 0x5678 / temu_trap
PROGRAM = struct.pack("<III", 0x3C081234, 0x35085678, 0x4A000000)


class BootTest(unittest.TestCase):
    def boot(self, code=PROGRAM, data=b"", commands="c\nq\n"):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "inst.bin").write_bytes(code)
            Path(tmp, "data.bin").write_bytes(data)
            return subprocess.run([EMU, "boot"], cwd=tmp, input=commands,
                                  text=True, capture_output=True, timeout=5)

    def test_reset_and_trap(self):
        for data in (b"", bytes(65536)):
            with self.subTest(size=len(data)):
                result = self.boot(data=data)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("HIT GOOD TRAP", result.stdout)
                self.assertIn("$pc = 0x80000008", result.stdout)

    def test_steps_and_registers(self):
        result = self.boot(commands="info r\nsi\ninfo r\nsi\ninfo r\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = re.findall(r"^(\$\w+)\s+(0x\w+)", result.stdout, re.M)
        self.assertEqual(len(rows), 99)
        for i, value in enumerate([0, 0x12340000, 0x12345678]):
            regs = dict(rows[i*33:(i+1)*33])
            self.assertEqual(len(regs), 33)
            self.assertEqual(regs["$pc"], f"0x{0x80000000 + 4*i:08x}")
            self.assertEqual(regs["$t0"], f"0x{value:08x}")
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_count_and_end(self):
        code = struct.pack("<III", 0x3C1F8000, 0x37FF0001, 0x4A000000)
        result = self.boot(code, commands="si   2  \ninfo r\nsi 5\nsi\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"\$ra\s+0x80000001\s+2147483649")
        self.assertRegex(result.stdout, r"\$pc\s+0x80000008")
        self.assertEqual(result.stdout.count("HIT GOOD TRAP"), 1)
        self.assertIn("execution has ended", result.stdout)

    def test_bad_args_do_not_advance(self):
        result = self.boot(commands="si 0\nsi -1\nsi 4294967296\nsi 1 2\nsi x\ninfo\ninfo x\ninfo r\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Usage: si"), 5)
        self.assertEqual(result.stdout.count("Usage: info"), 2)
        self.assertRegex(result.stdout, r"\$pc\s+0x80000000")

    def test_logic_and_zero_extension(self):
        words = [
            0x3C08FFFF,  # lui  $t0, 0xffff
            0x3508A55A,  # ori  $t0, $t0, 0xa55a
            0x3109F00F,  # andi $t1, $t0, 0xf00f
            0x340A0FF0,  # ori  $t2, $zero, 0x0ff0
            0x012A5825,  # or   $t3, $t1, $t2
            0x010B4026,  # xor  $t0, $t0, $t3 (rd == rs)
            0x010B6024,  # and  $t4, $t0, $t3
            0x4A000000,
        ]
        result = self.boot(struct.pack("<8I", *words), commands="c\ninfo r\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HIT GOOD TRAP", result.stdout)
        regs = dict(re.findall(r"^(\$\w+)\s+(0x\w+)", result.stdout, re.M))
        self.assertEqual(regs["$t1"], "0x0000a00a")
        self.assertEqual(regs["$t3"], "0x0000affa")
        self.assertEqual(regs["$t0"], "0xffff0aa0")
        self.assertEqual(regs["$t4"], "0x00000aa0")

    def test_zero_is_immutable(self):
        # Each discarded write would otherwise produce a nonzero result.
        for word in (0x3C000001, 0x34000001, 0x3100FFFF, 0x01080024,
                     0x01080025, 0x01000026, 0x24000001, 0x01080021, 0x0008002A,
                     0x00080040, 0x00080006):
            with self.subTest(instruction=hex(word)):
                code = struct.pack("<4I", 0x3408FFFF, word, 0x34090001, 0x4A000000)
                result = self.boot(code, commands="c\ninfo r\nq\n")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertRegex(result.stdout, r"\$zero\s+0x00000000")
                self.assertRegex(result.stdout, r"\$t1\s+0x00000001")

    def test_addition_wrap_and_sign_extension(self):
        words = [
            0x2408FFFF,  # addiu $t0, $zero, -1
            0x24098000,  # addiu $t1, $zero, -32768
            0x240A7FFF,  # addiu $t2, $zero, 32767
            0x250B0001,  # addiu $t3, $t0, 1
            0x010A6021,  # addu  $t4, $t0, $t2
            0x3C0D7FFF,  # lui   $t5, 0x7fff
            0x35ADFFFF,  # ori   $t5, $t5, 0xffff
            0x25AE0001,  # addiu $t6, $t5, 1
            0x01AD6821,  # addu  $t5, $t5, $t5
        ]
        self.check_registers(words, [0xffffffff, 0xffff8000, 32767, 0,
                                      32766, 0xfffffffe, 0x80000000])

    def test_signed_less_than(self):
        words = [
            0x3C088000,  # lui $t0, 0x8000 (INT_MIN)
            0x2509FFFF,  # addiu $t1, $t0, -1 (INT_MAX)
            0x0109502A,  # slt $t2, $t0, $t1
            0x0128582A,  # slt $t3, $t1, $t0
            0x0108602A,  # slt $t4, $t0, $t0
            0x240DFFFF,  # addiu $t5, $zero, -1
            0x010D682A,  # slt $t5, $t0, $t5
        ]
        self.check_registers(words, [0x80000000, 0x7fffffff, 1, 0, 0, 1])

    def test_sll_boundaries_and_nop(self):
        words = [
            0x2408FFFF,  # addiu $t0, $zero, -1
            0x00084800,  # sll $t1, $t0, 0
            0x000857C0,  # sll $t2, $t0, 31
            0x00000000,  # nop
            0x00084100,  # sll $t0, $t0, 4
        ]
        self.check_registers(words, [0xfffffff0, 0xffffffff, 0x80000000])

    def test_srlv_uses_low_five_bits(self):
        for count in (0, 1, 31, 32, 33, 0xffff):
            with self.subTest(count=count):
                words = [
                    0x3C088000,          # lui $t0, 0x8000
                    0x35080003,          # ori $t0, $t0, 3
                    0x34090000 | count,  # ori $t1, $zero, count
                    0x01284806,          # srlv $t1, $t0, $t1
                ]
                self.check_registers(words, [0x80000003, 0x80000003 >> (count % 32)])

    def check_registers(self, words, expected, data=b""):
        code = struct.pack(f"<{len(words)+1}I", *words, 0x4A000000)
        result = self.boot(code, data=data, commands="c\ninfo r\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HIT GOOD TRAP", result.stdout)
        regs = dict(re.findall(r"^(\$\w+)\s+(0x\w+)", result.stdout, re.M))
        for i, value in enumerate(expected):
            self.assertEqual(regs[f"$t{i}"], f"0x{value:08x}", f"$t{i}")

    def test_load_signed_bytes_and_word(self):
        words = [
            0x3C088001,  # lui $t0, 0x8001
            0x25080004,  # addiu $t0, $t0, 4
            0x8109FFFC,  # lb $t1, -4($t0)
            0x810AFFFD,  # lb $t2, -3($t0)
            0x810BFFFE,  # lb $t3, -2($t0)
            0x8D00FFFC,  # lw $zero, -4($t0)
            0x8100FFFF,  # lb $zero, -1($t0)
            0x00006025,  # or $t4, $zero, $zero
            0x8D08FFFC,  # lw $t0, -4($t0)
        ]
        self.check_registers(words, [0x42ff807f, 127, 0xffffff80, 0xffffffff, 0],
                             data=bytes.fromhex("7f 80 ff 42"))

    def test_word_store_and_byte_replacement(self):
        words = [
            0x3C088001,  # lui $t0, 0x8001
            0x25080008,  # addiu $t0, $t0, 8
            0x3C094455,  # lui $t1, 0x4455
            0x35296677,  # ori $t1, $t1, 0x6677
            0xAD09FFFC,  # sw $t1, -4($t0)
            0x810AFFFC,  # lb $t2, -4($t0)
            0x810BFFFF,  # lb $t3, -1($t0)
            0xA109FFFF,  # sb $t1, -1($t0) at end of burst
            0x8D0CFFFC,  # lw $t4, -4($t0)
            0x8D0D0000,  # lw $t5, 0($t0) must remain unchanged
        ]
        self.check_registers(words, [0x80010008, 0x44556677, 0x77, 0x44,
                                      0x77556677, 0xdeadbeef],
                             data=struct.pack("<III", 0, 0, 0xdeadbeef))

    def test_branch_decisions(self):
        # A taken branch skips the marker, a fall-through executes it.
        cases = [
            (0x11090001, 7, 7, True),   # beq $t0, $t1, +1
            (0x11090001, 7, 8, False),
            (0x15090001, 7, 7, False),  # bne $t0, $t1, +1
            (0x15090001, 7, 8, True),
            (0x19000001, -1, 0, True),  # blez $t0, +1
            (0x19000001, 0, 0, True),
            (0x19000001, 1, 0, False),
        ]
        for branch, a, b, taken in cases:
            with self.subTest(branch=hex(branch), a=a, b=b):
                words = [0x24080000 | (a & 0xffff), 0x24090000 | b,
                         branch, 0x240a0001]
                self.check_registers(words, [a & 0xffffffff, b, int(not taken)])

    def test_backward_branch_and_single_step(self):
        code = struct.pack("<4I",
                           0x24080002,  # addiu $t0, $zero, 2
                           0x2508ffff,  # addiu $t0, $t0, -1
                           0x1500fffe,  # bne $t0, $zero, -2
                           0x4a000000)
        result = self.boot(code, commands="si 3\ninfo r\nsi 2\ninfo r\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(re.findall(r"^\$pc\s+(0x\w+)", result.stdout, re.M),
                         ["0x80000004", "0x8000000c"])
        self.assertEqual(re.findall(r"^\$t0\s+(0x\w+)", result.stdout, re.M),
                         ["0x00000001", "0x00000000"])
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_scan_words(self):
        code = struct.pack("<II", 0x3c088001, 0x4a000000)
        result = self.boot(code, bytes.fromhex("78 56 34 12 ff 00 aa bb"),
                           "x 2 $pc\nsi\nx 2   $t0\nx 1 65536\nx 1 0X80010004\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(re.findall(r"^0x.*", result.stdout, re.M), [
            "0x80000000: 0x3c088001", "0x80000004: 0x4a000000",
            "0x80010000: 0x12345678", "0x80010004: 0xbbaa00ff",
            "0x00010000: 0x12345678", "0x80010004: 0xbbaa00ff"])

    def test_invalid_scan_recovers(self):
        result = self.boot(commands="x\nx 0 0\nx -1 0\nx 1 $bad\nx 1 0x100000000\n"
                           "x 2 0x8001fffc\nx 4294967296 0\nx 1 0x8001fffc\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Usage: x"), 5)
        self.assertEqual(result.stdout.count("Scan outside"), 2)
        self.assertEqual(re.findall(r"^0x.*", result.stdout, re.M),
                         ["0x8001fffc: 0x00000000"])
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_expression_precedence(self):
        cases = [
            ("2+3*4", 14), ("(2+3)*4", 20), ("24 / 4 / 2", 3),
            ("12-6-4", 2), ("0xFFFFFFFF + 1", 0), ("-1", 0xffffffff),
            ("2 * -3 + 7", 1), ("!!2", 1), ("0 || 1 && 0", 0),
            ("1 || 0 && 0", 1), ("!0 == 1 && 2 != 3", 1),
            ("0X10 >= 016 && 3 < 4 && 2 <= 3 && 4 > 1", 1),
            ("0 && (1/0)", 0), ("1 || *0xffffffff", 1),
        ]
        result = self.boot(commands="".join(f"p {e}\n" for e, _ in cases) + "q\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(re.findall(r"^\d+ \(0x\w+\)", result.stdout, re.M),
                         [f"{v} (0x{v:08x})" for _, v in cases])

    def test_registers_dereference_and_scan(self):
        code = struct.pack("<II", 0x3c088001, 0x4a000000)
        result = self.boot(code, struct.pack("<II", 2, 19),
                           "p *$pc\nsi\np $pc == 0x80000004\n"
                           "p *$t0 * *($t0 + 4)\nx 1 ($t0 + 2*2)\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("(0x3c088001)", result.stdout)
        self.assertIn("1 (0x00000001)", result.stdout)
        self.assertIn("38 (0x00000026)", result.stdout)
        self.assertIn("0x80010004: 0x00000013", result.stdout)

    def test_expression_errors_recover(self):
        bad = ["", "()", "(1", "1)", "$t00", "$bad", "1 2", "1/0", "0x",
               "0x100000000", "1 || (2+)", "*0x8001fffd", "!"*200+"1", "2+"]
        result = self.boot(commands="".join(f"p {e}\n" for e in bad)
                           + "x 1 4/0\np 6*7\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Invalid expression"), len(bad))
        self.assertIn("Usage: x", result.stdout)
        self.assertIn("42 (0x0000002a)", result.stdout)
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_simultaneous_watchpoints_and_resume(self):
        result = self.boot(commands="w $t0\nw $t0 + 1\nsi 10\ninfo w\n"
                           "d 0\nc\ninfo w\nd 1\ninfo w\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Watchpoint 0 triggered"), 1)
        self.assertEqual(result.stdout.count("Watchpoint 1 triggered"), 2)
        self.assertIn("0\t$t0\t0x12340000", result.stdout)
        self.assertIn("1\t$t0 + 1\t0x12340001", result.stdout)
        self.assertIn("Old value = 0x12340001\nNew value = 0x12345679", result.stdout)
        self.assertIn("No watchpoints", result.stdout)
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_pc_breakpoint(self):
        result = self.boot(commands="w $pc == 0x80000004\nc\ninfo r\nd 0\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Old value = 0x00000000\nNew value = 0x00000001", result.stdout)
        self.assertRegex(result.stdout, r"\$pc\s+0x80000004")
        self.assertRegex(result.stdout, r"\$t0\s+0x12340000")
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_watchpoint_pool_and_bad_arguments(self):
        commands = ("w\nw $bad\nd -1\nd 2x\nd 0\n" + "w $pc\n"*32
                    + "w 1\nd 15\nw $t0\ninfo w\nq\n")
        result = self.boot(commands=commands)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Invalid watch expression"), 2)
        self.assertEqual(result.stdout.count("Usage: d N"), 2)
        self.assertIn("No watchpoint 0", result.stdout)
        self.assertEqual(result.stdout.count("Watchpoint pool full"), 1)
        self.assertIn("15\t$t0\t0x00000000", result.stdout)
        self.assertEqual(result.stdout.count("\t$pc\t"), 31)

    def test_watchpoint_invalid_then_recovers(self):
        code = struct.pack("<4I", 0x24080001, 0, 0x24080000, 0x4a000000)
        result = self.boot(code, commands="w 1 / (1 - $t0)\nc\ninfo w\nc\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Watchpoint 0 triggered"), 2)
        self.assertIn("New value unavailable", result.stdout)
        self.assertIn("Old value unavailable\nNew value = 0x00000001", result.stdout)
        self.assertIn("HIT GOOD TRAP", result.stdout)

    def test_memory_watchpoint(self):
        code = struct.pack("<4I", 0x3c088001, 0x2409002a, 0xad090000, 0x4a000000)
        result = self.boot(code, commands="w *0x80010000\nc\ninfo w\nc\nc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0\t*0x80010000\t0x0000002a", result.stdout)
        self.assertEqual(result.stdout.count("HIT GOOD TRAP"), 1)
        self.assertIn("execution has ended", result.stdout)

    def test_trace_resume_and_filtering(self):
        words = [
            0x34080001,  # ori $t0, $zero, 1
            0x35080000,  # same value is still a write
            0x340000ff,  # discarded write to $zero
            0x15080001,  # bne not taken
            0x11080001,  # beq taken
            0x340900ff,  # skipped under the no-delay-slot model
            0x2409ffff,  # addiu $t1, $zero, -1
            0x4a000000,
        ]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "inst.bin").write_bytes(struct.pack("<8I", *words))
            Path(tmp, "data.bin").write_bytes(b"")
            trace = Path(tmp, "golden_trace.txt")
            trace.write_text("stale\n")
            result = subprocess.run([EMU, "trace"], cwd=tmp, text=True,
                                    input="si\nw $t1\nc\nc\nq\n", capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Watchpoint 0 triggered", result.stdout)
            self.assertIn("HIT GOOD TRAP", result.stdout)
            self.assertEqual(trace.read_text().splitlines(), [
                "reference: PC = 0x80000000, wb_rf_wnum = 0x08, wb_rf_wdata = 0x00000001",
                "reference: PC = 0x80000004, wb_rf_wnum = 0x08, wb_rf_wdata = 0x00000001",
                "reference: PC = 0x80000018, wb_rf_wnum = 0x09, wb_rf_wdata = 0xffffffff",
            ])

    def test_invalid_segments(self):
        for code, data, name in [(b"", b"", "inst.bin"), (b"abc", b"", "inst.bin"),
                                 (bytes(65540), b"", "inst.bin"),
                                 (PROGRAM, bytes(65537), "data.bin")]:
            with self.subTest(code=len(code), data=len(data)):
                result = self.boot(code, data)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)


if __name__ == "__main__":
    unittest.main()
