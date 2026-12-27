from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AssemblyTest(unittest.TestCase):
    def run_example(self, name, scan):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "mips_sc")
            shutil.copytree(ROOT / "mips_sc", src, ignore=shutil.ignore_patterns(
                "build", "convert", "*.bin", "*.coe"))
            subprocess.run(["make", "-C", src, f"USER_PROGRAM={name}"], check=True)
            result = subprocess.run([ROOT / "build/temu", name], cwd=tmp,
                                    input=f"c\ninfo r\n{scan}\nq\n",
                                    text=True, capture_output=True, timeout=10)
            self.trace = Path(tmp, "golden_trace.txt").read_text().splitlines()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HIT GOOD TRAP", result.stdout)
        regs = dict(re.findall(r"^(\$\w+)\s+(0x\w+)", result.stdout, re.M))
        return regs, result.stdout

    def test_group3_trace(self):
        regs, output = self.run_example("group3", "x 1 $s0")
        self.assertEqual(regs["$v0"], "0x0000002a")
        self.assertIn("0x80010000: 0x0000ff80", output)
        # Expected PC offsets, destination numbers and data, in execution order.
        writes = [
            (0x00, 16, 0x80010000), (0x04, 8, 0x80), (0x08, 9, 0xffffffff),
            (0x0c, 10, 0xf), (0x10, 11, 0x8f), (0x14, 12, 0xf),
            (0x18, 13, 0x1e), (0x1c, 14, 1), (0x20, 15, 0x100),
            (0x24, 17, 0x80), (0x30, 18, 0xff80), (0x34, 19, 0xffffff80),
            (0x50, 2, 42),
        ]
        self.assertEqual(self.trace, [
            f"reference: PC = 0x{0x80000000+offset:08x}, wb_rf_wnum = 0x{rd:02x}, wb_rf_wdata = 0x{value:08x}"
            for offset, rd, value in writes])

    def test_logic(self):
        regs, output = self.run_example("logic", "x 1 0x80000000")
        self.assertEqual(regs["$t0"], "0x00001010")
        self.assertIn("0x80000000: 0x3c011010", output)

    def test_mem(self):
        regs, output = self.run_example("mem", "x 3 $s0")
        self.assertEqual(regs["$v0"], "0x44556677")
        self.assertIn("0x80010000: 0xffeeddcc", output)
        self.assertIn("0x80010008: 0x44556677", output)


if __name__ == "__main__":
    unittest.main()
