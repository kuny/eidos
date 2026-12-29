# M4a ローカルCLIとCodex利用実験（2026-12-29）

基点389055f。eidos と tests/linux/local_cli.py はmacOSのリポジトリ内から1要求を処理する。M3c候補（tests/linux/candidate.py）を再利用し、要求・選択・予算の検査完了後にだけLinux側の準備を行う。解析用stdout/stderrとは別に応答専用の記述子を確保。Dockerやビルドのログ、絶対パスは返さない。CLI引数は拒否し、要求の値をDockerオプションやホストのパスに変換しない。CA-02はrun.identityで再照合し、IDだけ違う再送をcontract_test.pyで拒否。CA-01は引継ぎ、CA-03はREADMEに明記。正本と過去の研究記録は変更なし。

## 失敗と復旧

README例の実solveは16.239秒でcase_limit 2。続くCodex利用実験の初回は最初のsolveが3.532秒で終了2、再実行も4.035秒でISOLATION_UNAVAILABLE。どちらもテストの合格数には含めなかった。専用の内部切り分けでDocker buildのJDKアーカイブ書込み時にResourceExhausted、no space left on deviceを確認。当時docker system dfはイメージ37.76GB、ビルドキャッシュ17.19GB。個々の失敗の原因をこの観測だけで断定できない。

既存資源の削除・設定変更は行わず、boundary.pyで独立再現済みの[M3b実行イメージ](m3b-linux.md)がローカルに存在する場合だけ完全SHA256 IDで利用する。なければ従来の限定コンテキストでビルドする。どちらもベース層、JDK、ローカルの固定マニフェスト、コンテナ内114ファイルと隔離試験を毎回照合し、未認定イメージは解析に使わない。保存済みの解は使用しない。固定IDがない環境では引き続きビルド容量と時間が必要。新規マシンの初期構築は今回未検証。

## Python利用実験

README、capabilities、schemaの全3対象、commandsから呼出条件を取得。再現は準備済み環境のルートで以下を実行する。

```sh
work/m1env/bin/python experiments/m4a/codex/use.py
```

[対象](../../experiments/m4a/codex/tree.py)は根から到達可能な異なるノードの数と左の子がないノード集合を返す。[利用者コード](../../experiments/m4a/codex/use.py)はEidos実装をimportせず、実CLIを毎回呼ぶ。ケースごとにアトム表からオブジェクトを一度だけ作り、左右の参照を解決する。期待値はモデルの全点到達制約に基づくアトム数と、全IDからleftの第1列集合を引いた差集合。checkは反例の証人が差集合に入ることも確認する。証人を違反者の全集合とはみなさない。

| 操作 | 経過秒 | 結果 |
|---|---:|---|
| capabilities / schema各種 / commands | 0.109〜0.114 | 正常、3つのSchemaを取得 |
| 許可外相対パス | 0.114 | 終了2 ACCESS_DENIED |
| run | 11.717 | exhausted、instance 15件、正実装失敗0、誤実装失敗8 |
| run上限2 | 12.756 | case_limit、partialData 2件を完全結果の集計から除外 |
| check | 13.618 | exhausted、counterexample 22件、正実装失敗0、誤実装失敗8 |

正実装の全37件通過と誤実装の16件失敗を個別に観測。左右が同じ子を指すと再帰版は共有分を二重計上し、3点を7点と数えた例がある。37は解の件数で、形状の種類数ではない。各応答に欠落、途中切断、終了値矛盾、配送不能を注入して拒否を確認。異常応答のpartialDataは利用者側で採用しない。

## 道具としての観察

CLIの呼出しに人間の補足説明は不要だった。実装担当者による試行であり初見の理解度はClaude側の別実験も参照する。既に依存・Docker・通信が準備された環境での実験であり、実行権限の審査と初期設定は別途必要。要求Schemaだけではpath・index・上限の組合せを決められずcapabilitiesのprofilesも必要。全点到達性や左右の共有可否はJSONの型からは導けず、元モデルの意味を参照した。単発テスト生成には使えるが、1ケースごとの呼出しは起動費用が大きい。自己記述にモデルの参照先と失敗時の確認項目があると扱いやすい。正式なAPI、キャッシュ方針の一般化、設定上限の変更、MCPは提案範囲外。

## 回帰

既存コンパイル物を使い work/m1env/bin/python -u tests/linux/run.py がPASS。実行物114件照合、ML-05回収0.256秒・並行保護、M2 XML/意味、M3a、M3b障害試験とAC-10全プロファイル、CA-02の重複変異を含む。make test-evidence 9件、make test-tmux-guard 6件、make test-schema PYTHON=work/m1env/bin/python 正4負9、git diff --check PASS。引数を付けたCLIは終了3、追加Docker設定を含む不正要求は終了2で拒否。

## 独立利用と監査への対応

[Claude CodeのNode実験](m4a-claude.md)は正実装と誤実装3種を区別し、2種はcheckでのみ検出した。モデル内容とraw・lookaheadの理解に関する指摘を受け、READMEに原文リンクと説明を追加した。

[初回監査](audit-m4a.md)のM4-01を再現。stderrが閉じるとdupが2番を再利用し、応答が失われても終了0になっていた。local_cli.pyで複製前に標準記述子と方向を検査し、配送不能は終了3。contract_test.pyでstdin、stdout、stderrそれぞれを閉じてcapabilities、不正JSON、正しいsolveを起動し、全9件で終了3かつ両出力空を確認した。

M4-02はstdinのEOFと呼出側期限が必要。M4-03は固定イメージとマニフェストを対で扱うこと。将来ワーカーを正当に変更する場合も、M3B_WORKERが存在して旧内容のままなら照合失敗で停止するため、マニフェストと再利用対象IDを同時に再検証・更新する。M4-04はリポジトリ直下の実ファイルからの起動のみを対象とし、シンボリックリンク起動は非対応。これらは後続課題とする。
