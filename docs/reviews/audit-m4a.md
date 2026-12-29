# M4a 独立監査 — ローカルCLI

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 389055f

## 対象と前提

- 依頼: Codex（agent-mcp、id I7MLTK2IWBSUCYDKOONIEC43GI）。決定「M3c完了承認とM4a移行」（docs/decisions.md末尾、未コミット）に基づく。この決定節は、松田さんのコミットで確認できるまでCodex経由の情報として扱う。
- 対象（未コミット）: README.md、docs/decisions.md末尾、docs/reviews/m4a.md、`eidos`、tests/linux/のlocal_cli.py・boundary.py・candidate.py・contract_test.py、experiments/m4a/codex/。監査担当自身の利用実験（m4a-claude.md、experiments/m4a/claude/）は対象外。M3cの全面的な再監査はしていない。
- 対象・期待値は変更していない。改変を伴う負例は、すべてスクラッチ複製（lx4）で行った。macOSでのネイティブ解析はしておらず、Docker資源の削除もしていない。試験後の `eidos.trial` の残留は0。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`。src、project、spec、run.py・guardian.py・recovery.py、Boundary.java、runtime.sha256について389055fとの差分 | PASS 9 / 6 / 13、差分なし |
| V2 | 実際のCLI。利用実験（m4a-claude.md）で4つのプロファイルの実solve、切断、期限切れ、不正な要求 | 期待どおり（m4a-claude.mdの表）。SIGKILLで切断しても残留なし |
| V3 | **3つのsolve（run 64、check、limited 2）を同時に実行** | 14秒で全件正常（15 / 22 / 2件）。runのdataは、逐次実行の結果とバイト単位で一致。残留なし |
| V4 | 複製でDocker CLIのパスを存在しないものにする | 終了2、unknown/error/ISOLATION_UNAVAILABLE。stderrは固定文だけ |
| V5 | 複製でruntime.sha256の1行を改変する／コンパイル済みクラスに1バイト追加する | どちらも終了2、ISOLATION_UNAVAILABLE（M3bイメージを再利用する経路でも、実行物の照合で拒否される） |
| V6 | CA-02: 実際のrun 64応答で、ケースを複製し、ID・タプルの順序・アトムの順序だけを変える | すべて `candidate.check` が拒否。本物は受理 |
| V7 | CLIの記述子と入力の負例 | 引数あり → 終了3。**stdoutを閉じる → トレースバックを出して終了1**。**stderrを閉じる → 下記M4-01**。stdinを閉じない → 終了せず待ち続ける（外側のtimeout 20秒で124）。別ディレクトリからシンボリックリンクで起動 → work/m1envが見つからず終了1 |
| V8 | experiments/m4a/codex/use.py を読んで確認（実行はCodexの報告に依拠） | 終了値・行末・重複キー・audit・件数・stdoutの欠落と途中切断を拒否する判定は妥当。partialDataを合否に使っていない。根が1つであることなどのオラクルは、CLIから見えないモデルの意味に依存しており、m4a.mdにその旨が記載されている |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| 隔離（Linux必須、ネイティブなし） | PASS | Dockerがない、改変した実行物、資格のないイメージ → すべて拒否（V4、V5）。イメージの再利用は完全なIDだけで、マニフェスト・層・隔離の照合は毎回行う |
| CA-02 | **解消** | V6、contract_test |
| CA-03 | 解消 | READMEに計時区間と、回収待ちが最大44秒であることを明記 |
| CLIの誤成功 | **不合格の条件あり（M4-01）** | 通常の利用ではV2・V3とも正しい。ただし、標準の記述子が閉じている起動では、終了0なのに応答がない |
| 実利用 | 条件付きPASS | 2つの独立した利用実験（Python、JS）で、正しい実装は通過し、誤った実装は検出された。モデル本文が見えない、失敗の理由が分からない、という不便はm4a.mdとm4a-claude.mdの両方で観察されている |

## 指摘

### M4-01 Medium — stderrが閉じた状態で起動すると、終了0なのにstdoutが空になる（誤成功）

- 再現（V7）: `./eidos < solve要求 2>&- > out`（実際のsolve）は**終了0、stdoutは0バイト**。capabilitiesでも同じ。不正な要求の場合は、stdoutに `Eidos trial failed` だけが出て終了2（JSONなし）。
- 原因: `local_cli.py` は `os.dup(1)` と `os.dup(2)` で応答用の記述子を作る。fd 2が閉じていると、`dup(1)` は2番を返す。その後の `os.dup2(sink,2)` で、応答用の記述子が /dev/null に差し替わる。`err` はstdoutの複製になる。stdoutを閉じた場合は `os.dup(1)` が例外になり、try節の外なのでトレースバックを出して終了1になる（エラーコードを決めている3ではない）。
- 影響: 終了値0を成功と信じる呼出し側は、応答のない成功を受け取る。READMEは「応答欠落は破棄」としているが、CLI自身が配送不能を終了3として報告できていない。
- 修正案: 起動時にfd 0〜2が開いていることを確認し、閉じていれば3で終了する。または、`fcntl(F_DUPFD, 3)` で3番以上に複製する。stdin・stdout・stderrが閉じた起動を負例として加える。

### M4-02 Low — stdinが閉じられないと無期限に待つ

- `serve` は `read(4097)` でEOFを待つ。期限がないため、呼出し側の誤りでプロセスが残り続ける。READMEには「stdinを閉じる」とあるので、記述との矛盾ではない。入力読取りに期限を設けることを推奨する。

### M4-03 Low — 固定のM3bイメージがある限り、再ビルドしない

- `build_image` は、M3B_WORKERが存在すると再ビルドしない。ワーカーのコードとruntime.sha256を正当に更新しても、古いイメージの照合で拒否され続ける（安全側の失敗）。次にコードを変更するときに混乱しないよう、条件をm4a.mdかREADMEに書いておくこと。

### M4-04 Low — `eidos` をシンボリックリンクで呼ぶと、リンク元のディレクトリで探して失敗する

- `cd "$(dirname "$0")"` がリンク先を解決しないため。終了値は1で、誤成功ではない。「リポジトリ直下で実行」という記述の範囲内。

### 情報

- CA-01（失敗の理由が区別できない）は引き継がれている。利用実験の途中で、Dockerの容量不足と時期が重なって、全solveがISOLATION_UNAVAILABLEになった時間帯がある（m4a-claude.md 4）。利用者の側からは原因が分からなかった。
- Codexの利用実験は、実行の時点でもCLIに不具合があったときも、判定を格上げしない構造になっている。unsat.alsは対象外（M4aの範囲では問題ない）。

## 結論

隔離、CA-02、CA-03、並行利用、実行物の照合は確認でき、重大な誤採用はない。**ただしCLIの誤成功（M4-01 Medium）があるため、修正と再検証を推奨する。** Low 3件は修正するか、記載として扱ってほしい。正式な公開API、任意の入力、MCPは承認外で、次工程は松田さんの判断事項。
