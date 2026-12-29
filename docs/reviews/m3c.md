# M3c 内部候補と実験（2026-12-29）

基点225d2b6。決定記録末尾、roadmap AC-09/10/11、contract INV-01〜10、design-001 P-01/03/05、design-002の状態表とN-07に対応。P-01/05の公開形式は未決。CLIを内部で検証する今回の指示とロードマップに矛盾なし。旧macOS試験はそのまま保管。

## ML-05

[元の再現](audit-m3b-linux.md) V6では親SIGKILLで終了済みコンテナとattachが残った。変更後は tests/linux/guardian.py の実行ごとの独立セッションがcreateとstart -aを所有する。親boundary.pyはランダム128 bit名・ラベルのほか、完全ID、イメージ、権限・資源設定等を起動前に検証してから開始を通知する。出力はソケット経由で従来の予算内で読む。親との専用パイプのEOFで所有者が回収へ進む。開始許可待ちは12秒、開始後の状態要求待ちは試験期限+1秒、状態返却後は12秒まで。Linux内timeout 30秒とkill猶予1秒も存置。Docker制御コマンド毎に別途タイムアウトがあり、後始末の所要時間は解析期限に含まない。

回収はラベルで照会した単一完全IDとcreate結果・名前・イメージ・ラベルの一致が必要。該当IDだけを削除し消失を確認、attachも回収。親は所有者の正常終了確認まで成功を返さない。親消失時は応答なし。ID不明の作成失敗、管理系障害、所有者自身の強制終了、ホスト停止、信頼対象からの妨害は保証外。常駐・次回の一括削除なし。実行中の一時領域はコンテナtmpfs、run.pyでのケース照合はメモリ内。事前ビルドキャッシュ、ビルドと回帰専用の一時ツリーはsolveの回収対象外。

work/m1env/bin/python -u tests/linux/recovery.py の単独試験では専用Boundaryの別セッション子孫を確認してから一方の監督だけをSIGKILL。第三プロセスで約0.253秒後にattach・所有者PIDとコンテナの消失を確認。もう一方のコンテナは実行中で自分の期限で正常回収。外部IDを返す負例は削除前拒否。専用試験は実ワーカーと同じ監視経路を使う。

## CLI候補（未公開）

tests/linux/candidate.py は単一UTF-8 JSONの入出力関数。contracts()でDraft 2020-12の要求・応答を生成、正本をローカル参照。コマンドとしてインストールしない。schemaのtargetはrequest/response/data。capabilitiesのprofilesだけが許可される。commandsは既知固定入力の一覧であり、pathはbinary-tree.alsとunsat.alsという論理名のみ。ファイルパスとして解決しない。固定原文とSHA256、0起点indexで選択。solveはrun.executeを介しM3bと同じLinuxWorker、M3a列挙、XML・正本・意味照合を再利用。M3bの2件到達後に終端通知を失った場合もN件目は未確定とし、異常時N未満の規則を守る。

候補はapiVersion 1。試験入力4096 bytes、ワーカー実行10000 ms、IPCと応答各4194304 bytes、件数は各プロファイル明示必須。既定値なし。JSON Schemaに加えて整数の字句型、対応組合せ、要求との対応、件数、探索事実、終了値を検査。応答はstdout一文書、診断はstderr固定文、正常0、構造化失敗2、配送不能3。終了値矛盾・欠落・断片は採用不可。固定の試験予算は製品値ではない。公開時の入力元・パス規則、予算範囲と計時区間、バージョン・エラー・診断の公開形式は松田判断待ち。MCPと任意入力は対象外。

tests/linux/contract_test.py は別プロセスの標準入出力・終了値（自己記述、未認定環境、壊れた入力）、バイナリストリームでの同一関数と実Linux解析（全4プロファイル）、通信・契約・異常状態の注入を区別する。公開用CLIそのものの試験ではない。

## 再現

[m3b-linux.md](m3b-linux.md)の環境・固定依存を継続。python3 project/trial.py でコンパイル、実行物照合、隔離、回収、M2・M3a・M3b、候補試験を実行。別途 make test-evidence、make test-tmux-guard、make test-schema PYTHON=work/m1env/bin/python。監査は別ファイル。

一括試験でイメージ420bd2c2…、114ファイル照合、SIGKILL回収0.249秒、並行実行保護、M2 XML/意味、M3a、M3b障害経路すべてPASS。AC-10候補ではrun 15、check 22、件数到達2、UNSAT 0と入力・配送負例がPASS。証拠9・通信6・Schema正4負9 PASS。一括試験後に所有者の終了値2および2件受信後の終了137の注入を追加。
