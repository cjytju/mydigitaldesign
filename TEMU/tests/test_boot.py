from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

EMU = Path(__file__).resolve().parents[1] / "build/temu"
# lui $t0, 0x1234 / ori $t0, $t0, 0x5678 / temu_trap
PROGRAM = struct.pack("<III", 0x3C081234, 0x35085678, 0x4A000000)


class BootTest(unittest.TestCase):
    def boot(self, code=PROGRAM, data=b""):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "inst.bin").write_bytes(code)
            Path(tmp, "data.bin").write_bytes(data)
            return subprocess.run([EMU, "boot"], cwd=tmp, input="c\nq\n",
                                  text=True, capture_output=True, timeout=5)

    def test_reset_and_trap(self):
        for data in (b"", bytes(65536)):
            with self.subTest(size=len(data)):
                result = self.boot(data=data)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("HIT GOOD TRAP", result.stdout)
                self.assertIn("$pc = 0x80000008", result.stdout)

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
