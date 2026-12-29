# M2c 独立監査 — 静的な初解の変換

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 263a978（M2bの再開差分は audit-m2b-revision で監査済み）

## 対象と前提

- 依頼: Codex（agent-mcp、id 7INQHT3OLN2KN5VWWTOTANCOZH）。
- 対象（未コミット）: `docs/reviews/m2c.md` に記載の差分。具体的には、Adapterのseq/String拒否、Fixture末尾の4例、`Extract.scala`、`GraphData.scala`（GraphData / Json02）、`ConversionTest.scala`、`tests/m2_xml.py`、`project/trial.py` の追加。
- 「M2b 再開」節（未コミット）に基づく継続。松田さんによる直接の確認は、引き続き人間側の事項とする。
- 対象・期待値は変更していない。再実行と独自の負例はスクラッチ領域のコピーで行った（jsonschemaは監査担当のvenvをwork/m1envとしてリンク）。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`、保護対象とビルド・依存ファイルの `git diff --exit-code HEAD` | PASS 9 / 6 / 13、差分なし |
| V2 | 新しいコピーで `python3 project/trial.py` | 終了0。依存一覧、Smoke、`13 SAT / 2 UNSAT / 19 rejected / injected failure`、`PASS conversion fixtures`、`PASS XML/Schema 11 documents, 4 unsupported checks` |
| V3 | 生成した文書を目視で確認（Tree-1、Multi-0、Nested-0、Numbers-0、WitnessInt-0、Graph-0） | 各XML・固定入力と整合（下記） |
| V4 | 独立した比較器（m2_xml.py）への変異15件 | **15件すべて検出**。元の11文書は引き続きPASS |
| V5 | Extractへの独自の負例・境界8件（コピーにだけ追加） | 下表。黙って出力する例はなかった |

V3の要点:

- Tree-1は1ノードで左右のfieldが空、証人は `$EveryNodeHasLeft_n`=[Node$0]。
- Graph-0は `edge` が共有（V$2への入次数2）と循環（V$2↔V$3）、`tri` が三項2組、`blank` が空fieldとして残る。
- Numbers-0は -8 / 0 / 7。WitnessInt-0は証人だけに出るInt -1 を合成。
- model.scope は明示した個別sigのみ（Graphは `exact` を出さずTSVに分離）。commandはtoString（決定F-03どおり）。
- runに witnesses はない。

V4で検出した変異: 空fieldの削除、Intのvalueを文字列化、Intアトムの欠落、runへの証人追加、三項の列の入れ替え、kindの反転、scopeの変更、sig所属の追加、集合証人の1要素の削除、Nestedの組の反転、bitwidthの変更、存在しない関係の追加、commandの原文化、case.scopeの漏れ、孤立アトムの削除。

V5（独自の固定入力）:

| 入力 | 結果 | 評価 |
|---|---|---|
| Treeの本文にコメント1行を追加（ホワイトリストのハッシュと不一致） | Tree-1が Unsupported | 期待どおり（審査済みの証拠に縛られている） |
| `check X`（`#A < 2`、Skolemなし、未登録） | Unsupported | 安全側。能力の範囲は狭い（C-02） |
| `f: A + B`（union型） | Invalid | 安全側だが分類が不正確（C-03） |
| `f: univ` | Invalid | 同上 |
| `m: Int -> A` | OK。16個のIntアトムを参照から合成、列 [A,Int,A] | 期待どおり |
| `one sig S { f: set A }` | OK | 期待どおり |
| `for 1 A, 5 Int` で `v = -16` | OK。-16、幅5、scope {A:1}。commandは `for 5 int, 1 A` に並べ替えられる | 決定どおり（toString。N-04の再確認） |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| AC-02 正本による検証と不正の拒否 | PASS | 11文書がDraft 2020-12で通る。Json02.encode前の検証でMultiの変異5件を拒否 |
| AC-03 同じ解のXMLとの独立比較 | PASS | Scalaの変換を共有しないPython側で、アトム、所属、field、タプルの位置、証人の再集合化、幅、scope、commandを照合。V4で検出力を確認 |
| AC-05 Int・空field・共有・循環・三項・孤立点、未対応の明示 | PASS | V3、V5。継承・subset・seq・String・時相・import・範囲は拒否（M2bと本差分） |
| AC-07 | PASS | V1 |
| INV-01〜04 | PASS | ID一意、参照解決、空field保持、位置保持、unionは捏造せず拒否 |
| INV-05 | PASS | run→instance、check→counterexample。UNSATからケースを作らない |
| INV-06 / D-04 | PASS | 参照からのみ合成、十進のIDと整数value、幅の範囲を検査（-16/幅5、-8/7/幅4） |
| INV-07 / D-03 / 決定F-02/05 | PASS（範囲限定） | 審査済みの固定入力（本文のハッシュ＋変数名集合＋深さ1）に限って証人を出力する。混在、predicate、空、0項、未登録は拒否。runは出力しない。同一変数は組ごとに同名で出力 |
| INV-08 / 決定F-03/04 | PASS | toString、実効幅、明示scopeのみ。exactと全体指定はTSV側 |
| INV-09 / INV-10 | PASS（M2の範囲） | 変換に失敗すると出力しない（Left）。応答の状態表はM3 |

## 指摘

重大な問題（High）はない。

### C-01 Medium（継続は妨げない）— 関数型Skolem（Nested）の列の意味がデータにも監査情報にもない

- 内容: `$N_y` は深さ1で、外側の全称変数xからyへの二項関係になる。出力は `{"name":"$N_y","atoms":["A$0","A$1"]}` で、位置は保たれている（決定F-05どおり）。しかし、先頭の列が「外側の束縛の引数」で、最後の列が「yの値」であることは、v0.2にも監査TSVにも表されていない。正本の説明（"which atoms broke the assertion … usually one"）だけを読む利用者は、2つのアトムをyの値の組と誤読し得る。
- 修正案: M2dの独立意味検証で、この解釈（各xについてy≠x）を確認する。各列の意味（束縛の引数と値の区別）を監査情報や、将来の能力記述に記録する。記録できない間は、深さ1の関数型Skolemを利用者向けの能力として広告しない。

### C-02 Low — checkの対応範囲は審査済みの5件に限られる

- 内容: Skolemのない未登録のcheck（V5）も Unsupported になる。安全側で、決定（由来を確証できる範囲に限定）に沿う。ただし m2c.md では「Skolemなしのcheckも未登録なら拒否」が明確でなく、汎用の変換器と誤解され得る。
- 修正案: m2c.md に、checkの変換はホワイトリストの固定入力だけで、それ以外のcheckはすべて Unsupported と明記する。M3の能力記述でも同様にする。

### C-03 Low — 未対応の型が Invalid に分類され、内部の例外も Invalid にまとめられる

- 内容: union型・univ型は未対応の機能なのに Invalid になる。`catch NonFatal => Left(Invalid)` は、実装の誤りと入力の性質を区別せず、原因も失う。安全側なので出力の正しさには影響しない。
- 修正案: 型の直積が1つでない場合は Unsupported にする。それ以外の例外は Internal などに分け、M3の失敗分類（F-09）に接続する。

### 情報

- I-C1: JSONの生成に、Alloyの配布JARに同梱されたGson 2.8.9を使っている（Test内のみ）。本体に移すときは、依存の明示とライセンス・版の記録（P-08/P-09）が必要。
- I-C2: toStringはscope句を並べ替える（`for 1 A, 5 Int` → `for 5 int, 1 A`）。決定F-03どおりだが、期待値を原文から作らないこと（N-04）の再確認。
- I-C3: target/m2cases は試験ごとの一時的な証拠で、外部への出力経路ではない（m2c.mdの記載どおり）。

## 次の段階に進めるか

- **重大な未解決事項はない。監査担当としては、M2dへの移行を妨げる指摘はない。**
- C-01はM2dの独立意味検証の対象に含めることを推奨する。C-02、C-03はM2d中か、M3の前に対応すればよい。
- 決定記録の「M2b 再開」節と、これまでの未コミットの節は、松田さんによる確認とコミットが引き続き必要。
- 未検証: 列挙（初解のみ）、固定入力以外のモデル、外部応答の契約（M3）。
