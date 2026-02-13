import sys
import subprocess
import importlib
import tkinter as tk
import difflib
import os


# ==========================================================
# Auto-install tkinterdnd2 if missing
# ==========================================================

def ensure_package(package):
    try:
        return importlib.import_module(package)
    except ImportError:
        print(f"Installing missing package: {package}")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        return importlib.import_module(package)


tkdnd_module = ensure_package("tkinterdnd2")
from tkinterdnd2 import TkinterDnD, DND_FILES


# ==========================================================
# Main Application
# ==========================================================

class NotepadStyleDiff:

    def __init__(self, root):
        self.root = root
        self.root.title("Compare Tool (Notepad++ Style)")
        self.root.geometry("1500x850")

        self.file1 = None
        self.file2 = None
        self.line_types = []

        self.create_ui()

    # ================= UI =================

    def create_ui(self):

        top = tk.Frame(self.root)
        top.pack(fill="x", pady=5)

        self.drop1 = tk.Label(top, text="Drag File 1",
                              relief="groove", width=40, height=2, bg="#e0e0e0")
        self.drop1.pack(side="left", padx=10)

        self.drop2 = tk.Label(top, text="Drag File 2",
                              relief="groove", width=40, height=2, bg="#e0e0e0")
        self.drop2.pack(side="left", padx=10)

        tk.Button(top, text="Compare",
                  command=self.compare_files).pack(side="left", padx=20)

        for drop in (self.drop1, self.drop2):
            drop.drop_target_register(DND_FILES)

        self.drop1.dnd_bind("<<Drop>>", self.load_file1)
        self.drop2.dnd_bind("<<Drop>>", self.load_file2)

        # Main area
        main = tk.Frame(self.root)
        main.pack(fill="both", expand=True)

        self.indicator1 = tk.Canvas(main, width=8, bg="#f0f0f0")
        self.indicator1.pack(side="left", fill="y")

        self.text1 = tk.Text(main, wrap="none")
        self.text1.pack(side="left", fill="both", expand=True)

        sep = tk.Frame(main, width=2, bg="#aaaaaa")
        sep.pack(side="left", fill="y")

        self.indicator2 = tk.Canvas(main, width=8, bg="#f0f0f0")
        self.indicator2.pack(side="left", fill="y")

        self.text2 = tk.Text(main, wrap="none")
        self.text2.pack(side="left", fill="both", expand=True)

        scrollbar = tk.Scrollbar(main)
        scrollbar.pack(side="right", fill="y")

        self.text1.config(yscrollcommand=scrollbar.set)
        self.text2.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.sync_scroll)

        self.configure_tags()

        self.text1.bind("<MouseWheel>", lambda e: self.root.after(5, self.redraw_indicators))
        self.text1.bind("<Configure>", lambda e: self.root.after(5, self.redraw_indicators))

    # ================= Highlight Styles =================

    def configure_tags(self):
        for txt in (self.text1, self.text2):
            txt.tag_config("added", background="#d4fcdc")
            txt.tag_config("deleted", background="#ffd6d6")
            txt.tag_config("changed", background="#fff3b0")
            txt.tag_config("char_diff", background="#ffb347")

    # ================= Scroll Sync =================

    def sync_scroll(self, *args):
        self.text1.yview(*args)
        self.text2.yview(*args)
        self.redraw_indicators()

    # ================= Drag & Drop =================

    def load_file1(self, event):
        path = event.data.strip("{}")
        self.file1 = path
        self.drop1.config(text=os.path.basename(path))

    def load_file2(self, event):
        path = event.data.strip("{}")
        self.file2 = path
        self.drop2.config(text=os.path.basename(path))

    # ================= Compare =================

    def compare_files(self):

        if not self.file1 or not self.file2:
            return

        with open(self.file1, "r", encoding="utf-8", errors="ignore") as f1:
            lines1 = f1.readlines()

        with open(self.file2, "r", encoding="utf-8", errors="ignore") as f2:
            lines2 = f2.readlines()

        self.text1.delete("1.0", tk.END)
        self.text2.delete("1.0", tk.END)
        self.indicator1.delete("all")
        self.indicator2.delete("all")

        self.line_types = []

        matcher = difflib.SequenceMatcher(None, lines1, lines2)

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():

            if tag == "equal":
                for l1, l2 in zip(lines1[i1:i2], lines2[j1:j2]):
                    self.text1.insert(tk.END, l1)
                    self.text2.insert(tk.END, l2)
                    self.line_types.append("equal")

            elif tag == "delete":
                for line in lines1[i1:i2]:
                    pos = self.text1.index(tk.END)
                    self.text1.insert(tk.END, line)
                    self.text1.tag_add("deleted", pos, f"{pos} lineend")
                    self.text2.insert(tk.END, "\n")
                    self.line_types.append("deleted")

            elif tag == "insert":
                for line in lines2[j1:j2]:
                    pos = self.text2.index(tk.END)
                    self.text2.insert(tk.END, line)
                    self.text2.tag_add("added", pos, f"{pos} lineend")
                    self.text1.insert(tk.END, "\n")
                    self.line_types.append("added")

            elif tag == "replace":
                max_len = max(i2 - i1, j2 - j1)
                for i in range(max_len):
                    l1 = lines1[i1 + i] if i1 + i < i2 else "\n"
                    l2 = lines2[j1 + i] if j1 + i < j2 else "\n"

                    pos1 = self.text1.index(tk.END)
                    pos2 = self.text2.index(tk.END)

                    self.text1.insert(tk.END, l1)
                    self.text2.insert(tk.END, l2)

                    self.text1.tag_add("changed", pos1, f"{pos1} lineend")
                    self.text2.tag_add("changed", pos2, f"{pos2} lineend")

                    self.highlight_char_diff(pos1, pos2, l1, l2)

                    self.line_types.append("changed")

        self.redraw_indicators()

    # ================= Character Diff =================

    def highlight_char_diff(self, pos1, pos2, l1, l2):
        sm = difflib.SequenceMatcher(None, l1, l2)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                self.text1.tag_add("char_diff",
                                   f"{pos1}+{i1}c",
                                   f"{pos1}+{i2}c")
                self.text2.tag_add("char_diff",
                                   f"{pos2}+{j1}c",
                                   f"{pos2}+{j2}c")

    # ================= Proper Indicator Drawing =================

    def redraw_indicators(self):

        self.indicator1.delete("all")
        self.indicator2.delete("all")

        index = self.text1.index("@0,0")
        line_number = int(index.split(".")[0])

        while True:
            dline = self.text1.dlineinfo(f"{line_number}.0")
            if not dline:
                break

            y = dline[1]
            height = dline[3]

            if line_number - 1 < len(self.line_types):
                linetype = self.line_types[line_number - 1]

                color = None
                if linetype == "added":
                    color = "#00aa00"
                elif linetype == "deleted":
                    color = "#cc0000"
                elif linetype == "changed":
                    color = "#e6b800"

                if color:
                    self.indicator1.create_rectangle(0, y, 8, y + height,
                                                     fill=color, outline="")
                    self.indicator2.create_rectangle(0, y, 8, y + height,
                                                     fill=color, outline="")

            line_number += 1


# ==========================================================
# Run
# ==========================================================

if __name__ == "__main__":
    root = TkinterDnD.Tk()
    app = NotepadStyleDiff(root)
    root.mainloop()
