import tkinter as tk
import struct
import sys
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gui import Debugger, ROOT

# Use a private directory on the same drive so WSL can run the copied core.
with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
    folder = Path(tmp)
    (folder / "build").mkdir()
    for name in ["inst.bin", "data.bin", "build/temu"]:
        shutil.copy2(ROOT / name, folder / name)
    root = tk.Tk()
    app = Debugger(root, folder)
    try:
        root.update()
        print(root.geometry(), root.winfo_reqwidth(), root.winfo_reqheight())
        assert root.winfo_ismapped()
        assert app.pc.get().endswith("80000000")
        app.buttons["单步"].invoke()
        assert app.regvals["$s0"] == "0x80010000"
        app.expression.set("$s0 + 4")
        app.evaluate()
        assert "0x80010004" in app.log.get("1.0", "end")
        app.watch.set("$t0")
        app.add()
        app.buttons["运行"].invoke()
        root.update()
        assert app.state.get() == "监视点触发"
        assert app.pc.get().endswith("80000008")
        assert app.points.exists("0")
        app.points.selection_set("0")
        app.delete()
        assert not app.points.get_children()
        app.address.set("$s0")
        app.buttons["运行"].invoke()
        root.update()
        assert app.ended and app.regvals["$v0"] == "0x0000002a"
        assert app.memory.item(app.memory.get_children()[0], "values")[1] == "0x0000ff80"
        assert len((folder / "golden_trace.txt").read_text().splitlines()) == 13
        (folder / "inst.bin").write_bytes(struct.pack("<I", 0x1000ffff))
        app.buttons["复位"].invoke()
        assert app.regvals["$s0"] == "0x00000000"
        app.buttons["运行"].invoke()
        assert app.timer is not None
        app.buttons["暂停"].invoke()
        root.update()
        assert app.timer is None and app.state.get() == "已暂停"
        print("PASS: group3 GUI, trace, reset and loop pause")
    finally:
        app.close()
