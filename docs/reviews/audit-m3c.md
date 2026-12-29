# M3c 独立監査 — ML-05の回収とAC-10内部候補

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 225d2b6

## 対象と前提

- 依頼: Codex（agent-mcp、id INYPWA6KVG33QQAQEVLPETD54H）。決定「M3b条件付き承認とM3c移行」（docs/decisions.md末尾、未コミット）に基づく。この決定節は、松田さんのコミットで確認できるまでCodex経由の情報として扱う。
- 対象（未コミット）: `docs/decisions.md` 末尾、`docs/reviews/m3c.md`、`tests/linux/` のboundary.py・run.py（変更）と、guardian.py・recovery.py・candidate.py・contract_test.py（新規）。
- 対象・期待値は変更していない。試験は新しいスクラッチ複製で行い、macOSでのネイティブ解析はしていない。自分の負例で残ったコンテナ1件は、その実行の固有の名前で削除した。最終的な `eidos.trial` の残留は0、attachプロセスも0。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard` / `test-schema`。src、project、spec、experiments、既存の試験、Boundary.java、runtime.sha256について225d2b6との差分 | PASS 9 / 6 / 13、差分なし |
| V2 | 複製で `python3 project/trial.py`（1分42秒）。一括試験の後にCodexが加えた注入2件（所有者の終了値2、2件目の後の137）も含む | **全件PASS**。イメージ420bd2c2…は同一。SIGKILL回収0.261秒、隣の実行は継続。M2・M3a・M3bの回帰は従来と同じ値。AC-10: run 15、limited 2、check 22、unsat 0 |
| V3 | 候補の応答スキーマの全solve分岐19種を、M1の `experiments/m1/states.py` の `accepts` で照合 | **違反0** |
| V4 | 実ワーカー（stall）で、**親をSIGKILL（実行中）** | 1秒以内にコンテナ・所有者・attachがすべて消滅 |
| V5 | **create後・start前**（verifyに30秒の待ちを差し込み）に親をSIGKILL | 1秒以内に「Created」状態のコンテナが消滅 |
| V6 | 実行中に**所有者だけをSIGKILL** | 親は `RuntimeError: cleanup not confirmed` で終わり、**成功を返さない**。コンテナは Exited(137) のまま残留（m3c.mdで「所有者自身の強制終了は保証外」と明記されているとおり）。自分の分は削除した |
| V7 | 候補への入力の負例（実行が呼ばれたら失敗するパッチ下で） | 0.0、2.0、1e4、apiVersionが数値、opなし、BOM、NaN、プロファイルにないmaxCases → INVALID_INPUT。末尾に空白のあるpath、絶対パス → ACCESS_DENIED。巨大なindex、範囲外のindex → COMMAND_NOT_FOUND。**解析は一度も起動しない** |
| V8 | 実際のlimited応答（sat/case_limit 2件）の改変を `candidate.check` で検査 | ケースIDの入れ替え、model.commandの改変、timeoutで件数=maxCases、case_limitで1件、auditのmaxCases改変、WORKER_FAILEDの段階をserializeに → **すべて拒否**。内容が同じ重複ケース → 受理（下記CA-02） |

## 判定

| 基準 | 判定 | 根拠 |
|---|---|---|
| ML-05 親の強制終了後の回収 | **解消（親の死の範囲）** | 実ワーカーで、実行中・作成直後のどちらで親を殺しても約1秒で回収される（V4、V5、recovery.py）。所有権は固有の名前・完全なID・イメージ・ラベルの一致で確認し、他人のIDは削除前に拒否する |
| 所有者の死・回収失敗 | 保証外（記載どおり）、**誤成功なし** | V6。所有者が死ぬと残骸は残るが、親は成功を返さない |
| AC-10 内部候補の契約 | **PASS（内部候補・固定入力の範囲）** | スキーマが状態表と整合し（V3）、入力の負例で解析は起動せず（V7）、応答の改変は検出される（V8）。4つのプロファイルの実解析もPASS（V2） |
| 誤成功 | なし | 終端通知を失ったN件目は確定させない（run.py）。所有者の回収失敗は例外としてISOLATION_UNAVAILABLE扱い。stdoutは1文書で、配送不能なら終了値3 |
| 隔離の失敗 | 従来どおり拒否 | 資格のないイメージ、読戻しの改変、ハッシュの不一致。M3bから変更なし |

## 指摘（いずれもLow、重大な指摘なし）

### CA-01 Low — 回収失敗・管理系の例外がISOLATION_UNAVAILABLEとして表示される

- `candidate.dispatch` は `core.execute` の例外をすべて `Result()`（unknown/error/ISOLATION_UNAVAILABLE）にする。ワーカーが正常に終わった後の回収失敗（`cleanup not confirmed`）も同じ表示になる。安全側（データなし）だが、隔離不成立と後始末の失敗を区別できない。公開する形式を決めるときに区別するかを判断してほしい。

### CA-02 Low — 応答の自己検査 `candidate.check` は重複したケースを検出しない

- V8。重複の拒否は `run.receive` で行われており（ML-02）、実際の経路での影響はない。自己検査だけで受け入れを判断する場面を作るなら、同じ検査を加えること。

### CA-03 情報 — 回収の待ち時間は期限に含まれない

- `Lease.close` は最大44秒待つ。m3c.mdに「後始末の所要時間は解析期限に含まない」とあり、記述と一致する。公開時の計時区間は松田さんの判断事項（m3c.mdの未決事項）。

## 結論

ML-05は親の強制終了の範囲で解消し、AC-10の内部候補は固定入力の範囲で契約どおり動くことを確認した。重大な指摘はない（Low 2件、情報1件）。所有者の強制終了、管理系の障害、ホストの停止は保証外として記録されている。CLIの公開、未決の形式・既定値、M4は承認されておらず、次工程は松田さんの判断事項。
