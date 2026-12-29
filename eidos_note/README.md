# Eidos 検討用パッケージ（2026-12-09）

Eidos（Alloy モデルからテストケース／プロパティベーステストを生成する道具、TestEra の簡略・汎用化版）の現行資料一式。AI に設計検討を依頼するための束。

## 中身

### spec/ — JSON 出力仕様（現行の正本）
- `testera-output-v02.schema.json` — 出力形式 v0.2 の JSON Schema。これが生成側（Scala 実装）と各言語の消費側の間の契約。
  - Skolem 証人はケース単位の任意フィールド `witnesses` に置く（名前は Alloy の `$...` 形式を保持）。
  - Int アトムの id は値そのもの（例：`"7"`）。抽出器が合成する。
- `eidos-v02-skolem-draft.md` — v0.2 の Skolem 証人の扱いを決めたときの下書きメモ。
- `eidos-example-binary-tree.json` / `eidos-example-shared-cyclic.json` — 出力例。

### java-loop/ — Java ハーネスと列挙実験
- `RunAlloy.java` / `EnumAlloy.java` — Alloy JAR にモデルを食わせて解析し、解を列挙する Java ハーネス。
- `binary-tree.als` / `int-model.als` — 実験用モデル。
- `binary-tree-output*.json` / `int-output.json` — 変換後の出力（v0.1 形式と v0.2 実験形式を含む）。
- `convert.py` / `analyze_enum.py` / `verify_loop.py` — 変換・分析・検証スクリプト。
- `LOOP-REPORT.md` — 実験の記録。
- `out/` `out-int/` `out-enum/` — Alloy の生出力 XML とマニフェスト。
- ※ `tools/`（JDK と alloy.jar、約524MB）は同梱していない。実行には別途必要。

### memo/ — AI に検討してもらうためのメモ
- `eidos-ai-tool-brief-2026-12-01.md` — 「AI のためのツール」として Eidos を作り直す方向のブリーフ。検討の主文書。
- `eidos-enumeration-experiment.md` — 解の列挙ポリシーの実測メモ（binary-tree.als で run 15解／10形状、check 22反例／14形状など）。列挙方針は意図的に未決定のまま置いてある論点。

## 検討で変えないもの
- 出力の最初の読者は、テストを書く AI エージェントである。
- JSON スキーマという契約と、合格ライン（何をもって合格とするか）は人間が握る。

## 含まれていないもの
- Eidos 本体（Scala 実装）のソースコード — この束は仕様・実験・ブリーフまで。
- v0.1 スキーマ（`testera-output-v01.schema.json`）は旧版のため同梱していない。
