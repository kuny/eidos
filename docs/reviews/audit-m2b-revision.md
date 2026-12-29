# M2b 修正の独立再監査（263a978比）

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 263a978

## 対象と前提

- 依頼: Codex（agent-mcp、id TBB6C2AY2GQW3UTOMZY7BYUDHQ）。範囲は H-01、M-01〜M-04 の修正と独自の負例に限る。L-01/L-02 は決定記録上、継続を妨げない扱い。
- 対象（未コミット）: `docs/reviews/m2b-revision.md`、`docs/decisions.md` の「M2b 再開」節、`src/test/scala/eidos/{Adapter,Fixture,AdapterTest}.scala`。
- 「M2b 再開」節は未コミット（作成者はCodexの作業ツリー）。監査担当は松田さんの承認を直接確認していない。
- 対象・期待値は変更していない。独自の負例は、スクラッチ領域のコピーのFixtureにだけ追加した。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema` | PASS 9 / 6 / 13 |
| V2 | `git diff --exit-code 263a978 -- spec eidos_note experiments tests .claude CLAUDE.md AGENTS.md docs/agent-communication.md project build.sbt` | 差分なし（変更はAdapter・Fixture・AdapterTestと文書のみ） |
| V3 | 新しいコピーで `python3 project/trial.py` | 終了0。`PASS dependency inventory`、Smoke PASS、`PASS 13 SAT / 2 UNSAT / 19 rejected / injected failure` |
| V4 | audit-m2bのV5の8例 | Fixtureとして全例が追加されていることを確認。V3で期待どおりに拒否・分類された |
| V5 | 監査担当による独自の負例12件（下表） | 修正対象の指摘について、すり抜けはなかった |

独自の負例 V5:

| 固定入力（要旨） | 観測 | 評価 |
|---|---|---|
| fieldのprime `f' = f`（varなし） | Unsupported（temporal） | 期待どおり |
| `var sig B in A` | Unsupported | 期待どおり |
| `some A until no A` | Unsupported（temporal） | 期待どおり |
| 1つ目のコマンドは静的、2つ目が `always` | Unsupported | 安全側（モデル全体を拒否） |
| `open\tutil/integer`（タブ区切り） | Unsupported（import） | 期待どおり |
| `open` がコメントの中にだけある | SAT | 期待どおり（誤検出なし） |
| `..` がコメントの中にだけある | SAT | 期待どおり |
| `for 2 but 40 Int` | Scope（ErrorSyntax） | 妥当（解析時のモデル側エラー） |
| `for exactly 3 A` | SAT、`Bound(A,3,true)` | INV-08に適合 |
| `expect 1` 付き | SAT、toStringに `expect 1` を保持 | 情報（決定どおりのAPI表記） |
| `sig A { s: seq A }` | **SAT** | O-01（M2cの範囲） |
| `sig A { n: String }` | **UNSAT** | O-01（M2cの範囲） |

## 指摘ごとの判定

| 指摘 | 判定 | 根拠 |
|---|---|---|
| H-01 時相・可変宣言 | **解消** | 可変sig/fieldのAST検査、全コマンドの `hasTemporal()`、コメントを除いた字句検査（prime、`;`、時相演算子）。前回の3例と独自の4例はすべてUnsupported。過剰に拒否し得ることはm2b-revision.mdに明記されており、安全側 |
| M-01 open | **解消** | 解析前に拒否するので、パス解決も起きない。タブ区切りも検出し、コメント中は誤検出しない |
| M-02 暗黙コマンド | **解消** | 位置を持たない合成コマンドを、名前に頼らずSelectionで拒否 |
| M-03 範囲・増分 | **解消** | 始点・終点・増分と `..` の字句を検査。同じ両端も拒否。記録されるBoundの上限は単一の値に限られる |
| M-04 分類 | **解消（M2の範囲）** | 文言ではなく例外の型（ErrorSyntax / ErrorType / その他）と段階で分類する。stepsは解く前にScope。詳細はクラス名だけで、絶対パスは出ない（L-02の一部も改善）。解析時のErrorSyntaxをすべてScopeとする粒度は、M3の詳細分類で見直す |
| AC-06 / INV-08 / INV-09 / INV-10（今回の範囲） | PASS | 上記のとおり |

## 観察（M2cの範囲。M2bの継続を妨げない）

### O-01 seqとStringを拒否していない

- `seq` fieldはSATで通る（実体は `seq/Int` の添字を含む三項関係）。String fieldはStringのスコープが0のため UNSAT になる。UNSATはソルバの事実としては正しいが、原因は初期に未対応のString（design-001 P-06）にある。
- 承認済みの決定は extends/in の拒否しか明記していない。そのため現時点では契約違反ではない。ただしM2cの変換では、seqの添字（Int）とStringの値を黙って扱わないよう、拒否するか表現するかを明示し、試験すること。必要なら松田さんの決定事項とする。

## 結論

- **重大な未解決事項はない。** H-01、M-01〜M-04 は解消を確認した（V3〜V5）。
- 決定記録「M2b 再開」節の条件（変更箇所の回帰試験と独立再監査で必須項目を満たすこと）に照らし、監査担当としては **M2cへの移行を妨げる指摘はない**。O-01はM2cの受け入れ条件に含めることを推奨する。
- 「M2b 再開」節は未コミットで、内容が松田さんの承認どおりかは人間の確認事項として残す。
- 未検証: 字句検査は汎用的な字句解析器ではない（閉じた固定入力の前提でのみ妥当）。外部入力に対する安全境界にはならない（m2b-revision.mdの記載どおり。M3で別途）。
