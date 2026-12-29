# Eidos v0.2 たたき台 — Skolem証人とIntの決め事（2026-11-11）

> **決定済み（2026-11-17）**: 松田さんが2点とも「その形で走ってみよう」と承認。v0.2 として正式化済み — 機械可読版 `testera-output-v02.schema.json`、正式出力 `eidos-loop/binary-tree-output-v02.json`、スキーマ文書への反映は `testera-json-schema-v01.md` の v0.2 節。

今朝の一周（`eidos-loop/LOOP-REPORT.md`）で残った論点のうち、実地の裏付けが取れた2点を
決められる形にした。決め事はこの2点だけ。解の列挙方針はまだ触らない。

## 1. Skolem証人の置き場 — v0.2の提案

現状：v0.1には置き場がなく、変換で落としている。
実物（`eidos-loop/out/solution-1.xml`、check `EveryNodeHasLeft` の反例）：

```xml
<skolem label="$EveryNodeHasLeft_n" ID="7">
   <tuple> <atom label="Node$0"/> </tuple>
   <types> <type ID="4"/> </types>
</skolem>
```

つまり「どのノードが assert を破ったか」は `$EveryNodeHasLeft_n = Node$0`。
反例ケースで一番テスト価値のある情報なので、ケース直下に置く：

```json
{
  "id": "case-002",
  "kind": "counterexample",
  "atoms": [{ "id": "Node$0", "sigs": ["Node"] }],
  "relations": [
    { "field": "Node.left", "tuples": [] },
    { "field": "Node.right", "tuples": [] }
  ],
  "witnesses": [
    { "name": "$EveryNodeHasLeft_n", "atoms": ["Node$0"] }
  ]
}
```

設計の要点：

- `witnesses` は任意フィールド（`run` の解には普通出ないので、無い場合は省略）。
- `atoms` はタプル（Skolemは一般にn項あり得るので配列）。1項の場合は要素1つ。
- 名前は `$...` のまま残す（Alloyの生成名で、消費側がassertと対応づける手がかりになる）。
- 注意：XMLの `ID="7"` はXML内部の通し番号で、Intアトムの `"7"` とは無関係。混同しないこと。

## 2. Intの扱い — 決め事2の残り2点への回答案

実物（`eidos-loop/int-output.json`、現行の変換出力）：

```json
{ "id": "7", "sigs": ["Int"], "value": 7 }
```

提案：**このままを正式にする。**

- (a) 合成の要否：要る。IntアトムはXMLのsig要素に列挙されず、タプル内の裸の数値として
  だけ現れる。抽出側で `value` 付きのIntアトム項目を合成する（現行の変換が既にそうしている）。
- (b) ID形式：`"Int$3"` は捨て、`"7"`（10進文字列＝値そのもの）にする。ソルバの同一性が
  数値そのものなので、`Int$3` を作ると同一性を発明することになり、タプル側の書き換えが
  要る。`"7"` ならタプルは書き換えずに済み、参照も宙に浮かない。

スキーマ文書（`testera-json-schema-v01.md`）のプリミティブの例は `"Int$3"` のままなので、
この方針で決まればそちらも `"7"` に直す。

## 決めてほしいこと

1. `witnesses` の形（上記）でいいか。名前を `$...` のまま残すか。
2. IntアトムのIDは `"7"`（値そのもの）で確定でいいか。

## まだ決めないこと

- 解の列挙方針（何件取るか・同型の重複をどうするか）。一周では各コマンドの最初の解だけ
  取った。v0.1の範囲では「最初の解だけ」で進み、方針はEidos本体の設計として後で決める。
