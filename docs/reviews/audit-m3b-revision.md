# M3b 中間差分の再検証 — MB-01 / MB-02

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 f41fa6b

## 対象と前提

- 依頼: Codex（agent-mcp、id 5HSUS66BQJCK73ASTSM3CB7Y6S）。範囲はMB-01/MB-02のみ。メモリ上限のFAIL、解析の拒否、方式の判断待ちは維持される前提。
- 対象（未コミット）: `docs/reviews/m3b.md` の「audit-m3b 後の差分」節、`tests/m3b/launch.c`（新規）、`build.sh`（launchのビルドを追加）、`probe.c`（自己制限を削除し、継承したNPROCとloopback bindの拒否を確認）、`supervisor.py`（起動先をlaunchへ変更、未検証時の上限をWORKER_FAILEDに）、`check.py`（childモードの試験、375バイトの期待値）。
- 対象・期待値は変更していない。ビルドと負例はスクラッチ領域のコピーで行った（負例用に、コピーのprobe.cとlaunch.cにだけ `spawn` モードを追加）。新規作成は本ファイルのみ。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard`。src、project、既存の試験、保護対象について `git diff --exit-code f41fa6b` | PASS 9 / 6、差分なし |
| V2 | コピーで build.sh → check.py | `PASS pre-exec NPROC / sandbox probe fork refused`、`PASS 19 fault/replay scenarios`。`ok 375 → unknown/error/WORKER_FAILED`、両データなし。`ok 419 → sat/output_limit` でpartialDataあり |
| V3 | 別の生成経路（独自の `spawn` モード、`posix_spawn("/usr/bin/true")`） | sandboxのプローブを直接起動すると **0（成功）**、launch経由では **35（EAGAIN）**。launch経由の `child` は fork=35 |
| V4 | **`work/m3b/launch` を、署名もsandboxもない独自のエコープログラム（受け取った1行と `case_limit` を返す）に置き換えた** | `verified_probe()` は置き換えたlaunchのパスを返し、`supervise_fault("ok")` は **sat/case_limit、partialDataあり** で成功として採用した |
| V5 | `work/m3b/launch` をシンボリックリンクにする | `verified_probe()` は None（拒否） |

## 判定

| 指摘 | 判定 | 根拠 |
|---|---|---|
| MB-01 状態表にない unknown/output_limit | **解消** | 未検証のまま上限を超えた場合は unknown/error/WORKER_FAILED で、両データなし。SATを確認した後だけ output_limit になり、状態表（output_limitはsat限定）と整合する（V2）。外部へどう表示するかはM3cの判断事項として残る |
| MB-02 子孫の封じ込めの自己制限依存 | **起動順の点は解消。総合は INCONCLUSIVE のまま** | 親が起動する固定のlaunchが、exec前にNPROC/COREのsoft/hardを0に下げ、自己制限しないchildモードでもforkはEAGAINになる（V2）。`posix_spawn` も同様に拒否された（V3）。ただし、その起動経路そのものの完全性は検証されていない（MB-05）。JVMでの動作と親の突然死後の回収は未実証（m3b.mdのとおり） |

## 新しい指摘

### MB-05 Medium — 署名を検証するのはProbe.appだが、実際に実行するのは未検証の `launch`

- 場所: `supervisor.py` の `verified_probe()`。Probe.appの署名とentitlementを検証した後、`app.parent/"launch"` がシンボリックリンクでないことだけを確かめて、それを返す。
- 再現: V4。署名もsandboxもない別のプログラムに置き換えても、監督はそれを起動し、その出力を `sat/case_limit` の成功として採用した。試験のデータは親が送った固定データのエコーなので、データ自体は捏造されていない。しかし「署名済み・sandbox内のワーカーが返した」という前提が成り立たないまま、成功が記録される。
- 影響: m3b.mdの「署名確認に失敗すれば試験プロセスは起動しない」は、実行されるバイナリについては成り立たなくなった。MB-02の封じ込め（exec前のNPROC）も、このlaunchが正しいことに依存している。プローブ側は継承したNPROCを確認するが（faultsで0でなければ70）、プローブを経由しない置き換えには効かない。
- 留意: 信頼する開発用ツリーの前提（MB-03）の範囲内の問題で、解析は引き続き拒否されているため、現在の実害はない。ただし、隔離の成立を判断する前に必ず塞ぐべき。
- 修正案: launchも署名して検証する（期待する識別子やハッシュに固定）か、launchの機能を検証済みのバンドル内に含める。置き換えたlaunchを拒否する負例（V4）を check.py に加える。exec先がProbe.appの検証済みバイナリであることの確認方法も、MB-03（TOCTOU）とあわせて設計する。

## 結論

- **MB-01は解消、MB-02は起動順の点で改善**（fork・posix_spawnとも、親が起動するlaunch経由ではEAGAIN）。
- **新しいMedium（MB-05）**: 検証の対象と実行の対象がずれており、置き換えたlaunchの出力が成功として採用される。
- メモリ上限のFAIL、AC-09/AC-11のINCONCLUSIVE、解析の拒否、M3cに進めないことは変わらない。方式の判断は松田さん。
