# M3b Linux 再検証 — ML-01〜04

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 5630c48

- 依頼: Codex（agent-mcp、id WNMRLN5DJ67DWU3OUAHBSK64GK）。範囲はML-01〜04の差分のみ。ML-05は残課題として記録される。
- 対象（未コミット）: `tests/linux/run.py`、`tests/linux/boundary.py`、`docs/reviews/m3b-linux.md` の末尾。LinuxWorker.scala、Boundary.java、runtime.sha256は初回監査時から変わっていない。
- 対象・期待値は変更していない。試験は新しいスクラッチ複製で行い、macOSでのネイティブ解析はしていない。試験後の `eidos.trial` コンテナの残留は0。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard`、保護対象と5630c48の差分 | PASS 9 / 6、差分なし |
| V2 | 複製で `python3 project/trial.py` | 全件PASS。イメージID 420bd2c2…は同一。読戻し改変の拒否が2件（NetworkMode、Ulimits）。afterUnsat → unsat/error/CONTRACT_VIOLATION、0件。oom → reasonはmemory・終了値137で、sat/error/WORKER_FAILED、1件 |
| V3 | 受信への独自の負例（実際のrun出力を改変） | 本物: sat/exhausted 15件。**9件目を1件目の複製にする**、**15件目を落として `exhausted 14`**、**16件目を追加**、**同じバイト列で終了値1** → いずれも sat/error/CONTRACT_VIOLATION、両データなし。15件の後に終端がないまま137 → sat/error/WORKER_FAILED、partialData 15件（完全とは扱わない） |
| V4 | 実際のunsat出力の最初のフレームの後に異常を注入 | timeout → unsat/timeout/TIMEOUT。memory、failed 76、output_limit → unsat/error/CONTRACT_VIOLATION。いずれも0件 |
| V5 | Ulimits読戻しの独自の改変 | nofileを1048576に上げる、nprocを追加する、coreを無制限にする → すべて起動前に拒否 |

## 判定

| 指摘 | 判定 | 根拠 |
|---|---|---|
| ML-01 UNSAT後のWORKER_FAILED | **解消** | unsat/error/CONTRACT_VIOLATION（n=0）は、states.pyで許されている組み合わせ（82行の例、71行の条件）。UNSAT後の期限切れはunsat/timeoutで、validate・serialize段階として許容される。どの段階として表示するかはM3cで決める |
| ML-02 重複と終端 | **解消（固定試験の範囲）** | 完全一致する解の再送、件数が足りない・多い終端、終了値の不一致は全件破棄（V3）。固定件数の照合は既知の固定入力に限った検査で、任意入力での網羅を保証するものではない。m3b-linux.mdの記載（形状による同一視はしない）と一致する |
| ML-03 Ulimits | **解消** | core・nofileのsoft/hardを完全一致で照合し、余分な項目も拒否（V2、V5） |
| ML-04 MEMORY_LIMIT | **解消** | 外部には承認済みのsat/error/WORKER_FAILEDとして出し、原因（memory、137）は内部のExitに残す。外部の利用者には、メモリが原因であることが見えなくなる。必要かどうかはM3cで判断すること |
| ML-05 親が突然死した後の残留 | 残課題（未解決） | m3b-linux.mdに記録されている。ラベルだけで一括削除しない理由も妥当 |

## 結論

ML-01〜04はすべて解消し、新しい指摘はない。初回監査の判定と合わせると、M3bのLinux方式は**試験の範囲で隔離と監督の要件を満たす**。残るのはML-05、Docker・VM・ビルド環境への信頼、ホスト全体の資源で、いずれもINCONCLUSIVEとして記録されている。M3b完了の承認とM3cの開始は、松田さんの判断事項。
