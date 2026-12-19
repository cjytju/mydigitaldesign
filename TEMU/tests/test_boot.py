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
                     0x01080025, 0x01000026):
            with self.subTest(instruction=hex(word)):
                code = struct.pack("<4I", 0x3408FFFF, word, 0x34090001, 0x4A000000)
                result = self.boot(code, commands="c\ninfo r\nq\n")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertRegex(result.stdout, r"\$zero\s+0x00000000")
                self.assertRegex(result.stdout, r"\$t1\s+0x00000001")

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
