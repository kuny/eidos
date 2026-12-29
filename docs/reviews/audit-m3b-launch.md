# MB-05 再検証 — launchのバンドル内封入

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 f41fa6b

- 依頼: Codex（agent-mcp、id SQMOIMNIE2RCDTN4UGERM4PXET）。範囲はMB-05のみ。
- 対象（未コミット）: `tests/m3b/build.sh`（launchを `Probe.app/Contents/Resources` に置いてから署名）、`launch.c`（exec先を `../MacOS/Probe` に変更）、`supervisor.py`（バンドル内のlaunchとProbeについて、パスの解決先を確認）、`check.py`（署名後の置き換えを拒否する負例）、`m3b.md` の末尾。
- 対象・期待値は変更していない。検証はスクラッチ領域のコピーで行った。

## 検証

| # | 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `test-tmux-guard`、src・project・既存の試験・保護対象の差分 | PASS 9 / 6、差分なし |
| V2 | コピーで build.sh → `codesign -d -vvv`、CodeResources | `Sealed Resources ... files=1`。CodeResourcesに `Resources/launch` が収録されている |
| V3 | check.py | `PASS modified launcher refused`、`PASS pre-exec NPROC / sandbox probe fork refused`、`PASS 19 fault/replay scenarios` |
| V4 | 監査担当の負例（バンドルを一時コピーして実施） | 改変しないコピーは成功。**launchをsandboxのない独自のエコーに置き換え → verified_probe=None、ISOLATION_UNAVAILABLE**。シンボリックリンクに置き換え → None。Resourcesに余分なファイルを追加 → None |
| V5 | launchを置き換えた後に、同じentitlementでad hoc再署名 | verified_probe=OK、成功として採用（**MB-03の既知の範囲**） |

## 判定

- **MB-05: 解消（署名後の置き換えの範囲）。** 実行されるlaunchがバンドルの封印の対象になり、署名後の差し替え（ファイル・シンボリックリンク・追加ファイル）は起動前に拒否される。audit-m3b-revisionのV4（未検証のlaunchが成功として採用された問題）は再現しない。
- **残る: MB-03（ad hoc再署名・TOCTOU）は未解決**（V5で、再署名すれば通ることを確認）。m3b.mdの記述（本番の信頼根は主張しない）と一致する。
- メモリ上限のFAIL、AC-09/AC-11のINCONCLUSIVE、解析の拒否、M3cに進めないこと、方式の判断が松田さん待ちであることは変わらない。
