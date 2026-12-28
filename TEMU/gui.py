"""Local Tk frontend. All execution, evaluation and memory access stay in TEMU."""
import os
from pathlib import Path
import re
import subprocess
import tkinter as tk
from tkinter import ttk

ROOT = Path(__file__).resolve().parent
INK, TEAL, BG = "#15283e", "#007766", "#edf2f5"
MONO = ("Consolas" if os.name == "nt" else "DejaVu Sans Mono", 11)


class Core:
    def __init__(self, folder):
        for name in ("build/temu", "inst.bin", "data.bin"):
            if not (folder / name).is_file():
                raise RuntimeError(f"缺少 {name}，请按 README 编译后点击复位")
        cmd = ["env", "TEMU_GUI=1", "./build/temu", "inst.bin"]
        if os.name == "nt":
            cmd = ["wsl.exe", "-d", "Ubuntu", "--"] + cmd
        self.proc = subprocess.Popen(cmd, cwd=folder, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     encoding="utf-8", errors="replace")
        try:
            self.read()
        except Exception:
            self.close()
            raise

    def read(self):
        lines = []
        for line in self.proc.stdout:
            if line.strip() == "@TEMU_READY":
                return re.sub(r"\x1b\[[0-9;]*m", "", "".join(lines)).strip()
            lines.append(line)
        raise RuntimeError("".join(lines)[-400:] or "仿真进程已退出")

    def send(self, command):
        if "\n" in command or "\r" in command:
            raise ValueError("请只输入一行")
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()
        return self.read()

    def close(self):
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
        self.proc.stdout.close()


class Debugger:
    def __init__(self, root, folder=ROOT):
        self.root, self.folder = root, folder
        self.core = self.timer = None
        self.ended = False
        root.title("TEMU   /   MiniMIPS32 Lite")
        root.geometry("1050x790")
        root.minsize(930, 640)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=MONO, rowheight=25, foreground=INK,
                        background="white", fieldbackground="white", borderwidth=0)
        style.configure("Treeview.Heading", background="#e1e9ef", foreground=INK)
        style.configure("TButton", padding=(8, 6), foreground=INK, background="#e4edf2")
        style.configure("Go.TButton", background=TEAL, foreground="white")
        style.map("Go.TButton", background=[("active", "#006052")])
        header = tk.Frame(root, bg=INK, padx=18, pady=13)
        header.pack(fill="x")
        tk.Label(header, text="TEMU    /    MIPS32", bg=INK, fg="white",
                 font=("Arial", 15, "bold")).pack(side="left")
        self.pc = tk.StringVar()
        tk.Label(header, textvariable=self.pc, bg=INK, fg="#73e4ca",
                 font=MONO).pack(side="right")
        self.state = tk.StringVar(value="启动中")
        bar = tk.Frame(root, bg=BG, padx=14, pady=10)
        bar.pack(fill="x")
        self.buttons = {}
        for label, action in [("运行", self.run), ("暂停", self.pause),
                              ("单步", lambda: self.execute("si")), ("复位", self.reset)]:
            self.buttons[label] = self.button(bar, label, action, label == "运行")
        tk.Label(bar, textvariable=self.state, bg=BG, fg=TEAL, font=("", 11, "bold")).pack(side="right")
        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=16)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        left, right = [tk.Frame(body, bg="white", padx=12, pady=8) for _ in range(2)]
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.title(left, "通用寄存器   /   32 位")
        self.regs = self.table(left, ("寄存器", "值", "寄存器", "值"), (68, 130, 68, 130), 16)
        self.regs.tag_configure("changed", background="#d9f5ec")
        self.title(right, "内存   /   连续 4 字节")
        self.address = self.field(right, "0x80010000", "读取", self.refresh)
        self.memory = self.table(right, ("地址", "数据"), (180, 180), 6)
        self.title(right, "监视点")
        self.watch = self.field(right, "$t0", "添加", self.add, ("删除", self.delete))
        self.points = self.table(right, ("编号", "表达式", "当前值"), (50, 180, 135), 4)
        foot = tk.Frame(root, bg=BG, padx=16, pady=10)
        foot.pack(fill="x")
        self.expression = self.field(foot, "$pc + 4", "求值", self.evaluate)
        self.log = tk.Text(foot, height=4, bg=INK, fg="#e5f6fc", font=MONO,
                           padx=10, pady=6, relief="flat", state="disabled")
        self.log.pack(fill="x")
        self.guard(self.reset)

    def button(self, parent, label, action, primary=False):
        b = ttk.Button(parent, text=label, command=lambda: self.guard(action),
                       style="Go.TButton" if primary else "TButton")
        b.pack(side="left", padx=3)
        return b

    def guard(self, action):
        try:
            action()
        except (RuntimeError, OSError, ValueError) as error:
            self.pause()
            self.state.set("操作失败")
            self.note(str(error))

    def title(self, parent, title):
        tk.Label(parent, text=title, bg="white", fg=INK,
                 font=("", 11, "bold")).pack(anchor="w", pady=5)

    def field(self, parent, default, label, action, extra=None):
        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(fill="x", pady=5)
        value = tk.StringVar(value=default)
        entry = ttk.Entry(row, textvariable=value, font=MONO, width=18)
        entry.pack(side="left", fill="x", expand=True, ipady=4)
        entry.bind("<Return>", lambda e: self.guard(action))
        self.button(row, label, action)
        if extra:
            self.button(row, *extra)
        return value

    def table(self, parent, labels, widths, height):
        cols = list(range(len(labels)))
        frame = tk.Frame(parent, bg="white")
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=cols, show="headings", height=height,
                            selectmode="browse")
        for i in cols:
            tree.column(i, width=widths[i], anchor="center")
            tree.heading(i, text=labels[i])
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return tree

    def note(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        if int(self.log.index("end-1c").split(".")[0]) > 1000:
            self.log.delete("1.0", "201.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def reset(self):
        self.pause()
        if self.core:
            self.core.close()
            self.core = None
        self.regvals = {}
        self.ended = False
        self.state.set("就绪")
        self.pc.set("PC   —")
        for table in (self.points, self.memory, self.regs):
            table.delete(*table.get_children())
        self.core = Core(self.folder)
        self.refresh()
        self.note("Reset   inst.bin + data.bin   |   golden_trace.txt")

    def send(self, command):
        if not self.core:
            raise RuntimeError("请检查 build/temu、inst.bin 和 data.bin 后复位")
        return self.core.send(command)

    def refresh(self):
        regs = dict(re.findall(r"^(\$\w+)\s+(0x\w+)", self.send("info r"), re.M))
        if len(regs) != 33:
            raise RuntimeError("无法读取寄存器")
        self.pc.set("PC   " + regs.pop("$pc"))
        self.regs.delete(*self.regs.get_children())
        names = list(regs)
        for a, b in zip(names[:16], names[16:]):
            changed = any(self.regvals.get(k, regs[k]) != regs[k] for k in (a, b))
            self.regs.insert("", "end", values=(a, regs[a], b, regs[b]),
                             tags=("changed",) if changed else ())
        self.regvals = regs
        selected = self.points.selection()
        self.points.delete(*self.points.get_children())
        for line in self.send("info w").splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                self.points.insert("", "end", iid=parts[0],
                                   values=(parts[0], " ".join(parts[1:-1]), parts[-1]))
        if selected and self.points.exists(selected[0]):
            self.points.selection_set(selected[0])
        self.memory.delete(*self.memory.get_children())
        data = self.send("x 6 " + self.address.get())
        for line in data.splitlines():
            if line.startswith("0x"):
                self.memory.insert("", "end", values=line.split(": "))
            else:
                self.note(line)

    def add(self):
        self.note(self.send("w " + self.watch.get()))
        self.refresh()

    def delete(self):
        if self.points.selection():
            self.note(self.send("d " + self.points.selection()[0]))
            self.refresh()
        else:
            self.note("请先选择要删除的监视点")

    def evaluate(self):
        self.note(self.expression.get() + "  →  " + self.send("p " + self.expression.get()))

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if not self.ended:
            self.state.set("已暂停")

    def execute(self, cmd):
        self.pause()
        if self.ended:
            return
        result = self.send(cmd)
        if result:
            self.note(result)
        if "HIT GOOD TRAP" in result:
            self.ended = True
            self.state.set("执行结束")
        elif "triggered:" in result:
            self.state.set("监视点触发")
        self.refresh()

    def run(self):
        # Bound each batch so a guest loop cannot block the event loop forever.
        self.execute("si 256")
        if self.state.get() == "已暂停":
            self.state.set("运行中")
            self.timer = self.root.after(20, lambda: self.guard(self.run))

    def close(self):
        self.pause()
        if self.core:
            self.core.close()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Debugger(window)
    window.mainloop()
