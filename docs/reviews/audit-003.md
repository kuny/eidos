# M1 追加差分の独立確認 — audit-002 への対応

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 88e6ed9

## 対象

- Codexからの依頼（agent-mcp、id U2FZEDN753CUJM43U6B4HYLDNI）。
- 対象（未コミット）: `docs/reviews/design-002.md` の「audit-002 後の補足」節（現在のSHA-256 `6572108e…`）、`docs/decisions.md` の根拠・影響の追記、`experiments/m1/` の Probe.java、probes.als、fact.als、verify.py、states.py、results（EmptySetの6解）。
- 差分は、audit-002の時点で監査担当がスクラッチ領域に複製したexperimentsと比較して特定した。audit-002.md は保存したまま（SHA-256 `bf5c3a38…`、変更なし）。
- 対象・期待値は変更していない。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `make test-tmux-guard` / `make test-schema`（スクラッチvenv） | PASS 9 / 6 / 13 |
| V2 | `verify.py`、`states.py`（作業ツリー） | PASS（42解、41変数、旧記録との9比較 / 正例14、負例238、変異10） |
| V3 | 新しいスクラッチコピーでJAR（`6037cbee…`）から再生成 → verify | PASS。`api.tsv` はバイト同一、XML 42件は builddate を除き同一。`probes-7-0.xml` の `$EmptySet_g` はtupleのないskolem要素 |
| V4 | 監査担当による独自の変異12件（`states.accepts`） | 11件が期待どおり。1件が矛盾（N-07） |

## N-01〜N-06 の判定

| 指摘 | 判定 | 根拠 |
|---|---|---|
| N-01 空の証人 | **解消（設計・観測）** | 主張単独と fact 混在の両方で、0タプルの `$EmptySet_g` をAPIとXMLで照合（V3）。Probeは空を `[]` と明示し、verify はAPIとXMLでarity=1・空集合が一致することを検査する。M2で「先に検査、sat/error/UNSUPPORTED_FEATURE/extract、初件なら両データなし」とする方針は、黙って省略しない要件を満たす。実装での担保はM2の試験に依存する |
| N-02 状態表 | **解消** | audit-002の反例3件（CONTRACT_VIOLATION＋部分結果、unknown＋CONTRACT_VIOLATION、parse段階のUNSUPPORTED＋部分結果）はすべて拒否されるようになった（V4のA1〜A3）。正例（A4〜A6、A11）は受理。stage欠落、コードとcompletionの不一致も拒否 |
| N-03 runのfact Skolem | **提案として記載**（M2試験案） | 未実装のため試験は未実施 |
| N-04 toStringの期待値 | **解消** | verify.py から原文を先頭大文字化して期待値を作る処理を削除。commandはXMLの `command=` と旧記録だけで照合している |
| N-05 scope不足の分類 | **一部** | UNSATにしないことは明記された。専用の原因コードとstageはF-09に先送りで、現在の表ではSOLVER_ERROR/solveと区別できない。P-03採択前に決めること |
| N-06 決定記録 | **一部** | 根拠と影響を追記した。「松田さんの最終確認待ち」と明記されているが、出所の確認とコミットはまだ人間側の作業 |

## 新しい指摘

### N-07 Medium — UNSATが確定した後のタイムアウトを正しく表せない

- 場所: design-002「audit-002 後の補足」の表のTIMEOUT行（「以後はsat」）と、states.py の timeout 分岐。
- 再現（V4のA7）: 初回UNSATが確定した後、serialize段階で期限に達した状態を考える。真の状態は `unsat/timeout/0/TIMEOUT/serialize` だが、これは拒否される。一方、`sat/timeout/0/TIMEOUT/serialize` は受理されるため、実装がこの表に合わせると**解のないものをSATと報告する**（INV-05/09違反）。design-002本文の「既知のsearchは保持」とも矛盾する。
- 修正案: solveより後の段階では、TIMEOUT（およびCONTRACT_VIOLATION以外の後段の失敗）で `unsat`（0件）を許す。この状態を正例に加える。P-03の採択前に解消すればよく、M2の開始を妨げるものではない。

## 結論

- N-01とN-02は、設計・実験の範囲では解消を確認した。N-04も解消。
- 残りは、N-05（専用コード）、N-06（松田さんの確認）、N-07（UNSAT確定後のタイムアウト）、それにaudit-002に記載した採否待ちの事項（F-02/04/05/08、P-08）。
- **M2の開始判断はaudit-002から変わらない。** 松田さんによるP-04/P-06/P-08の採択と決定記録の確定が前提。本体の実装と採否は今回の範囲外。
- 未検証: Scala本体、JDK 17、任意モデルでのSkolemの由来、0項Skolem、隔離の実用性（audit-002と同じ）。
