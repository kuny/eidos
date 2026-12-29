# M3b 中間差分の独立監査 — 隔離の成立性と監督

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 f41fa6b（M3a完了承認済み）

## 対象と前提

- 依頼: Codex（agent-mcp、id CXR4RGSAZP5BEUL6HYHOQFR324）。**M3bは未完了**。解析は常に拒否する。代替方式は松田さんの判断待ち。
- 対象（未コミット）: `docs/decisions.md` の「M3a完了承認とM3b移行」節、`docs/reviews/m3b.md`、`tests/m3b/`（build.sh、probe.c、probe.py、supervisor.py、check.py、Info.plist、entitlements.plist）。
- Scala本体、既存の試験、ビルドは f41fa6b から変更なし（V1）。M3aの回帰は再実行していない（コードが不変のため。Codexの報告ではPASS）。
- 対象・期待値は変更していない。ビルド・署名・プローブ・独自の負例は、スクラッチ領域のコピーで行った。独自の負例のためのモード追加も、コピーのprobe.cとsupervisor.pyにだけ行った。新規作成は本ファイルのみ。
- 依頼の指示どおり、**隔離が実証できていないことをPASSにはしない**。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`。src、project、build.sbt、既存の試験、保護対象について `git diff --exit-code f41fa6b` | PASS 9 / 6 / 13、差分なし |
| V2 | コピーで `sh tests/m3b/build.sh`（ad hoc署名、app-sandbox entitlementのみ）→ `python3 tests/m3b/probe.py` | m3b.mdの実測を**再現**。RLIMIT_ASはsoftを4096〜32 MiBにしても、soft/hardをそろえても、対照・sandboxの両方で**EINVAL(22)**。getrlimitは無制限のまま。RSSは約52 MB（制限なし）。access試験は対照で0、sandboxで全てEPERM(1)。bind/connectもEPERM。fork/setsidはsandboxでも成功し、NPROC=0ではEAGAIN(35)。一時領域は削除された |
| V3 | コピーで `tests/m3b/check.py` | **19件すべてPASS**。各行の結果は m3b.md と check.py の期待に一致 |
| V4 | 監督への独自の負例（コピーで実施） | 下表 |
| V5 | 情報: 素のmacOSプロセスで RLIMIT_DATA を32 MiBに設定 | EINVAL(22)。48 MiBのmallocとmmapは成功。**単純な代替にもならない**（採用の提案ではない） |

独自の負例 V4:

| 注入 | 結果 | 評価 |
|---|---|---|
| 署名後に実行ファイルを1バイト改変 | `verified_probe()` が None、ISOLATION_UNAVAILABLE | 期待どおり（起動しない） |
| entitlementに network.client を追加して再署名 | None | 期待どおり（app-sandboxだけの完全一致） |
| `work/m3b` をシンボリックリンクにする | None | 期待どおり |
| M3aの固定データ（partialData.json）を1文字改変 | INVALID_FIXTURE、データなし | 期待どおり |
| `case_limit` の後に余分な1行 | sat/error/INVALID_RESPONSE、partialDataなし | 安全側（全破棄） |
| budget=True、seconds=0、未知のmode | ISOLATION_UNAVAILABLE（起動しない） | 期待どおり |
| **ワーカーが自分でNPROCを制限せずに、stdioを閉じた孫を `setsid` で生成して終了0** | 監督は INVALID_RESPONSE で終了し、一時領域は削除される。しかし **sandboxの孫はワーカーの終了後も生存**（約3秒後に自分で終了）。監督はこれを検知しない | **子孫の封じ込めは未成立**（MB-02） |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| 解析の拒否（F-06、決定「隔離不成立なら拒否・フォールバック禁止」） | **PASS** | `analyze()` は常にISOLATION_UNAVAILABLEで、`Popen` を呼ばない（check.pyのパッチ試験）。切り替える経路はない。署名・entitlement・パスの検査に失敗すれば試験子も起動しない（V4） |
| MA-01 プロセス全体のメモリ強制上限 | **FAIL（実測）** | V2で再現。RLIMIT_AS/RSSは設定自体が失敗。RLIMIT_DATAも同様（V5） |
| AC-11（隔離） | **INCONCLUSIVE** | 固定パス4種・書込・loopbackのEPERMは再現。JDK/JARの読取境界、他の通信、競合、コンテナ内の永続データは未実証。sandbox内でJDKとAlloy JARをどう読ませるかの実現性も未検証 |
| AC-09（監督・異常終了・部分結果） | **限定的にPASS（固定の試験子）／全体はINCONCLUSIVE** | 19件の状態の対応、直接の子の回収、一時領域の削除を再現（V3）。子孫の停止は未成立（MB-02）。OOMは終了値75の注入で、実際のメモリ枯渇ではない |
| L-02（診断の秘匿） | 試験の範囲でPASS | 秘密の環境変数とfd 42の非継承、stderrの破棄、不正フレームの内容を結果に含めないこと。JVMの異常ログ・OSの診断は未確認 |
| INV-09 / INV-10 | PASS（注入の範囲）。MB-01あり | 検証済みのフレームがなければunknown。正常終端やUNSATを受け付ける経路はない。途中の破損・重複・後続行で全破棄 |
| 実測と注入の区別 | PASS | m3b.mdとコードの両方で明示（OOM=75、フレームは固定データのエコー、上限の数値は試験値） |
| MA-02（致命的障害の監督） | INCONCLUSIVE | 終了値による分類は試験子だけ。JVMの実際の異常終了は未試験 |

**総合: M3bは未完了で、隔離は実証されていない（INCONCLUSIVE／メモリ上限はFAIL）。拒否が維持されているので、誤った採用や無隔離での実行は起きていない。M3cへの移行は不可。**

## 指摘

### MB-01 Medium — `unknown/output_limit` が承認済みの状態表にない組み合わせ

- 再現: V3の `ok 375`（予算がフレームより小さい）は `search=unknown, completion=output_limit, error=OUTPUT_LIMIT`。design-002の表とstates.py（M1）では、output_limitはserialize段階で `sat` に限っている。
- 影響: SATを確認する前に出力の上限に達した場合を、既存の状態表では表現できない。M3cの応答スキーマでどちらを採るか（例: unknownとerror、またはoutput_limitでunknownを許す）を決める必要がある。現状は試験コード内だけで、データの捏造はない。
- 修正案: 状態表を更新する提案を出し、松田さんが決める。M3cの受け入れ条件に含める。

### MB-02 Medium — 子孫の封じ込めをワーカー自身の自己制限に頼っている

- 再現: V4の最後の行。試験子は `faults()` の中で自分に `RLIMIT_NPROC=0` を設定しているから孫を作れないだけで、親（監督）は起動前に制限を課していない。設定しないワーカーは、sandboxの中でも `setsid` した孫を残せ、監督はそれを検知しない。
- 影響: 実際のJVMワーカーで同じ前提は成り立たない。m3b.mdは「全子孫不在はINCONCLUSIVE」としており、記述は正確。ただし、事実上の制約が「親による強制ではない」ことを明記すべき。
- 修正案: 方式を判断する際に、親が起動前に課す制限（posix_spawnの属性やlaunchdのジョブ管理など）か、子孫を数えて確実に停止する仕組みを要件とする。孫が生き残るこの負例を受け入れ試験に加える。

### MB-03 Low — 検証と実行の間の差し替え（TOCTOU）、ad hoc署名

- `verified_probe()` で検証してから `Popen` で実行するまでに、ファイルを差し替えられる余地がある。ad hoc署名は同じユーザーなら誰でも作れる。m3b.mdは「信頼する開発用ツリーが前提で、敵対的な交換への対策ではない」と明記しており、現段階では許容範囲。外部入力を受け付ける前に再検討すること。

### MB-04 Low — `kill` は直接の子だけ。`killpg` は使っていない

- `start_new_session=True` で新しいセッションにしているが、停止は `p.kill()` だけ。m3b.mdの「killpgがEPERMとなった試行がある」という記述どおり、群での停止は主張していない。MB-02と合わせて方式を判断すること。

## 人間（松田さん）に決めてほしい事項

1. **プロセス全体のメモリ強制上限の方式**: RLIMIT_AS/RSS/DATA はこのmacOSでいずれも成立しない（V2、V5）。別の方式（例: 仮想マシン・コンテナ、launchdのリソース制限、JVMヒープと外部監視の組み合わせ等）を検討するか、メモリ上限なしでの扱い・対象OSの見直しを含めて判断が必要。監査担当はどれも検証しておらず、推奨しない。
2. MB-01の状態表の扱い。
3. MB-02の子孫封じ込めの要件。

## 残る未検証事項

JDK/JARのsandbox内での読取と起動、署名済みJVMでの動作、実際のメモリ枯渇、親の突然死後の回収、別セッションの子孫、競合。これらはすべてINCONCLUSIVEのまま。
