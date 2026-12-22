"""
puzzle_core.py — パズルJSONファイルを data/{category}/{kind}/ に配置するための、
GUIに依存しない中身のロジック。puzzle_dropper.py (tkinter GUI) から使われる。
単体でも import して pytest 等でテストできるように、ファイルI/O以外の副作用を持たない
純粋な関数として書いてある。
"""

import json
import shutil
from pathlib import Path

CATEGORIES = {"basic": "中級", "advanced": "上級"}
KINDS = {"intro": "例題", "puzzle": "パズル"}

# 「上級(advanced)」でのみ使ってよい文字ブロック（変数）のトークン。
# basicカテゴリにこれらが含まれるグリッドを入れようとしたら警告を出す。
LETTER_TOKENS = {"a", "b", "c", "d", "x", "y", "z", "f", "g", "h"}


def next_number(folder: Path) -> int:
    """folder直下にある `数字.json` ファイルを見て、次に使う連番(1始まり)を返す。
    フォルダが無ければ作る。歯抜けがあっても常に「今ある最大値+1」を使う
    （間を埋めようとはしない。滅多に使われない番号を再利用すると、
    　過去にそのIDへの直リンクを共有していた場合に別の問題にすり替わってしまうため）。
    """
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(f.stem) for f in folder.glob("*.json") if f.stem.isdigit()]
    return max(nums, default=0) + 1


def read_meta(data_dir: Path, category: str) -> dict:
    meta_path = data_dir / category / "meta.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"{meta_path} が見つかりません")
    return json.loads(meta_path.read_text(encoding="utf-8"))


def update_meta_count(data_dir: Path, category: str, kind: str, new_count: int) -> None:
    """meta.json の introCount / puzzleCount を新しい件数に書き換える"""
    meta_path = data_dir / category / "meta.json"
    meta = read_meta(data_dir, category)
    key = "introCount" if kind == "intro" else "puzzleCount"
    meta[key] = new_count
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def grid_tokens(grid) -> set:
    """grid（2次元配列）に登場する全トークンを、末尾の "!"（固定マーク）を取り除いた形で集める"""
    tokens = set()
    for row in grid:
        for cell in row:
            if not isinstance(cell, str):
                continue
            tokens.add(cell[:-1] if cell.endswith("!") and cell != "!" else cell)
    return tokens


def find_letter_usage(data: dict) -> set:
    """パズルデータ(dict)のgridの中で使われている文字ブロック（変数）トークンの集合を返す"""
    grid = data.get("grid", [])
    return grid_tokens(grid) & LETTER_TOKENS


def validate_puzzle_json(raw_text: str) -> dict:
    """JSON文字列をパースし、パズルデータとして最低限の形（gridキーの存在）を検証する。
    問題なければパース済みdictを返す。おかしければ ValueError を投げる。
    """
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSONとして読み込めませんでした: {e}") from e
    if not isinstance(data, dict):
        raise ValueError("JSONのトップレベルはオブジェクト（{...}）である必要があります")
    if "grid" not in data:
        raise ValueError("'grid' キーがありません（パズルの盤面データが必要です）")
    return data


def place_puzzle_file(data_dir: Path, src_path: Path, category: str, kind: str) -> dict:
    """src_path のファイルを data_dir/{category}/{kind}/ に、次の連番の名前でコピーし、
    meta.json の件数を更新する。戻り値は結果情報の辞書:
      { "target_path": Path, "number": int, "letter_warning": set|None }
    """
    if category not in CATEGORIES:
        raise ValueError(f"不正なカテゴリ: {category}")
    if kind not in KINDS:
        raise ValueError(f"不正な種別: {kind}")
    if not src_path.exists():
        raise FileNotFoundError(f"ファイルが見つかりません: {src_path}")

    raw_text = src_path.read_text(encoding="utf-8")
    data = validate_puzzle_json(raw_text)

    letters = find_letter_usage(data) if category == "basic" else None
    letter_warning = letters if letters else None

    target_folder = data_dir / category / kind
    n = next_number(target_folder)
    target_path = target_folder / f"{n}.json"

    shutil.copy2(src_path, target_path)
    update_meta_count(data_dir, category, kind, n)

    return {"target_path": target_path, "number": n, "letter_warning": letter_warning}
