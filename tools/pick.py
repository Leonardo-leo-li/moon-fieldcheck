"""Local chooser for the same comparison used on the command line."""
import sys
sys.dont_write_bytecode = True
import json
import subprocess
from pathlib import Path
from compare import compare, DocxError

def run_pair(a, b, out, *, notes=False):
    a, b = Path(a).resolve(), Path(b).resolve()
    if a == b or a.samefile(b):
        raise DocxError("请分别选择原稿和新版。")
    result=json.loads(compare(a,b,out,notes=notes))
    if not result.get("ok"):
        raise DocxError("无法完成比较。")
    sections=[result, *result.get("notes", {}).values()]
    return tuple(sum(len(part[key]) for part in sections) for key in ("changes","issues"))

def main():
    import tkinter as tk
    from tkinter import filedialog as picker, messagebox
    root=tk.Tk()
    root.withdraw()
    options=dict(parent=root,filetypes=[("Word 文档","*.docx")])
    try:
        a=picker.askopenfilename(title="1/3  选择原稿 DOCX", **options)
        if not a: return
        b=picker.askopenfilename(title="2/3  选择新版 DOCX", **options)
        if not b: return
        notes=messagebox.askyesnocancel("核对范围",
            "同时核对脚注和尾注？\n选“是”将分别列出正文、脚注、尾注的结果。选“否”只核对正文。",parent=root)
        if notes is None: return
        out=picker.asksaveasfilename(title="3/3  为离线报告选择新文件名",defaultextension=".html",filetypes=[("HTML","*.html")],parent=root)
        if not out: return
        n,m=run_pair(a,b,out,notes=notes)
        messagebox.showinfo("MoonFieldCheck",f"已生成本地 HTML 报告。\n引文变化 {n} 项，结构或标识提示 {m} 项。\n请打开刚才另存的报告核对。",parent=root)
    except (DocxError, OSError, ValueError, subprocess.SubprocessError) as e:
        note=str(e) if isinstance(e,DocxError) else "文档或运行环境异常。"
        messagebox.showerror("MoonFieldCheck",note+"\n请确认两个文件有效、输出是新文件，并已准备好 Node.js 和编译产物。",parent=root)
    finally:
        root.destroy()
if __name__=="__main__":
    main()
