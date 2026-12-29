# M3b Linux 隔離方式の独立監査

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 5630c48

## 対象と前提

- 依頼: Codex（agent-mcp、id 2G5MBQOYWZ6S3QFSOXDUD3JOV6）。決定「M3b 継続・Linux隔離方式への変更」（docs/decisions.md末尾、未コミット）に基づく。この決定節は松田さんのコミットで確認できるまで、Codex経由の情報として扱う。
- 対象（未コミット）: `docs/reviews/m3b-linux.md`、`tests/linux/`（boundary.py、run.py、Boundary.java、runtime.sha256）、`src/test/scala/eidos/LinuxWorker.scala`、`Adapter.scala`・`Smoke.scala` のOS条件（Mac OS X → Linux）、`project/trial.py`（ネイティブはコンパイルのみ）。
- 対象・期待値は変更していない。全試験はスクラッチ領域の複製（追跡・未追跡ファイル、work/m2の複製、同じjdk.tar.gz、scratch venv）で実施した。macOSでのネイティブ解析は行っていない。Docker上に作ったものは、自分のコンテナ1件（V6）を削除し、`eidos.trial` ラベルの残留は0。イメージとビルドキャッシュは残る（m3b-linux.mdの記載どおり）。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard`。spec、eidos_note、experiments、src/main、既存の試験、tests/m3b、保護対象について5630c48との差分 | PASS 9 / 6、差分なし |
| V2 | 複製で `python3 project/trial.py`（1分17秒） | **全件PASS、Codexのfull.logと一致**。ワーカーのmanifest 92897ccf…、イメージID **sha256:420bd2c2…（Codexと同一。別パスからのビルドでも再現）**。境界試験: 実OOMKilled 137、CPU 50%で抑制15回、PID上限、出力1023/1024/1025、crash 73、access。回帰: m2_xml、m2_semantics、m3a PASS。実ワーカー15モード: run 15件・check 22件で終端など、表と一致（busyの件数だけ可変で、今回は1件） |
| V3 | 子孫の掃除: `--pid=host` の読取専用コンテナからVMの全プロセスを走査し、`/bin/sleep 15` を数えた | 試験前0 → **family試験中9**（別セッションの孫）→ **試験後0**。PID名前空間の終了で、別セッションの子孫まで回収されることを外側から確認 |
| V4 | 受信検証への改変注入（run.pyの `receive` を直接呼ぶ） | 本物の出力: sat/exhausted 15件。**2件目を1件目の複製（連番だけ2）に差し替え → sat/exhausted、data 15件で受理**。**2件で打ち切り、end を `sat exhausted 2` にする → sat/exhausted、data 2件で受理**。同じ打ち切りを異常終了73にすると → sat/error/WORKER_FAILED、partialData 2件 |
| V5 | コンテナ読戻しの改変（`inspect` をパッチし、コンテナは作るが起動前に拒否されるかを見る） | PidsLimit 4096、seccomp=unconfined → 拒否。**Ulimitsを空にする、nofileを1048576に上げる → 受理（起動した）** |
| V6 | 親の突然死: stall試験の実行中に親Pythonを SIGKILL | `docker start -a` は孤児として残り、コンテナは最後まで実行（約18秒）。**終了後もコンテナ（Exited 0）が削除されずに残った**。上限は外側のtimeout 30秒。監査担当が自分の分を手作業で削除 |
| V7 | 状態表との照合（experiments/m1/states.pyの `accepts`、M1で承認済み） | 下記ML-01、ML-04 |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| 解析をネイティブで行わない／フォールバックなし | PASS | AdapterとSmokeはLinux以外を拒否する。trial.pyのネイティブ処理はコンパイルのみ。資格のないイメージ、改変した読戻し、ベースやJDKのハッシュ不一致はいずれも拒否 |
| MA-01 メモリの強制上限 | **PASS（試験の範囲）** | cgroup v2のmemory.max 96/128 MiB、swapなし。ヒープ外の確保で実際にOOMKilledされる（V2） |
| AC-11（隔離） | **PASS（試験の範囲）／残る点はINCONCLUSIVE** | ファイル、ネットワーク、権限、CPU、PID、出力、秘匿を、実ワーカーと同じイメージで再現（V2）。子孫は外から確認（V3）。ホスト全体の資源、Docker管理系への信頼、Ulimitsの読戻し（ML-03）、親の突然死（ML-05）は残る |
| AC-09（監督・異常終了・部分結果） | **条件付きPASS** | 実際のOOM、期限、異常終了、出力上限、破断、契約違反の扱いを再現。ただしML-01（状態表違反）とML-02（重複と終端を検査しない）がある |
| MB-02 子孫 | **解消** | 親が付与するpids-limitとPID名前空間で、別セッションの子孫も含めて回収（V3） |
| MB-03 由来とTOCTOU | **改善（信頼の前提付き）** | ベースとJDKのハッシュ、/app 114ファイルのイメージ内照合、内容アドレス（イメージID）での起動。Docker daemon、VM、ビルド環境を信頼する前提はm3b-linux.mdに明記されている |
| MB-04 群での停止 | **解消** | コンテナの停止と、Pid 0・exitedの確認 |
| 実測と注入の区別 | PASS | OOM・期限・子孫は実測。halt、stall、broken、invalid、secretは注入として明記されている。busyの期限は監督側で短縮しており、記載どおり |
| L-02 秘匿 | PASS（試験の範囲） | 環境のcanaryがコンテナに届かず、stderrとDockerログを保存しない。結果にsentinelが含まれない |

## 指摘

### ML-01 Medium — `afterUnsat` の unsat/error/WORKER_FAILED が承認済みの状態表に反する

- 根拠: `experiments/m1/states.py` 69〜70行は `WORKER_FAILED`（および `SOLVER_ERROR`）を `s != 'unsat'` に限る。UNSATの後の失敗で許されているのは、TIMEOUT（validate/serialize段階）とCONTRACT_VIOLATIONだけ。run.pyは `need(result.search=="unsat" and result.error=="WORKER_FAILED")` を期待値としており、m3b-linux.mdも「unsat/error」と記載している。
- 修正案: 状態表に沿った表現（例: 既存の許可された組み合わせへ写す）にするか、状態表を改定する提案を出して松田さんが決める。macOS版のMB-01と同じ種類の問題。

### ML-02 Medium — 親が重複したケースと終端の妥当性を検査しない

- 再現: V4。1件目と同じ解を2件目として送っても、exhaustedのdataとして受理される。2件で打ち切って `exhausted 2` と書いても、完全なdataとして受理される。run.pyの判定は `n>1` だけで、M3aで既知の件数（run 15、check 22）を固定していない。
- 影響: 決定には「親は由来と完全性を確認できるケースだけを採用する」とあるが、件数の網羅と重複がないことはワーカーの申告に全面的に依存している。m3b-linux.mdの「信頼済み固定ワーカーが探索事実の根拠」とは整合するが、重複は親が安価に検出できる。
- 修正案: 正規化した解の重複を拒否する。固定の試験では、件数（15/22）と回帰の正解ファイルとの一致を必須にする。

### ML-03 Low — `verify()` がUlimits（core、nofile）を読み戻して検査しない

- 再現: V5。読戻しのUlimitsを空にしても、nofileを1048576にしても起動する。`docker create` には `--ulimit core=0:0 nofile=128:128` を指定しているので、実害は読戻し検査の漏れに限られる。
- 修正案: `HostConfig.Ulimits` の完全一致を検査に加える。

### ML-04 Low — `MEMORY_LIMIT` が承認済みのエラーコードにない

- states.pyのコード一覧に存在しない（macOS版のINVALID_RESPONSE／MEMORY_FAILUREと同じ扱い）。外部にどう表示するかはM3cの判断事項として記録すべき。

### ML-05 Low（既知の未実証事項の実測）— 親が突然死すると、コンテナと `docker start -a` が残る

- 再現: V6。外側のtimeout 30秒で実行時間に上限はあるが、終了したコンテナは削除されない。次回の起動時に `eidos.trial` ラベルの残骸を掃除する処理もない。m3b-linux.mdは「親突然死時の回収は未実証」と記載しており、虚偽ではない。
- 修正案: 起動時にラベル付きの残骸を回収する。必要なら `--rm` を使うか、別の監視プロセスを置く。

### 付記

- `tests/linux/__pycache__/*.pyc` が作業ツリーにある（生成物。コミット対象外にすべき）。

## 結論

- Linux方式で、メモリ・CPU・子孫・ファイル・通信・出力・回収を、**試験の範囲で実測により確認した**。macOS方式で未成立だったMA-01、MB-02、MB-04は解消。
- **M3bの完了判定: 条件付き。** Medium 2件（ML-01 状態表違反、ML-02 重複と終端の未検査）の修正と再検証を推奨する。ML-03〜05は修正するか、既知の制約として記録してほしい。
- 残るINCONCLUSIVE: 親の突然死後の回収、Docker daemon・VM・ビルド環境への信頼、ホスト全体の資源。
- M3b完了の承認とM3cの開始は、松田さんの判断事項。
