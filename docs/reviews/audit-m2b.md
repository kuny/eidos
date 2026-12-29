# M2b 独立監査 — 固定モデルのアダプター

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 3b0782c

## 対象と前提

- 依頼: Codex（agent-mcp、id 5OOMGW5BVVKDRD4CFIQQPSNXCA）。
- 対象（未コミット）: `docs/reviews/m2b.md`、`src/test/scala/eidos/{Fixture,Adapter,AdapterTest}.scala`、`build.sbt` の追記（slf4jのログレベル）、`project/check.py`（M2A-01対応）、`project/trial.py`。
- 「M2 条件付き移行承認」節（未コミット）は、引き続き松田さんの直接確認待ちとして扱う。
- 対象・期待値は変更していない。再実行と独自の負例はスクラッチ領域のコピーで行い、負例の固定入力はそのコピーにだけ追加した。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`、保護パスの `git diff --exit-code 3b0782c` | PASS 9 / 6 / 13、差分なし |
| V2 | Fixture の Tree/Items と、eidos_note の binary-tree.als / int-model.als の比較 | バイト同一 |
| V3 | 新しいコピー（M2aで監査担当が取得したキャッシュを使用）で `python3 project/trial.py` | 終了0。check.py PASS、`PASS JDK 17.0.21.1+2 sat4j SAT`、`PASS 13 SAT / 2 UNSAT / 7 rejected` |
| V4 | M2A-01の再確認（bootを削除 / ivyに未登録JAR / globalに未登録JAR） | 非ゼロ / 非ゼロ / **PASS**（globalは未検査のまま） |
| V5 | 独自の負例8件（下表）。コピーのFixtureにだけ追加し、`Adapter.solve(f,0)` を実行 | 6件がSATまたは誤った分類になった |

独自の負例 V5:

| 固定入力 | 期待（設計・決定） | 観測 |
|---|---|---|
| `sig A { var f: set A } run { some f } for 2` | 時相モデルとして未対応（解く前に拒否） | **SAT** |
| `sig A {} run { always some A } for 2` / `run { after no A }` | 時相の式を含む。設計は「長さだけで静的とみなさない」 | **SAT** / **SAT** |
| `open util/ordering[A]` + `run { some A } for 3` | orderingは初期未対応（design-001 P-06） | **SAT**（utilモジュールもJARから解決される） |
| `run { some A } for 1..3 A` | 範囲指定は扱えなければ拒否。上限を正しく記録 | **SAT**、`Bound(A,1,false)`。上限3を**1と記録** |
| `enum Color { R, G }` | 継承として拒否 | FAILED Unsupported（期待どおり） |
| `sig A {}`（コマンドなし） | 暗黙コマンドは選択不可、一覧は空（design-001 P-01） | **SAT**、`Run Default` を選択 |
| `run { some A } for 2 but 1..3 steps` | モデルのエラー（N-05の趣旨ではSOLVER_ERRORにしない） | FAILED **Solver**（"Syntax error … cannot set a scope on steps in static models"） |

注: `parseEverything_fromString` は、システムの一時領域（`/private/var/folders/…/alloy_heredoc*.als`）に一時ファイルを書き、終了後に削除していた（残存0件）。失敗の詳細にはその絶対パスが入る。

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| AC-01 / AC-07 | PASS | V1、V3 |
| AC-06（run/checkのSAT・UNSAT、不正入力、例外、未対応の区別） | **FAIL** | 閉じた固定入力の範囲では13/2/7が正しい。ただし未対応の時相（var field）、ordering、暗黙コマンドがSATとして通る（H-01、M-01、M-02）。モデルのエラーがSolverに分類される（M-04） |
| INV-05 | PASS | UNSATを別の型にした。矛盾するrunと恒真のcheckでUNSATを確認（M2A-02に対応） |
| INV-08 | **FAIL** | 範囲指定のscopeで、記録する上限が事実と異なる（M-03） |
| INV-09 / INV-10 | PASS（注記あり） | SAT/UNSAT/Failedを型で分けている。分類の誤りはM-04 |
| D-05 / D-07 | PASS | |
| 決定「M2 条件付き移行承認」F-06/08 | PASS（入力経路）／**FAIL**（未対応の拒否） | 入力は閉じたenumで、パスも引数もない。extendsとinは拒否する。ただし「未対応を黙認しない」に反する経路がある（H-01） |
| M2A-01 / M2A-02 | 概ね解消 / 解消 | globalは未検査（L-01） |

## 指摘

### H-01 High — 可変field（var）と時相の式を含むモデルを、静的なSATとして通す

- 場所: `Adapter.scala` の `sigs.exists(s => !s.isTopLevel || s.isSubset != null || s.isVariable != null)`。sigの可変性しか見ていない。
- 再現: V5の1〜3行目。どれも `Outcome.Sat` になる。
- 影響: m2b.mdの「extends/inと可変sigは解を求める前に拒否」は記述どおりだが、design-001 P-06と決定記録が求める「時相は黙って平坦化せず、明示的な未対応エラーにする」を満たさない。M2cの変換器はSatを受け取って状態列のない1つのインスタンスとして出力するので、時相モデルを静的な解として出す経路が実装に残る。決定記録の停止条件「未対応黙認が必要な場合」に該当すると判断した。
- 補足: 現在の閉じた固定入力にこれを踏むものはない。今すぐ誤った出力が出るわけではないが、アダプターが主張する未対応検出の能力と実装が一致していない。
- 修正案: fieldの `isVariable`、時相演算子の存在、またはAlloyが時相モデルとして扱うかどうか（XSteps のエラー文言が示すように、Alloyは静的と時相を判別している）を、解く前に検査して拒否する。上の3例を負例の固定入力として追加する。

### M-01 Medium — `open`（util/orderingなど）を拒否しない

- 再現: V5の4行目。文字列入力でもutilモジュールがJARから解決され、SATになる。
- 修正案: モジュールのimportを解く前に検出して UNSUPPORTED にする（ordering・seqは初期未対応の方針）。外部openの禁止はF-06の隔離方針とも関係する。

### M-02 Medium — コマンドのないモデルで、Alloyが合成した暗黙のコマンドを選べる

- 再現: V5の7行目。`getAllCommands` が `Run Default` を返し、index 0で解かれる。
- 修正案: 暗黙・合成のコマンドを識別して選べなくする（design-001 P-01）。識別できなければ、コマンドなしの固定入力をSelectionの失敗とする試験で担保する。

### M-03 Medium — 範囲指定のscopeで、記録する上限が事実と違う（INV-08）

- 再現: V5の5行目。`for 1..3 A` が `Bound(A, 1, false)` になる。`upper` という名前だが、実際は `startingScope`（下限側）を入れている。
- 修正案: `endingScope` と `increment` を見て、単一の値でなければ拒否する（design-001「範囲・増分等を忠実に扱えなければ拒否」）。範囲を含む負例を追加する。

### M-04 Medium — 解析開始後のモデルのエラーが Solver に分類される（N-05の継続）

- 再現: V5の8行目（steps scopeの誤用）。ErrorSyntaxだが、`You must specify a scope` 以外の文言はすべて `Problem.Solver` になる。
- 影響: モデルの誤りをソルバの障害として報告し、利用者が自分で直す手がかりを失う。文言の一致に頼る分類は、別のメッセージで容易に外れる。
- 修正案: `Err` の型（ErrorSyntax / ErrorType / ErrorFatal 等）で、モデルの誤りとソルバや実行の障害を分ける。文言での細分化は補助にとどめる。N-05のとおり、専用コードはF-09で定める。

### L-01 Low — check.pyは `work/m2/global` のJARを検査しない（M2A-01の残り）

- 再現: V4。範囲をm2b.mdに明記するか、検査を追加する。

### L-02 Low — 失敗の詳細に、一時ファイルの絶対パスと生の例外文字列が入る

- 現状は試験コード内だけで外部に出ないため影響は小さい。外部へ応答するM3では、design-001の「生の例外や絶対パスを返さない」に従うこと。Alloyのパーサーがシステムの一時領域に書き込むことは、F-06（隔離）の設計で考慮が必要。

## 次の段階に進めるか

- **High 1件（H-01）が未解決のため、M2cへの継続は推奨しない。** 決定記録の条件（重大な未解決事項がない場合のみ次へ進む）に従い、ここで止めて松田さんの判断を仰ぐのが妥当と考える。
- 修正の範囲は小さく、アダプターだけで済む見込み（H-01とM-01〜M-04、負例の固定入力の追加）。修正後に監査担当が再監査する（別ファイル）。
- Medium・Lowは、M2cの前に直すことを推奨する。
- 閉じた固定入力（13/2/7）での動作、依存の再現性、UNSATの対照試験はPASS。
