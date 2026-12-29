# M3a 独立監査 — 内部の有界列挙（AC-08）

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 6d297d7（M2完了承認済み）

## 対象と前提

- 依頼: Codex（agent-mcp、id IQOLMFPR6VLE4NJNOX4RR6ASQO）。範囲は新規差分。M2は兆候がなければ回帰のみ。M3b以降は範囲外。
- 対象（未コミット）: `docs/reviews/m3a.md`、`docs/decisions.md` の「M2完了承認とM3a移行」節、`src/test/scala/eidos/{Enumeration,EnumerationTest}.scala`（新規）、`GraphData.scala`（Json02.documentで複数ケースに対応）、`tests/m3a.py`（新規）、`project/trial.py`（2行）。
- 決定記録の追記は未コミット。M2完了承認自体は、松田さんのコミット6d297d7がある。
- 対象・期待値は変更していない。再実行・改ざん試験・障害注入は、スクラッチ領域のコピーで行った。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`。保護対象、M2の試験・期待値、Adapter・Extract・Fixture、ビルドと依存について `git diff --exit-code 6d297d7` | PASS 9 / 6 / 13、差分なし（M2の範囲は不変） |
| V2 | 新しいコピーで `python3 project/trial.py` | 終了0。M2の回帰はすべてPASS、`PASS AC-08 30 scenarios, 103 returned cases checked; 4 mutations rejected`。30シナリオの状態行は m3a.md の表と一致 |
| V3 | **独立した再集計**: tree/data.json（run 15件）と counter/data.json（check 22件）を、保存済みの旧列挙XML（eidos_note/java-loop/out-enum、Alloy 6.2.0の別ビルド）と比較 | ラベル付きの解の集合（checkは証人を含む）が**完全に一致**（15=15、22=22）。ラベルを除いた形は10=10、14=14。欠落・重複・捏造なし |
| V4 | 証拠の改ざん11件をコピーで行い、`tests/m3a.py` の検出力を確認 | **11件すべて検出**（下記）。元に戻すとPASS |
| V5 | `Enumeration.execute` へ、監査担当が独自に `Steps` の障害を10件注入 | 10件とも決定どおりの状態。下表の不変条件もすべて成立 |

V4の改ざん: case_limitをexhaustedに付け替える（ファイル名も変更） / partialDataをdataに改名 / dataから1件削除（件数は据え置き・減少の両方） / error結果にdataを置く / unsatにケースを置く / 終端までの `next` 呼び出し回数を少なく記録 / 7件目のleftの向きを反転 / 10件目の証人をleftを持つノードへ移す / 契約違反の結果にpartialDataを置く / sat/errorのsearchをunknownに変える。

V5（独自の障害注入。不変条件: dataはexhaustedのときだけ、partialDataは非exhaustedかつ件数が正のときだけ、errorはcompletion=errorのときだけ、unknownとunsatは0件）:

| 注入 | 結果 | 評価 |
|---|---|---|
| 2回目の `next` が別コマンド（Items）の解を返す | sat/error/0/ContractViolation、両データなし | 期待どおり（混入を全件破棄） |
| `incremental` が例外 | sat/error/1/Solver、partialData | 期待どおり |
| 3件目に重複アトムID | sat/error/0/ContractViolation | 期待どおり（決定「信頼性を失う契約違反は全破棄」） |
| case_limitの確定前に構築が失敗 | sat/error/0/ContractViolation、searchを保持 | 期待どおり（N-07） |
| `next` が非充足の解をSatとして包んで返す | sat/error/0/ContractViolation | 安全側（終端と誤認しない） |
| 上限 Int.MaxValue | sat/exhausted/15、data | 期待どおり |
| 最初の `next` が例外 | sat/error/1/Solver、partialData | 期待どおり（exhaustedと誤認しない） |
| 抽出がInternal | sat/error/0/Extraction、両データなし | 期待どおり |
| 初回のscope不足 | unknown/error/0/Initial(Scope) | 期待どおり |
| checkで上限をちょうど22 | sat/**case_limit**/22、partialData | 決定どおり（先読みせず、上限ちょうどでもcase_limit） |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| AC-08（初回UNSAT、N件で停止、列挙完了の区別。上限ちょうど、途中の例外） | **PASS** | V2、V4、V5。exhaustedは `next` の非充足を観測したときだけ。例外・非増分・抽出失敗から終端を推論しない |
| INV-01〜04 | PASS | 各ケースを個別に正本・XML・意味で検査（V2）。V3で解の集合が旧記録と一致し、欠落・重複・捏造なし。ケースごとにアトム表を閉じている |
| INV-05 | PASS | unsatは0件で空のdata。unsatにケースを置く改ざんは検出（V4） |
| INV-06〜08 | PASS（M2から不変） | Extractとメタデータの処理は変更なし（V1） |
| INV-09 / INV-10 | PASS | 状態とデータの格納先の対応をV4/V5で確認。異常時にdataはない。契約違反では全件破棄し、searchは保持 |
| 決定「M2完了承認とM3a移行」 | PASS | 固定の静的モデルだけを対象とし、外部入力・形の分類・重複排除はない。件数上限は必須で、既定値はない |
| 安全境界 | PASS（範囲内）／M3bは未着手 | 入力経路は増えていない。全件をメモリに保持するので、件数上限は資源上限にならない（m3a.mdに明記） |

## 指摘

重大な問題（High/Medium）はない。

### MA-01 Low — 全件をメモリに保持し、上限の検証は件数だけ

- m3a.mdに明記済み。上限を大きくすれば実行が長くなり、メモリも増える（V5でInt.MaxValueを受理）。時間・メモリ・出力サイズの上限はM3bの承認範囲で設計すること。現時点では、受け付ける上限の最大値も定義されていない。

### MA-02 Low — 致命的なエラー（VirtualMachineError等）は結果に変換されない

- `NonFatal` の外側にあるOOMなどは `execute` の外へ伝わる。偽の結果は作らないので安全側だが、M3bで親プロセスの監督（WORKER_FAILED等）に接続する必要がある。

### 情報

- I-M3A-1: checkの列挙では、グラフが同じで証人だけが異なる解も別のケースになる（22件の解に対し、証人を除いた形は14）。重複を削除しないのは決定どおり。利用者向けの能力記述では「各ケースが異なるグラフ」とは書かないこと。
- I-M3A-2: 上限ちょうどの試験は、先に終端を確認した実行から件数を得ている（m3a.mdに記載）。ソルバの列挙順と件数が安定していることを前提とした試験設計で、製品の保証ではない。V3で旧記録と集合が一致したことは、この前提の傍証にとどまる。

## 結論

- **重大な指摘はない。AC-08は監査上PASS。** M2の範囲に退行の兆候はない。
- 決定記録の追記（「M2完了承認とM3a移行」節）は未コミットで、松田さんによる確認とコミットが必要。
- 決定どおり、M3aの監査後に停止する。M3b（隔離・時間・資源）、M3c（CLI・外部応答・自己記述）、MCPの公開は未承認。
