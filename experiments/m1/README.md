# M1 追加実験 2026-12-29

固定した信頼済み入力専用。外部モデルを受け付けない。本体の安全性・性能・対応範囲を保証しない。基点88e6ed9、macOS 27.2.1 (26B131) arm64、Homebrew OpenJDK 27.0.1.1、SAT4J、Python 3.15.3。旧JDK 17との比較は未実施。

[Maven Central 配布物](https://repo.maven.apache.org/maven2/org/alloytools/org.alloytools.alloy.dist/6.2.0/org.alloytools.alloy.dist-6.2.0.jar) org.alloytools:org.alloytools.alloy.dist:6.2.0、取得物のSHA-256 は 6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d。旧XMLのbuilddateは2025-01-09、今回2025-03-10。同じ配布バイナリとは断定しない。JARは同梱しない。

## 再検証

このディレクトリで実行。PyPIのjsonschema 4.26.0を隔離venvに導入（attrs 26.1.0、jsonschema-specifications 2025.9.1、referencing 0.37.0、rpds-py 2026.12.2）。verifyは固定した保存結果を検査。statesはsolveの状態部分だけの設計検査。Python最適化は無効にする。

```sh
python3 verify.py
../../work/m1env/bin/python states.py
python3 mac.py
```

再生成はリポジトリの別コピーで実行（resultsを上書きする）。Probeは固定14コマンドの初解だけ、各深さ0/1/2、列挙なし。試験用に監督側で有限の実行期限を設定する。

```sh
J=/private/tmp/eidos-m1-620.jar
shasum -a 256 "$J"
javac -cp "$J" Probe.java
python3 -c 'import subprocess,sys; subprocess.run(["java","-Xmx512m","-Dorg.slf4j.simpleLogger.defaultLogLevel=warn","-cp",".:"+sys.argv[1],"Probe"],stdout=open("results/api.tsv","w"),timeout=60,check=True)' "$J"
python3 verify.py
```

## Alloy 観測

results/api.tsv のCMDはモデル名-index-depth、Command.toString()、solver、SAT、cmd.pos.substringによる候補原文。VARは同じID、label、行:列、項数、evalのタプル（位置はカンマ、組はセミコロン）。同じ解をwriteXMLしIDごとに保存。verify.py はタプル内の順序を保ち、組の列挙順だけ無視する。42解すべてSAT、APIとXMLで41変数が一致。旧out、out-intのmanifestとXML、木の正式v0.2の該当commandを参照して計9比較一致。原文候補は今回の単行14コマンドでは行に一致。複数行、コメント、重複行、文字位置の一般保証はない。

|入力と由来の対照|深さ0|深さ1、2|
|---|---|---|
|probes 0 Existsのsome ex / 1 Plainのno A|どちらもなし|同左|
|probes 2 Predicateが呼ぶmissのall pv|$miss_pv|同左|
|probes 3 Pairの異なる二変数|$Pair_first、$Pair_second|同左|
|probes 4 Nestedのsome outer内のall inner|なし|$Nested_inner、二項二組、互いに逆向き|
|probes 5 SetWitnessのgroup|$SetWitness_group、単項二組|同左|
|probes 6 Negativeのnumber|$Negative_number、-1|同左|
|fact 0 Plainはprobes 1と同じ式、Requiredにsome fvを追加|$Plain_fv|同左|
|fact 1 MixedのavとRequiredのfv|$Mixed_av、$Mixed_fv|同左|
|旧木run / check / 旧Int run|なし / $EveryNodeHasLeft_n / $Show_i|同左|

由来は各モデルの一意の束縛名・式と対照から照合した。APIのExprVar.posは全件1:1、XMLのskolemにはlabel・ID・tuple・typesのみで元の宣言位置を直接確認できない。特にPlainにfvの束縛はなく、名前の接頭辞で判別する方法には反例がある。Nestedの列の一般的な由来は対称な値から復元不能。任意モデルの由来判定はINCONCLUSIVE。N-01追試で空関係を確認。0項は未実測。

## macOS 観測

mac.py は制御されたPython子プロセスを使う独立試験。結果はresults/mac.txt（端末出力の行末空白を除去）。通常の制限環境ではsandbox_applyとloopback bindがEPERM、承認された環境で再実行。CPU・メモリ・プロセス群の試験はファイル/通信プロファイルと別々に実行した。

- CPUはRLIMIT_CPUのsoft 1秒/hard 2秒で終了 -24。RLIMIT_AS 128 MiB設定はValueErrorで失敗。強制メモリ上限の成立はINCONCLUSIVE。数値は試験用。
- 新規セッションの親とsleep子を1秒でグループ停止、親 -9、子PIDは検査時に不在。別セッション化や同時生成は未検証。
- 新規一時領域内の試験用外側ファイルに対する直接、..、末端リンク、中間リンクの読取り、直接書込み、127.0.0.1への接続は対照で成功、制限時は全てerrno 1。内側の読書きは成功。終了後に一時領域消滅。競合や親クラッシュ時は未検証。
- 不正プロファイルは65で子の標準出力なし。架空の実行パスは試験用分岐でREFUSED。実製品の起動拒否試験ではない。
- ローカルの man sandbox-exec はDEPRECATEDと明記。試験プロファイルは特定ファイルだけを対象にしたallow defaultであり本番転用禁止。[Apple App Sandbox](https://developer.apple.com/documentation/security/app-sandbox)を次の候補とし、署名済みヘルパーでのJVM動作と資源隔離は未実証。

### 再監査後の追試

元の36解に、probes 7とfact 2のEmptySetを各深さで追加。いずれも $EmptySet_g は単項0組（TSVで []、XMLではtypesだけ）。fact 2では $EmptySet_fv も存在。旧36件のAPI行は不変。verify.pyは空集合を変数単位で照合し、toStringを原文から合成せずAPI、XML、旧記録を比較する。states.pyの追試は正例14、格納/終了負例238、追加変異10件。
N-07追試ではvalidateとserializeでの既知UNSAT保持を正例2件と観測値不一致等の負例14件で確認。
