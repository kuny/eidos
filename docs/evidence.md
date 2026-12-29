# 実験資料の読み方と再検証

## オリジナルの保存場所

2026-12-09の検討パッケージを `eidos_note/` にそのまま残した。スキーマのみ開発用の正本として `spec/` にバイト同一のコピーを配置した。

| ファイル | 意味 |
|---|---|
| eidos_note/memo/eidos-ai-tool-brief-2026-12-01.md | AI向けへの転換ブリーフ、人間の承認事項と検討論点 |
| eidos_note/memo/eidos-enumeration-experiment.md | 2026-11-18の列挙実験 |
| eidos_note/spec/eidos-v02-skolem-draft.md | v0.2の承認記録 |
| eidos_note/java-loop/LOOP-REPORT.md | 二分木とIntの一周の実験 |
| eidos_note/java-loop/RunAlloy.java, EnumAlloy.java | Alloyを実行するJavaハーネス |
| eidos_note/java-loop/out*, *.als | 保存済みXML、マニフェスト、モデル |
| eidos_note/java-loop/convert.py, verify_loop.py, analyze_enum.py | 実験専用の変換・消費側検証・列挙分析 |

## 実測の整理

Museの記録ではAlloy 6.2.0、SAT4J、Temurin JDK 17で実行。保存されたXMLと分析スクリプトを2026-12-29にオフライン再確認した。

| コマンド | 保存解数 | ラベル非依存の形 | 元の計測時間 |
|---|---:|---:|---:|
| run Show for 3 Node | 15 | 10 | 747 ms |
| check EveryNodeHasLeft for 3 Node | 22 | 14 | 199 ms |

実験では最大50件に達せず探索が尽きたと記録されている。今回再確認したのは保存データ（解数・形数・証人）であり、ソルバを再実行したわけではない。別モデル・ソルバ・環境への一般化、最小性・実行時間の保証はしない。

- runの初回解はrightだけの3ノードチェーン。
- checkの初回反例は1ノードでleftを持たない。
- このcheckの証人がNode$2だったのは22件中17件。
- IntモデルではItem.v = 7の保存解がある。XMLのrunにも `$Show_i` というSkolemが存在する。v0.2のwitnessesの対象はcheckとしている点に注意。

## 既存資料と検証の注意点

1. `spec/testera-output-v02.schema.json` が正本。元資料のeidos-example-*.jsonは実際には **v0.1**。そのままv0.2の合格例にしない。Intの `int-output.json` もv0.1。
2. `binary-tree-output-v02.json` は正式v0.2資料。一方 `binary-tree-output-v02-experimental.json` はversionが異なり、model.noteも正本では許容されない。実験用に保存する。
3. `convert.py` はv0.1変換器でSkolemを落とす。Intを関係内の裸の数値ラベルから補うが、証人だけに現れるIntなどは未対応。subset sigや複雑なscopeの完全な実装とみなさない。
4. `verify_loop.py` は未同梱のv0.1スキーマを参照する。実行をそのまま新しい合格条件にできない。また、leftとrightが同じ子を指す場合を別々の親と数えるが、元Alloy factは親ノードの集合を数える。このモデルでは共有する2辺を許している。新しいテストでは同じ親を重複カウントしない。
5. `analyze_enum.py` は小さい二分木用。shapeのキーは関係だけなので一般の孤立ノード数、sig所属、n項関係、固定値、証人の差を表現しない。新しい再検証ではノード数とラベル付き辺をキーに含める。汎用同型判定器ではない。
6. `tools/` のJDK/Alloy JARは元パッケージに含まれない。以前のScala本体も含まれない。2026-12-29の作業環境ではJava Runtimeが見つからなかったため、Alloy再実行は INCONCLUSIVE。
7. 元メモに参照されている旧スキーマ文書・三権分立プロトコルは同梱されていない。記録を推測で補完しない。

## オフライン検証

```sh
make test-evidence
# 旧列挙集計（任意）
(cd eidos_note/java-loop && python3 analyze_enum.py)
```

新しいテストは正本と元スキーマの一致、保存XMLとv0.2ケース、証人、Int、共有/循環、実験モデルの意味、保存解の集計を確認する。これは本体の検証とは別。

`tests/fixtures/` に追加した v0.2 資料は、元v0.1 JSONのversionだけを変更した派生例。新しいソルバ実測ではない。

## Javaハーネスでの再現候補（今回未実行）

JDK 17とAlloy 6.2.0の適切なJARを別途用意し、JARの由来とハッシュを記録してから実行する。元ディレクトリへ出力しない。

```sh
# リポジトリ直下。ALLOY_JARは手元の絶対パス
mkdir -p work/repro/{classes,tree,int,enum}
javac -cp "$ALLOY_JAR" -d work/repro/classes \
  eidos_note/java-loop/RunAlloy.java eidos_note/java-loop/EnumAlloy.java
CP="$ALLOY_JAR:work/repro/classes"
java -cp "$CP" RunAlloy eidos_note/java-loop/binary-tree.als work/repro/tree
java -cp "$CP" RunAlloy eidos_note/java-loop/int-model.als work/repro/int
java -cp "$CP" EnumAlloy eidos_note/java-loop/binary-tree.als work/repro/enum 50
```

保存データとの比較は、解の順序、ラベル、時間の完全一致ではなく、モデルの意味、参照整合性と対応するソルバ解に照らして行う。

## 開発準備時の検証記録（2026-12-29）

| 確認項目 | 状態 | 根拠 |
|---|---|---|
| 正本の同一性 | PASS | SHA-256: `7c0d32e83626adb48b20d8fd8f02b9980b270e81ac62f0ea8c98986905167052` |
| 保存データの独立検証 | PASS | `make test-evidence`、Python 3.15.3、9テスト |
| 列挙の旧分析 | PASS | 保存XMLで15/10、22/14、証人Node$2が17件を再集計 |
| 正式なDraft 2020-12検証 | INCONCLUSIVE | `make test-schema` はjsonschema未インストールのため終了コード2 |
| Alloyの再実行 | INCONCLUSIVE | Alloy JAR未同梱、Java Runtime未発見 |
| Scala本体のビルド・実行 | 未実装 | 本体コードの提供・追加なし |

保存データの検証に合格したことは、新しいScala実装の合格を意味しない。
