# M3b 隔離成立性と監督の中間記録（2026-12-29）

基点f41fa6b。**未完了。解析は拒否。** F-06 / P-07 の候補であるApp Sandboxの最小構成を評価した。プロセス全体のメモリ制限が成立せず、署名済みJVMへの接続、正常解析からの部分回収、公開機能には進んでいない。代替方式の判断は松田に依頼。M1のsandbox-execプロファイルは使わない。

## 再現と境界

macOS 27.2.1 (26B131) arm64、Apple clang 21.0.0、OS付属codesign、Python 3.15.3。M2からの依存変更なし。App Sandbox entitlementのみでローカル試験用ad hoc署名。信頼する開発用ツリーを前提にした試験で配布用署名や敵対的な実行バイナリ交換への対策ではない。

1. python3 project/trial.py でM2/M3a既存の固定入力回帰を実施。新しい隔離経路と独立。M3bのフォールバックには使わない。
2. sh tests/m3b/build.sh で作業用work/m3bに固定の対照とProbe.appを作成。
3. python3 tests/m3b/probe.py でメモリ、子生成、専用一時領域、loopbackの対照試験。試験用の子が別セッションを作れるかを確認後、その子は自ら直ちに終了しwaitpidで回収する。
4. work/m1env/bin/python tests/m3b/check.py で監督・拒否試験。2〜4はmacOS実機、3〜4は開発環境の外側の制限が結果に干渉しない許可環境で実施。通常のM2/M3aコマンドからこれらの試験を起動しない。

## 実測

- **MA-01 プロセス全体のメモリ上限はFAIL**。ローカルSDK sys/resource.h はRLIMIT_RSSとRLIMIT_ASが同じ番号。setrlimitでsoftを4096、2048、1024、512、256、128、64、32 MiBに変え、最後にsoft/hardを32 MiBに揃えた。双方のバイナリで全てEINVAL（22）、getrlimitで両値とも9223372036854775807。48 MiBだけを割り当てページに書き込んだ時のRSSは制限側52,117,504 bytes、対照51,986,432 bytes。設定そのものが失敗した。OS全体の枯渇は起こしていない。JVMヒープや事後的な監視で代替していない。
- **AC-11 限定試験PASS、総合INCONCLUSIVE**。専用ファイルの絶対パス、inner/../、末端リンク、中間リンク経由の読取open、直接の書込open、IPv4 loopbackのbindとconnectは対照で全て成功。署名側は全てEPERM（1）。相対パスではcwd変更でENOENTとなったため、絶対パスで再測定。任意の経路、他の通信、App Sandboxコンテナ内の永続データ、競合、JDKやJARへのアクセス境界は未実証。
- App Sandboxだけではforkとsetsidの双方が成功。試験プロセス自身にRLIMIT_NPROCのsoft/hard 0を設定するとforkはEAGAIN（35）。監督下の固定プローブはこの設定とcore出力禁止を必須とし、直接の子だけを停止する。killpgがEPERMとなった試行があり、プロセス群停止の成功は主張しない。別の生成手段や親の突然死時を含む全子孫不在はINCONCLUSIVE。
- **AC-09 監督試験の範囲のみPASS**。固定プログラム、空環境、close_fds、専用一時cwd、stderr破棄、stdin/stdout専用パイプ。単調時計の試験期限1秒、EOF後待機最大0.3秒、kill後の回収待機最大1秒。通常終了、非ゼロ、SIGKILL、途中EOF、切断、誤ったフレーム、出力超過、停止前後の期限超過等19件を試験。全件で直接の子の終了状態と専用一時ディレクトリ消滅を確認。停止対象3件は-9。実機での制限は監督下の試験子に限り、OSの起動やファイル操作自体の無期限停止を保証しない。
- **L-02 試験範囲PASS**。親の合成秘密環境変数と継承可能なfd 42が子にないこと、stderrや不正フレームの印が結果に入らないことを確認。例外本文を返さない。JVM異常ログやOS診断は未確認。
- **INV-09/10と故障注入**。実解析の代わりに検証済みの固定フレームだけを再送する専用試験。親はM3aのTree-1の1件を正本、同一解XML、監査情報、独立意味検査で確認し、実行ごとの識別子と全バイト一致を要求。識別子だけでは信用しない。検証済みフレームなしはunknown、受信後はsat、正常時もcase_limitのみ。途中破損や重複で全破棄。正常終端やUNSATを受け付ける経路はない。実際の未知の解の由来・完全性を実証したものではない。
- 試験データ375 bytes、識別子と終端込み420 bytes。419でoutput_limit、420/421で正常なcase_limit、375ではフレーム未完成で結果なし。実効上限は読取側で、超過検出用1 byteを別途読む。全て試験値。件数はM3aの回帰で検証、M3b試験は1件に限る。MA-02で想定するOOMは専用終了値75の注入であり実メモリ枯渇試験ではない。
- **拒否**。supervisor.analyzeは常にISOLATION_UNAVAILABLE。実際のAlloy処理は起動しない。試験プロセスも署名確認に失敗すれば起動しない。試験手順が動作してもこの拒否は解除されない。

## 回帰と判断

make test-evidence 9、make test-tmux-guard 6、make test-schema PYTHON=work/m1env/bin/python 13、python3 project/trial.py（M2、M3a 30シナリオ延べ103件・変異4件）PASS。承認済み資料・既存試験の変更なし。AC-09とAC-11全体は未達。M3c移行不可。プロセス全体のメモリ強制制限と隔離を同時に実証できる方式について人間の判断を要する。

## audit-m3b 後の差分（MB-01/02）

初回監査でunknown/output_limitという状態表にない組み合わせと、試験子の自己制限なしでは別セッションの孫が残ることが判明した。上記初回記録に対し以下を優先する。

- MB-01 試験IPCの読取上限は外部文書の出力上限とは別。未検証フレームのまま上限を超えた場合（375 bytes）はunknown/error/WORKER_FAILEDで両データなし。完全なSAT確認済みフレーム後の419 bytesはsat/output_limit・partialDataあり。外部応答Schemaは確定しない。IPC制限の外部表示はM3cの判断事項。
- MB-02 本試験の監督側で起動する固定のlaunch.cが、署名済みプローブにexecveする前に自プロセスのRLIMIT_NPROCとCOREをsoft/hard 0に下げる。設定・確認・起動の失敗は非ゼロ。環境は空。子側のfaultsは自己設定せず継承値とloopback bind拒否を確認。監督側ランチャー経由で、自己制限しないchildモードのforkもEAGAIN（35）となり、別セッション化前に停止した。比較用probe.pyの直接起動は制限有無の専用対照のみで、失敗時の代替ではない。試験19件も再実行PASS。
- これは同じ方式での起動順修正。信頼済みツリーの制約、MB-03、MB-04、別の生成経路・JVM・メモリ制限の未実証は残る。解析拒否とM3c移行不可を維持する。

## audit-m3b-revision 後の差分（MB-05）

監督側で検証するバンドルの外にlaunchがあり、置換された場合を検出できなかった。launchをProbe.app/Contents/Resourcesに移し、アプリ署名前に組み込んだ。CodeResourcesに収録されることを確認。親はバンドル署名、entitlement、launchとProbe両パスの解決先を確認し、同じバンドルのlaunchだけを使用する。試験用コピーで署名後にlaunchを対照バイナリに置換し、検証と起動要求が拒否された。19試験と起動前NPROC試験もPASS。ad hoc再署名や検証後の敵対的な差し替え（MB-03）は未解決。本番の信頼根や隔離成立は主張しない。
