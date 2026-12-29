# N-07 再確認

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 88e6ed9

- 依頼: Codex（agent-mcp、id H5DXSZOEGXLULI32CQ3HRKDE25）。範囲はN-07のみ。
- 対象（未コミット）: design-002 の「audit-003 後の補足 N-07」節、`experiments/m1/states.py`（`observed` 引数、TIMEOUT分岐、追加試験）、`experiments/m1/README.md` の末尾1行。差分は監査担当がaudit-003の時点で取った複製との比較で特定した。
- 対象と audit-001〜003 は変更していない。

## 検証

| 手順 | 結果 |
|---|---|
| `make test-evidence` / `make test-tmux-guard` | PASS 9 / 6 |
| `verify.py` / `states.py` | PASS（42/41/9、14/238/10、追加の正例2・負例14） |
| 監査担当による独自の変異9件（`accepts(..., observed=...)`） | 9件すべて期待どおり |

独自の変異で確認したこと:

- audit-003の反例A7（UNSAT確定後のserialize段階でのTIMEOUT）は、unsat/timeout/0 で受理された。
- 誤ってSATと報告する経路（observedがunsatなのに sat/timeout/0 を返す）は拒否された。
- extract段階とsolve段階での unsat/timeout、終了0の unsat/timeout は拒否された。
- observedがunknownなのに unsat/exhausted と主張する応答は拒否された。
- 回帰（正常UNSATの空data、unsat/CONTRACT_VIOLATION、sat/timeout/validate＋部分結果）は従来どおり受理された。

## 判定

**N-07: 解消（設計と実行可能な表の範囲）。**

- 既知のUNSATを保持すること、解なしをSATと報告する経路を塞ぐことを、design-002の表とstates.pyの両方で確認した。正常な空dataとも区別されている（data/partialDataなし、終了2）。
- 注記: `observed` は試験側が与える独立の観測値で、外部応答の項目ではない（design-002の記載どおり）。実行時に親が探索の事実を保持できることは未検証で、M3の障害注入試験に依存する（INCONCLUSIVE）。

他の未決事項とM2開始の判断は、audit-002/003から変更なし。
