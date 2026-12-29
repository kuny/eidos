# M3a 有界列挙 2026-12-29

基点6d297d7。M2完了承認を受け、Test内の固定静的モデルでAC-08を検証。macOS arm64、Temurin 17.0.21.1+2、Scala 3.3.6、sbt 1.10.11、Alloy dist 6.2.0、SAT4J。依存は[m2a](m2a.md)と[m2c](m2c.md)から変更なし。追加の外部入力や公開操作なし。

## 実装と判定範囲

- Enumeration.runはFixture、index、正の件数上限を取る。初回は既存Adapter。非正値は実行前に拒否。初回UNSATだけがunsat。初回SATから先はsatを保持。各解をExtractで新しいアトム表へ写し、GraphData.validate後に限り不変のVectorに追加する。next()前にN件判定し、追加探索なしで止める。非増分は明示的な失敗。次解のsatisfiable()がfalseなら列挙終端。例外から探索終端を推論しない。
- Stop.End / Limit / Failedを区別。初回UNSATは空のdata、SAT終端は全件data。case_limitはエラーなしのpartialData。途中の実行・抽出例外や未対応ではerrorで、それ以前の非空の検証済み部分だけpartialData。Invalid、不正参照、最終構築失敗など契約の信頼性を失う場合はerrorで両方なし、caseCount=0。初回解析失敗等はunknown。既知の探索事実は保持。終了コードや外部応答の実装は行わない。
- Json02.documentは一コマンドのメタデータと各ケースを一文書にする。取得順の文書内連番。各ケースの参照はローカル解決。重複削除なし。全件をメモリに保持するため件数上限だけでは資源隔離にならない。
- Stepsはパッケージ内の試験用差替え箇所。EnumerationTestは各解をnext前にXML保存し、監査情報、呼出回数と内部状態、結果候補をtarget/m3aに記録する。tests/m3a.pyは結果全体を正本で検証し、さらに各ケースを一つずつ同一解のXML、M2の意味検査と比較。実行系内の検査はScalaの型と意味検査で、正式なDraft 2020-12検査と独立比較は試験側。試験成否は両方の成功が条件。証拠用の一時ファイルは外部契約ではない。

## 再現・観測

リポジトリ直下、M2の専用環境で python3 project/trial.py（cleanから実行）。Scala・Python両方が終了0。以下は当該実行の観測で、列挙順・件数・時間の一般保証ではない。

|試験|格納・観測結果|next呼出数|
|---|---|---|
|木run、上限64|sat/exhausted、data 15|15|
|同、上限14 / 15|sat/case_limit、partialData 14 / 15|13 / 14|
|同、上限16|sat/exhausted、data 15|15|
|木check、上限64|sat/exhausted、data 22|22|
|Int run、上限6|sat/case_limit、partialData 6|5|
|矛盾run・恒真check|unsat/exhausted、空data|0|
|次解例外、3件目の抽出例外|sat/error、partialData 2|各2|
|2件目未対応|sat/error、partialData 1|1|
|2件目の参照破損|sat/error、全破棄|1|
|終端後の契約失敗|satまたはunsatを維持、error、全破棄|15 / 0|

SAT4Jのこの構成では最後のSAT解に対してさらにnextを呼ぶと非充足の解オブジェクトを受け取った。残数は上限到達から判断できない。上限ちょうどの試験は先行の終端確認済み実行から件数を求める。重複解を意図的に再生し同一内容でも別IDで二件残ることも検査。非増分・例外は注入したもので、実solverが自然発生させた障害ではない。

- AC-08、INV-05/09/10 PASS。内部状態と格納先・件数・呼出数を含む30シナリオ。0/負上限、初回例外、初件抽出失敗、空証人も検査。
- INV-01〜08 PASS。複数試行で返された延べ103件（異なる解の数ではない）。後続ケースのID重複、kind逆転、証人消失、他ケースにしか存在しない参照を独立検査で拒否。M2回帰13 SAT・2 UNSAT・19拒否、XML/Schema 11件と4拒否、意味11+3、列対照と変異3+13 PASS。
- make test-evidence 9、make test-tmux-guard 6、make test-schema PYTHON=work/m1env/bin/python 13件 PASS。正本、旧実験、既存期待値に変更なし。

M3b以降は未承認。既存の試験起動期限は製品のtimeout試験ではない。強制停止・資源上限、OS隔離、外部応答Schema・終了値、配信障害は今回の判定外。M2のSkolem固定5件等の制限を維持。
