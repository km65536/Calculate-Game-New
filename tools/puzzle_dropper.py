#!/usr/bin/env python3
"""
puzzle_dropper.py — パズルJSONファイルを data/{category}/{kind}/ に振り分けるGUIツール。

【Macでの使い方】
  このファイル(.py)は、Macではダブルクリックしてもテキストエディタが開くだけで実行されません。
  代わりに、同じ tools フォルダにある launch_mac.command を使ってください。
    1. 初回だけターミナルで実行権限を付ける:  chmod +x launch_mac.command
    2. あとは launch_mac.command をダブルクリックするだけで起動する
       （初回は「開発元が未確認」の警告が出るので、右クリック→「開く」で許可する）
    3. 追加したいJSONファイルを launch_mac.command のアイコンに
       ドラッグ＆ドロップして起動することもできる
  （Windowsの場合は、この puzzle_dropper.py に直接ファイルをドラッグ＆ドロップして
   起動できることが多い。うまくいかない場合はターミナルから
   `python3 puzzle_dropper.py ファイル.json` のように実行する）

起動したら、カテゴリ（中級／上級）と種別（例題／パズル）を選んで
「このフォルダに追加する」を押すと、
  data/{category}/{kind}/{そのフォルダの次の連番}.json
としてコピーされ、対応する meta.json の件数（introCount / puzzleCount）も
自動的に更新される。

事前準備:
  - tkinterは標準ライブラリなので追加インストール不要
    （python.org公式インストーラなら大抵入っている。
      Homebrewのpythonの場合は `brew install python-tk` が必要なことがある）。
  - 本物のドラッグ＆ドロップ（ウィンドウ内に直接）を使いたい場合だけ、下記を実行しておく:
      pip3 install tkinterdnd2
    入れなくても、launch_mac.command へのドラッグでドラッグ相当のことは可能。
"""

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

sys.path.insert(0, str(Path(__file__).resolve().parent))
import puzzle_core as pc  # noqa: E402

# このスクリプトから見て、data/ フォルダがある場所。
# equation-blocks/tools/puzzle_dropper.py に置く想定 → 一つ上の階層の data/
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except ImportError:
    HAS_DND = False


class App:
    def __init__(self, root, initial_file=None):
        self.root = root
        root.title("パズルファイル振り分けツール")
        root.geometry("480x420")
        root.minsize(440, 400)

        self.selected_file = tk.StringVar(value=str(initial_file) if initial_file else "")
        self.category = tk.StringVar(value="basic")
        self.kind = tk.StringVar(value="puzzle")

        pad = {"padx": 14, "pady": 6}

        tk.Label(
            root,
            text="パズルJSONを data/{カテゴリ}/{種別}/ に振り分けます",
            font=("", 11, "bold"),
        ).pack(**pad)

        drop_text = (
            "ここにJSONファイルをドラッグ＆ドロップ"
            if HAS_DND
            else "（tkinterdnd2 未インストールのためドロップ受付は無効です。\n"
            "下の「参照…」を使うか、このスクリプトにファイルをドラッグして起動してください）"
        )
        self.drop_label = tk.Label(
            root,
            text=drop_text,
            relief="groove",
            bd=2,
            height=4,
            justify="center",
            bg="#f4f6f8",
            fg="#333",
            wraplength=420,
        )
        self.drop_label.pack(fill="x", **pad)

        if HAS_DND:
            self.drop_label.drop_target_register(DND_FILES)
            self.drop_label.dnd_bind("<<Drop>>", self.on_drop)

        tk.Button(root, text="参照…", command=self.browse).pack(**pad)

        tk.Label(root, text="選択中のファイル:", anchor="w").pack(fill="x", padx=14)
        self.file_label = tk.Label(
            root, textvariable=self.selected_file, fg="#0a6b3a", wraplength=440, justify="left", anchor="w"
        )
        self.file_label.pack(fill="x", padx=14, pady=(0, 8))

        cat_frame = tk.LabelFrame(root, text="カテゴリ")
        cat_frame.pack(fill="x", **pad)
        for key, label in pc.CATEGORIES.items():
            tk.Radiobutton(cat_frame, text=label, variable=self.category, value=key).pack(
                side="left", padx=14, pady=6
            )

        kind_frame = tk.LabelFrame(root, text="種別")
        kind_frame.pack(fill="x", **pad)
        for key, label in pc.KINDS.items():
            tk.Radiobutton(kind_frame, text=label, variable=self.kind, value=key).pack(
                side="left", padx=14, pady=6
            )

        tk.Button(
            root,
            text="このフォルダに追加する",
            command=self.add_file,
            bg="#2a8a5f",
            fg="white",
            font=("", 11, "bold"),
        ).pack(fill="x", **pad, ipady=8)

        self.status_label = tk.Label(root, text="", fg="#555", wraplength=440, justify="left", anchor="w")
        self.status_label.pack(fill="x", padx=14, pady=6)

    def on_drop(self, event):
        # tkinterdnd2は複数ファイルだと "{path1} {path2}" のような形式で渡してくるので、
        # Tclのリストパーサ(splitlist)で正しく分割し、先頭の1件だけ使う
        paths = self.root.tk.splitlist(event.data)
        if paths:
            self.selected_file.set(paths[0])
            self.status_label.config(text="")

    def browse(self):
        path = filedialog.askopenfilename(
            title="パズルJSONファイルを選択",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            self.selected_file.set(path)
            self.status_label.config(text="")

    def add_file(self):
        src = self.selected_file.get().strip()
        if not src:
            messagebox.showwarning("未選択", "ファイルを選択してください。")
            return
        src_path = Path(src)

        category = self.category.get()
        kind = self.kind.get()

        try:
            result = pc.place_puzzle_file(DATA_DIR, src_path, category, kind)
        except (FileNotFoundError, ValueError) as e:
            messagebox.showerror("エラー", str(e))
            return
        except Exception as e:  # 予期しない失敗（権限エラー等）もダイアログで見せる
            messagebox.showerror("予期しないエラー", str(e))
            return

        cat_label = pc.CATEGORIES[category]
        kind_label = pc.KINDS[kind]
        rel_path = result["target_path"].relative_to(DATA_DIR.parent)
        msg = f"配置しました → {rel_path}\n{cat_label} / {kind_label} は {result['number']} 問になりました。"

        if result["letter_warning"]:
            letters = "」「".join(sorted(result["letter_warning"]))
            msg += (
                f"\n\n⚠ 「中級」に配置しましたが、文字ブロック「{letters}」が使われています。"
                "\n中級は数字・記号のみを想定しています。カテゴリを間違えていないか確認してください。"
            )
            self.status_label.config(text=msg, fg="#a05a00")
        else:
            self.status_label.config(text=msg, fg="#2a8a5f")

        messagebox.showinfo("完了", msg)
        self.selected_file.set("")


def main():
    initial_file = None
    if len(sys.argv) > 1:
        candidate = Path(sys.argv[1])
        if candidate.exists():
            initial_file = candidate

    if not DATA_DIR.exists():
        print(f"警告: data フォルダが見つかりません: {DATA_DIR}")
        print("このスクリプトは equation-blocks/tools/ の中に置いてください。")

    root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    App(root, initial_file=initial_file)
    root.mainloop()


if __name__ == "__main__":
    main()
