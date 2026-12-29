# M2d 独立監査 — 独立消費試験とM2の必須条件

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 263a978（M2cまでの差分は audit-m2c で監査済み）

## 対象と前提

- 依頼: Codex（agent-mcp、id 7UOC2B2S4YYYZDKIUKKE27TLSK）。M3は未承認。
- 対象（未コミット）: `docs/reviews/m2d.md` に記載の差分。具体的には `tests/m2_semantics.py`（新規）、`project/trial.py` の最終行、C-01〜C-03への対応（Extractの失敗分類、ConversionTestの対照と列の役割、m2_xmlのroles列、Fixture末尾の4例）。
- 監査済みのM2cの状態との差分で、範囲を確認した。GraphData、Adapter、AdapterTest、決定記録には変更がない。
- 対象・期待値は変更していない。再実行と独自の変異は、スクラッチ領域のコピーで行った。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`、保護対象とビルド・依存ファイルの `git diff --exit-code 263a978` | PASS 9 / 6 / 13、差分なし |
| V2 | 新しいコピーで `python3 project/trial.py` | 終了0。依存一覧、Smoke、Adapter 13/2/19、変換、`XML/Schema 11 documents, 4 unsupported`、`semantic checks 11 live + 3 historical, orientation, 3 semantic + 13 XML mutations` |
| V3 | C-01の対照（orientation.control）とNested-0.tsvの確認 | `$MapXY_y` の各組は (X$i, Y$0) で、引数Xが先頭、値Yが末尾。TSVに `$N_y:argument=x,value=y` |
| V4 | 監査担当による意味レベルの変異21件を `m2_semantics.meaning` に渡した | **21件すべて期待どおり**（下表） |

独自の変異 V4（固定のモデルの意味に照らした受理・拒否）:

| 種別 | 内容 | 期待 | 結果 |
|---|---|---|---|
| 木（run） | 同じ親のleftとrightが同じ子（モデル上は正しい） | 受理 | 受理 |
| 木（run） | 子に親が2つ / 根が2つ・非連結 / 2ノード / leftがloneでない / 3ノードの循環 | 拒否 | 拒否 |
| 木（check） | 証人がleftを持つノード / 証人なし | 拒否 | 拒否 |
| 木（check） | 証人がleftを持たないノード | 受理 | 受理 |
| Int | 値3の1件 | 受理 | 受理 |
| Int | 値が2つ / 値なし / 8（幅4の範囲外） / すべて2以下 / 参照されないIntアトム | 拒否 | 拒否 |
| 証人 | Nestedの1組が欠落 / Multiの1要素が欠落 / WitnessIntが1 | 拒否 | 拒否 |
| その他 | Graphのedgeの1組が欠落 / PlainのAが空 / fact付きrunに証人 | 拒否 | 拒否 |

木の検査は、親を集合として数える（evidence.mdの注意4に対応）。同じ親から同じ子へ左右2本の辺があっても誤って拒否しない一方、別々の親が2つあれば拒否することを確認した。

## C-01〜C-03 の再判定

| 指摘 | 判定 | 根拠 |
|---|---|---|
| C-01 関数型Skolemの列の意味 | **解消（固定入力の範囲）** | 非対称の対照モデル（X:2、Y:1）で、XMLの列順が「引数→値」であることを確認した。JSONの組の順はm2_xmlがXMLと一致することを検査しているので、Nested-0の列の役割がつながる。役割はTSVに記録。Nestedの意味（各xについてy≠x）を検査し、組の欠落と `[x,x]` を拒否する。一般のモデルへの解釈は保証しない（m2d.mdの記載どおり） |
| C-02 checkの対応範囲 | **解消** | m2d.mdに5件だけと明記。未登録のcheck（Skolemなし）を試験で拒否 |
| C-03 失敗の分類 | **解消** | 直積が1つでない型とuniv列は Unsupported（例外の型で区別）、IllegalArgumentは Invalid、その他は Internal。union・univ・未登録が Unsupported になることを試験で確認 |

## M2の必須条件（AC-01〜AC-07）

| AC | 判定 | 根拠（監査） |
|---|---|---|
| AC-01 指定環境で実行できる | PASS | audit-m2a（独立したクリーン再ビルド、依存一覧がバイト同一）、V2 |
| AC-02 正本で検証し、不正を拒否する | PASS | audit-m2c V2/V4、V2 |
| AC-03 同じ解での独立比較 | PASS | audit-m2c V4（比較器への変異15件を全検出）、V2（13変異） |
| AC-04 消費側の独立試験でモデルの意味を検証 | PASS | m2_semantics（Scala・XMLに依存しない）と、監査担当の変異21件 |
| AC-05 Int・空field・共有・循環・継承等に対応、または明示的に対象外 | PASS | 対応: Int、負値・境界、空field、共有、循環、三項、孤立点、集合・関数型の証人。明示的な対象外: extends、in、seq、String、時相、import、範囲scope、未登録のcheck、空・0項の証人（audit-m2b-revision、audit-m2c） |
| AC-06 SAT/UNSAT、不正入力、例外、未対応を区別 | PASS | audit-m2b-revision |
| AC-07 元資料と正本が不変で、オフラインの証拠試験が通る | PASS | V1 |

**判定: 監査担当として、M2の必須条件AC-01〜AC-07はすべてPASSと判断する（固定入力・初解・macOS/JDK 17の範囲）。重大な未解決事項（High）はない。**

## 残る事項（M2の合格を妨げない）

- 決定記録の「M2 条件付き移行承認」節と「M2b 再開」節は、まだ未コミット。内容が松田さんの承認どおりかの確認と、M2完了の判断は松田さんが行う。
- L-01（check.pyが `global` を検査しない）は範囲を明記済み。L-02（外部診断の秘匿）はM3。
- M2の範囲外で未検証: 列挙（初解のみ）、固定入力以外のモデル、外部I/O・応答契約・終了状態（P-01〜P-03、F-09）、OS隔離（F-06）、N-07の実行時の状態保持。いずれもM3の承認と受け入れ条件の対象。
- 証人の出力は、審査済みの5件の固定入力に限る。公開する能力として一般化しない。
