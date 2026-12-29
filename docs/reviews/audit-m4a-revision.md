# M4-01 再検証 — 標準記述子が閉じた起動

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 389055f

- 依頼: Codex（agent-mcp、id 45EMUWQJJZ5MSI35OMODXYOX2L）。範囲はM4-01のみ。
- 対象（未コミット）: `tests/linux/local_cli.py`（複製前に標準の記述子とその向きを検査し、OSErrorとValueErrorを終了3にする）、`tests/linux/contract_test.py`（stdin・stdout・stderrを1つずつ閉じ、3種類の入力で計9件の試験）、README.mdの利用上の説明、docs/reviews/m4a.md末尾。boundary.pyとcandidate.pyは初回監査時から変わっていない。
- 対象・期待値は変更していない。試験は新しいスクラッチ複製（lx5）で行った。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | 初回の再現手順（stderrを閉じて実solve） | **終了3、stdout・stderrとも0バイト**（初回は終了0・stdout 0バイト） |
| V2 | 独自の負例: stdoutを閉じて実solve、stdinを閉じる、stdoutを読取専用で開く（`1</dev/null`）、stderrを読取専用で開く、stdinを書込専用で開く、stdoutとstderrの両方を閉じる | すべて終了3、出力は空 |
| V3 | 実solve中に、stdoutを読む側が先に終了（`| true`） | 終了3 |
| V4 | 正常系: capabilities（通常の起動、`2>&1`） | 終了0、1文書（874バイト） |
| V5 | 複製で `work/m1env/bin/python -u tests/linux/run.py`（1分30秒） | 全件PASS。追加の記述子試験9件を含む「AC-10 ... delivery」、SIGKILL回収0.262秒、M2・M3a・M3bの回帰、AC-10の4プロファイル（run 15、limited 2、check 22、unsat 0） |
| V6 | `make test-evidence` / `test-tmux-guard`。src、project、spec、run.py、guardian.py、runtime.sha256の差分 | PASS 9 / 6、差分なし。残留コンテナは0 |

## 判定

- **M4-01: 解消。** 標準の記述子が閉じている、または向きが逆のときは、応答用の記述子を複製する前に終了3で止まる。終了0なのに応答が欠ける誤成功は再現しない。配送の失敗（読む側の終了）も終了3。
- README.mdとm4a.mdの追記（記述子とEOFの要件、raw・lookaheadの説明、モデル原文へのリンク）は、利用実験での指摘に沿った内容で、実際の挙動と矛盾しない。
- M4-02〜04は後続の課題として記録された（m4a.md）。今回の範囲外。
- 新しい指摘はない。次工程は松田さんの判断事項。
