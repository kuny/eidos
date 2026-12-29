# M2a 固定入力の環境検証（2026-12-29、基点3b0782c）

AC-01/07、D-02/05/06/07/09、P-08。macOS 27.2.1 arm64、Python 3.15.3。独立レビュー前の実施記録。TestだけにAlloyを置き、Smokeは引数なしで定数モデルを解析し、SAT4Jの選択とSATを確認する。製品用のエントリポイントは作らない。

## 再現

専用の空のwork/m2に下表の順でjdk.tar.gz、sbt.jar、alloy.jarを配置。project/check.py記載のSHA-256を展開・起動前に照合する。ツールは検証済みのローカル展開物を前提とする。グローバルJDKの変更は不要。

|取得元と版|SHA-256|ライセンス根拠|
|---|---|---|
|[Adoptium Temurin 17.0.21.1+2 mac aarch64](https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.21.1%2B2/OpenJDK17U-jdk_aarch64_mac_hotspot_17.0.21.1_2.tar.gz)|2a88ccb044a8fb00957be93245da6357c11b55717511509d147cbcc5d93b2109|GPLv2 + Classpath Exception、同梱legal/java.base、配布APIと照合|
|[Maven Central sbt-launch 1.10.11](https://repo.maven.apache.org/maven2/org/scala-sbt/sbt-launch/1.10.11/sbt-launch-1.10.11.jar)|e988d533a020e5b60ec22c3b5df4cd3e3df465f4fdc3951c63036e21483978e4|sbt Apache-2.0、同梱物は別条件|
|[Maven Central Alloy dist 6.2.0](https://repo.maven.apache.org/maven2/org/alloytools/org.alloytools.alloy.dist/6.2.0/org.alloytools.alloy.dist-6.2.0.jar)|6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d|M1と同一。manifest Apache-2.0、内包SAT4Jはsat4j.version表記2.3.1、LICENSES/SAT4J.txtはLGPL 2.1。個別バイナリ版との同一性は未確認|

[取得一覧](../../project/maven-lock.tsv)はSHA-256、Maven Centralのmaven2/以下の版付きパス、POMまたは親POMのlicense名。Scala 3.3.6コンパイラ・ライブラリとsbt 1.10.11を含む131 JAR。初回取得物の記録であり署名検証ではない。再配布審査はP-09に留保。開発用Schema検査は[M1と同じvenv](../../experiments/m1/README.md)。

```sh
mkdir work/m2/jdk
tar -xf work/m2/jdk.tar.gz --strip-components 1 -C work/m2/jdk
project/m2 clean 'Test/runMain eidos.Smoke'
python3 project/check.py
```

## 結果

- 空の専用boot/global/ivy/Coursierキャッシュから上記clean実行と再実行がともに終了0。sbt 1.10.11、Scala 3.3.6、PASS JDK 17.0.21.1+2 sat4j SAT。solverのINFOは子のstderr。制限環境でsbt起動時のUnixソケットがEPERMとなるため許可された環境で実施。
- inventory照合PASS。別の一時ディレクトリをcwdにしてproject/check.pyを絶対パス実行、alloy.jar欠落時FileNotFoundError、内容brokenでdigest mismatchを確認。いずれも非ゼロ。展開後JDK改変防止や第三者署名の保証は対象外。
- make test-evidence 9件、make test-tmux-guard 6件、make test-schema PYTHON=work/m1env/bin/python 正例4・拒否9 PASS。git diff --exit-code 3b0782c -- spec eidos_note experiments tests は差分なし。実証範囲は固定モデルのビルドと実行に限る。
