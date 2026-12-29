# M2a 独立監査 — 固定入力の環境検証

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 3b0782c

## 対象と前提

- 依頼: Codex（agent-mcp、id T77A7INBB6CEUFJSX7BHNYZGGA）。範囲はM2aのみ。M2bは未着手。
- 対象（未コミット）: `docs/reviews/m2a.md`、`build.sbt`、`project/`（build.properties、check.py、inventory.py、m2、maven-lock.tsv、repositories）、`src/test/scala/eidos/Smoke.scala`、`.gitignore` の2行、`docs/decisions.md` の「M2 条件付き移行承認」節。
- 決定記録の前節（M1の部分決定）は、松田さんのコミット3b0782cに含まれている。新しい「M2 条件付き移行承認」節は未コミットで、監査担当は松田さんの承認を直接確認していない。この節の内容が松田さんの決定どおりかは、人間の確認事項として残す。
- 対象・期待値は変更していない。再ビルドと負例はスクラッチ領域のコピーで実施した。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `make test-tmux-guard` / `make test-schema`（監査担当のvenv） | PASS 9 / 6 / 13 |
| V2 | `git diff --exit-code 3b0782c -- spec eidos_note experiments tests .claude CLAUDE.md AGENTS.md docs/agent-communication.md` | 差分なし（AC-07、D-02） |
| V3 | work/m2 の alloy.jar / sbt.jar / jdk.tar.gz のSHA-256 | m2a.md、check.py、build.sbt、project/m2 の値と一致。jdk.tar.gzは同梱の `jdk.json`（Adoptium API）の package.checksum とも一致 |
| V4 | **独立したクリーン再ビルド**: リポジトリをスクラッチへ複製し、work/m2には3つの成果物だけを置いた（boot/cache/ivy/global は空）。JDKを展開して `project/m2 clean 'Test/runMain eidos.Smoke'` | 終了0。`welcome to sbt 1.10.11 (Eclipse Adoptium Java 17.0.21.1)`、Scala 3.3.6でコンパイル、`PASS JDK 17.0.21.1+2 sat4j SAT`。監査担当の環境ではUnixソケットのEPERMは起きなかった |
| V5 | V4で取得したキャッシュで `project/check.py` と、`inventory.py` の出力と `maven-lock.tsv` の比較 | PASS。**バイト同一**（131 JAR）。Maven Centralから独立に取得した結果がロックと一致 |
| V6 | 負例 N1: alloy.jarの1バイトを改変してSmokeを実行 | 終了1、`requirement failed: Alloy digest mismatch` |
| V7 | 負例 N5: sbt.jarの1バイトを改変 | 終了1、`work/m2/sbt.jar: FAILED`（起動前に停止） |
| V8 | 負例 N3: cacheに未登録のJARとPOMを追加して check.py | 終了1、`Maven inventory mismatch` |
| V9 | 負例 N2: `work/m2/boot` を削除して check.py | **終了0、PASS**（M2A-01） |
| V10 | 負例 N2b: `work/m2/ivy/` に未登録のJARを置いて check.py | **終了0、PASS**（M2A-01） |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| AC-01（M2aの範囲: 指定環境でビルド・実行できる） | PASS | V4。JDK 17.0.21.1、Scala 3.3.6、sbt 1.10.11、Alloy 6.2.0、SAT4J。製品のエントリポイントはない（M2aの範囲どおり） |
| AC-07 | PASS | V1、V2 |
| D-02 / D-05 / D-07 | PASS | 正本は不変。Alloy 6.2.0のJARはハッシュで固定。Scala 3 |
| D-06 | PASS（注記あり） | 失敗経路（V6〜V8）はいずれも非ゼロで終了する。check.pyの範囲の不足はM2A-01 |
| D-09 / P-09 | NOT_APPLICABLE（記録のみ） | ライセンス名の記録はある（LGPLはjna 2件とAlloy内のSAT4J）。再配布の審査はP-09に留保されている |
| 決定「M2 条件付き移行承認」（F-06/08: macOSの信頼済み固定入力のみ） | PASS | Smokeは定数のモデル文字列だけを使い、引数を拒否し、JDK 17とMac OS Xを要求する。任意入力の経路はない |
| P-08（候補構成の実証） | PASS（実証）／採否は松田さん | 構成が動作し、依存が再現可能であることを実証した。確定は決定事項 |

## 指摘

重大な問題（High）はない。

### M2A-01 Low — check.pyの検査範囲がm2a.mdの表現より狭く、検査対象が見つからないと空振りで通る

- 再現: V9（bootディレクトリがなくてもPASS）、V10（ivy配下の未登録JARを検出しない）。`global/`、ivy、展開済みJDKは検査対象外。
- 影響: 「inventory照合PASS」は「cache配下が一覧と一致し、boot配下のJARがすべて既知」という意味しか持たない。bootが空でも通るので、ビルドが実際にどの成果物を使ったかの証拠にはならない。展開後のJDKについてはm2a.mdが対象外と明記しているが、boot・ivy・globalについては明記していない。
- 修正案: bootにJARが1つもなければ失敗にする。ivy・global配下のJARも同じ一覧で照合するか、対象外であることをm2a.mdに明記する。M2bの前に直すのが望ましいが、次の段階を止めるものではない。

### M2A-02 Low — Smokeは「SAT」しか確認しない

- 内容: 常にSATを返すような故障を検出できない。M2bでアダプターがSAT/UNSATを分けて扱うので、そこで矛盾するfactのrunによるUNSATの対照試験（design-001 M2bの計画どおり）を必ず入れること。M2aの合格には影響しない。

### 情報

- I-M2A-1: sbtは子プロセスの標準エラー（KodkodのINFO）を `[error]` という接頭辞で表示する。m2a.mdにも記載がある。ログを機械で読む場合は、接頭辞で失敗と判定しないこと。
- I-M2A-2: check.pyは `work/m2` と `project/inventory.py` を相対パスで参照するので、リポジトリ直下からしか動かない（他の場所では非ゼロで失敗し、安全側）。
- I-M2A-3: 依存の取得は署名検証ではなく、取得時点のハッシュの記録。V5でMaven Centralから今日取得し直した結果とは一致した。

## 次の段階に進めるか

- **M2a: 必須条件はPASS。重大な未解決事項はない。** 監査担当としては、M2bの開始を妨げる指摘はない。M2A-01、M2A-02はLowで、M2bの中で扱える。
- ただし、M2bへの移行判断と、未コミットの「M2 条件付き移行承認」節の確認は松田さんが行う。
- 未検証: 第三者の署名、展開後のJDKの完全性、再配布の可否（P-09）、Alloy内のSAT4Jと単体配布版の同一性。
