#!/bin/bash
# puzzle_dropper.py を Mac から「ダブルクリックで起動」できるようにするためのランチャー。
#
# 使い方:
#   ・このファイル（launch_mac.command）をダブルクリックすると、
#     ターミナルが開いて puzzle_dropper.py が起動する。
#   ・追加したいJSONファイルを、このファイルのアイコンにドラッグ＆ドロップして
#     起動することもできる（そのファイルが選択された状態で立ち上がる）。
#
# 初回だけ必要な準備:
#   1. 実行権限を付ける（ターミナルで以下を1回だけ実行）
#        chmod +x launch_mac.command
#      これをしないと、Finderでダブルクリックしても実行されず
#      テキストエディタで開かれてしまう。
#   2. 初回ダブルクリック時に「開発元が未確認のため開けません」と出た場合は、
#      Finderでこのファイルを右クリック（またはControlキー+クリック）→「開く」を選ぶと、
#      確認ダイアログから許可して開ける（以後は普通にダブルクリックで開くようになる）。

# このスクリプト自身がある場所（= puzzle_dropper.py と同じ tools フォルダ）に移動する。
# こうしておくことで、Finderからどこにドラッグ＆コピーしても、
# ダブルクリックした場所を基準に正しく動く。
cd "$(dirname "$0")" || exit 1

# tkinter が使えるか簡単に確認し、無ければ案内を出して終了する
# （Homebrewで入れたPythonだと tkinter が別パッケージのことがあるため）
if ! python3 -c "import tkinter" 2>/dev/null; then
  echo "----------------------------------------------------------------"
  echo "tkinter が見つかりませんでした。"
  echo "Homebrewでインストールしたpythonの場合、以下を実行してください:"
  echo "    brew install python-tk"
  echo "python.org公式インストーラのpythonなら、通常は最初から入っています。"
  echo "----------------------------------------------------------------"
  read -p "Enterキーで閉じます..." _
  exit 1
fi

python3 puzzle_dropper.py "$@"

# ウィンドウを閉じてもターミナルがすぐ消えて内容を読めなくなるのを防ぐため、
# エラーで終了した場合だけ一時停止する
status=$?
if [ $status -ne 0 ]; then
  echo ""
  echo "(終了コード: $status)"
  read -p "Enterキーで閉じます..." _
fi
