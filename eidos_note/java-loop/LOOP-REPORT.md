# Eidos 一周レポート — 二分木の題材（2026-11-11）

松田さんの指示「二分木の題材で一周、こちらで回してみて」を受けて、Alloy モデル → 解 → v0.1 JSON → 別言語での読み戻しと検証、までを実際に回した記録。

## 回した経路

- 実行環境: Temurin JDK 17 + Alloy 6.2.0（`tools/` に配置、ソルバは既定の SAT4J）
- モデル: `binary-tree.als` — Node（left/right とも lone）、fact で「非循環・親は最大1つ・根は1つだけ・全ノードが根から到達可能」を課した二分木
  - `run Show for 3 Node`（#Node = 3）
  - `check EveryNodeHasLeft for 3 Node`（「全ノードに左の子がいる」という偽の assert → 反例を期待）
- ハーネス: `RunAlloy.java` — 松田さんの iPhone ハーネスと同じ形（Java + Alloy JAR にモデルを与えて解析し、解を返す）。解は XML で出力
- 変換: `convert.py` — XML → `binary-tree-output.json`（testera-output v0.1、run の解と check の反例を 1 ファイルに 2 ケース）
- 検証: `verify_loop.py` — Python の読み取り層

## 結果（全部 PASS）

- スキーマ検証: PASS
- XML ↔ JSON の一致: アトム・タプルとも過不足なし（変換で情報を落としていない／作っていない）
- case-001（instance、3ノード）: JSON だけから木を復元し、IsTree の条件（根1つ・到達可能性・非循環・親最大1つ・left/right は lone）を Python 側で再検証して成立
  - 復元された形: 根 Node$1 → 右 Node$0 → 右 Node$2 という偏ったチェーン。left は不使用。**ソルバの最初の解はこういう任意の形**で、手書きサンプルのような整った形にはならない
- case-002（counterexample、1ノード）: 木の条件は満たしたまま、assert だけを破っていることを再検証（Node$0 に左の子がない）
- 追加の小実験（`int-model.als`）: Int フィールド持ちのモデルでも一周。Item.v = 7 を JSON から読み戻して `v > 2` の成立を確認

## 途中で踏んだもの

- Alloy 6.2.0 の `writeXML(String)`（1引数版）は内部で null を渡して NPE になる。2引数版（extraSkolems に空リスト）で回避
- Alloy 6 の API 移動: CompUtil は `edu.mit.csail.sdg.parser` へ、A4Options.solver は SatSolver 列挙ではなく SATFactory に変更。松田さんの Alloy 4 JAR（iPhone ハーネス）とは API が違う。なお松田さんの Scala 側はすでに Alloy 6 で動いている（2026-11-11 本人確認）ので、この差分は「上げる場合」ではなく Scala 側そのものの話になる

## 違和感・v0.2 論点

1. **Skolem 証人が v0.1 に置き場がない。** check の XML には `$EveryNodeHasLeft_n = Node$0`（どのノードが assert を破ったか）が出る。反例ケースでは、これがテストとして一番欲しい情報のはず。現行変換では落としている。v0.2 候補: `case.witnesses` のような置き場
2. **Int アトムは XML の sig 要素に列挙されない。** タプルの中だけに裸の数値ラベル（`"7"`）として現れる。変換側で Int アトム項目を合成しないと、タプルからの参照が宙に浮く（実際、初版の変換はこれで参照不整合になった）。あわせて、スキーマ文書が想定していた ID 形式 `"Int$3"` と、ソルバが実際に使う同一性 `"7"` が食い違う。今回は同一性保持（タプルを書き換えない）を優先して `"7"` のままにした
3. **空のフィールド**: XML はタプル0件でも field 要素を出す。JSON でも `tuples: []` で残したので、「フィールドが存在して空」と「フィールド自体がない」を消費側で区別できる。この方針で問題なし
4. **command 文字列**: JSON に入るのは Alloy の描画形（`Run Show for 3 Node`）で、.als の原文（`run Show ...`）ではない。原文が要るなら Command オブジェクト側から取る必要がある
5. **解の列挙方針は未着手**: 今回は各コマンドの最初の解だけを取った。何件取るか、同型の重複をどうするかは Eidos 本体の設計として残っている
6. stats.solveMs には変換（Kodkod への翻訳）時間も含まれる。大まかな目安としてのみ有効

## 決め事4点の現状

1. グラフ正規形＋kind 2値 — 一周して問題なし。instance / counterexample の区別で消費側の検証まで通った
2. Int の扱い — `value` 付きアトム方式自体は機能する。ただし上記2（合成の要否と ID 形式）が未決のまま残った
3. 複数解を1ファイルの cases 配列 — run と check の混在でも機能した（ケースごとの command / scope が効いた）
4. 入れ子の別形 — この規模では不要だった。表形式だけで復元・再検証まで完了

## ファイル

- `binary-tree.als` / `int-model.als` — 題材モデル
- `RunAlloy.java` — 実行ハーネス（要 alloy.jar）
- `out/solution-0.xml`, `out/solution-1.xml`, `out/manifest.txt` — ソルバ出力
- `convert.py` — XML → v0.1 JSON 変換
- `binary-tree-output.json` / `int-output.json` — 変換結果
- `verify_loop.py` — 読み戻しと再検証
- 実行環境は `tools/`（JDK 17 + alloy.jar 6.2.0）
