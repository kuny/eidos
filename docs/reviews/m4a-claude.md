# M4a 利用実験（Claude Code・JavaScript）

2026-12-29 / Claude Code / 基点 389055f＋M4aの作業ツリー

この記録は監査ではなく、利用者としての実験。手がかりはREADMEと `./eidos` の自己記述（capabilities、schema、commands）だけで、Eidosのソースは読んでいない。成果物は `experiments/m4a/claude/` にある。

- `tree.mjs`: 試験対象の二分木ヘルパー（JavaScript）。正しい実装1つと、意図的に誤らせた実装3つ（左右の取り違え、everyではなくsome、辺のないノードの欠落）。
- `eidos.mjs`: 呼出し側のクライアント。READMEの規則どおり、結果を complete / partial / failed / inconclusive に判定する。状態を格上げすることはない。
- `test.mjs`: 公開されている4つのプロファイルで実際のsolveを1回ずつ行い、全実装を試験する。続けて障害時の挙動と、改変した応答の判定を確かめる。
- 実行方法は `node experiments/m4a/claude/test.mjs`（Node 26.15.1、外部パッケージなし）。結果は `out/results.txt` と `out/solve-*.json`。

## 結果（最終実行、58秒）

| solve | 終了値 | 所要時間 | 判定 |
|---|---|---|---|
| binary-tree.als #0 run、maxCases 64 | 0 | 13.0 s | complete、sat/exhausted、15件 |
| #0 run、maxCases 2 | 0 | 12.3 s | partial、sat/case_limit、2件 |
| #1 check、maxCases 64 | 0 | 13.2 s | complete、sat/exhausted、22件（すべてcounterexample） |
| unsat.als #0、maxCases 1 | 0 | 11.6 s | complete、unsat/exhausted、0件 |

| 実装 | 判定 |
|---|---|
| correct | PASS。ただしmaxCases 2のプロファイルは部分データ。unsatからはケースなし |
| wrongChild | **FAIL**（7件。checkの証人で検出） |
| someInsteadOfEvery | **FAIL**（30件。runの関係から作るオラクルとcheckで検出） |
| dropsIsolated | **FAIL**（1件。checkの1ノードの反例 case-001 だけで検出） |

テストのオラクル: runでは関係のタプルから直接「全ノードにleftがあるか」を計算する。checkでは「反例なので成り立たないこと」と「証人 `$EveryNodeHasLeft_n` がleftを持たないノードであること」を確かめる。

障害時の挙動（実際のツール）:

| 注入 | 結果 |
|---|---|
| 呼出し側の期限2秒でSIGKILL | 終了値なし → inconclusive。その後、コンテナとattachの残留なし |
| 5秒後に `./eidos` をSIGKILL（切断） | inconclusive。残留なし |
| プロファイルにないmaxCases 3 | 終了値2、INVALID_INPUT（0.15秒、解析は起動しない） |
| 古いsnapshotId | 終了値2、STALE_MODEL |
| 壊れたJSON | 終了値2、INVALID_INPUT |

改変した応答をクライアントで判定した結果（ツールは呼ばない）: 終了0なのにerrorがある、途中で切れた出力、2文書、終了2なのにcase_limit、kindをcounterexampleに書き換え、caseCountの水増し → すべてinconclusive。

## 気づき・不便

1. **モデル本文がCLIから見えない。** commandsはコマンド文しか返さないため、`Show` の述語やfactの内容は分からない。checkの性質は名前（EveryNodeHasLeft）から推測した。テストを書く利用者にはモデル本文か要約が必要。
2. **runのデータはオラクルとして弱い。** 3ノードのShowの15件はどれも「全ノードにleftがある」を満たさない（オラクルが常にfalse）。そのため、左右を取り違えたバグはrunだけでは検出できず、checkの反例で初めて検出できた。辺のないノードを落とすバグも、checkの1件だけが頼り。どの実装の誤りを見つけられるかは、モデルとコマンドの選び方で決まる。
3. **失敗の理由が分からない。** stderrは固定文 `Eidos trial failed`、messageは `Request failed` だけ。maxCases 3が拒否されても、どのプロファイルなら許されるかは応答に書かれていない（capabilitiesを見れば分かる）。
4. **実験の途中で、全solveが約3〜5秒でISOLATION_UNAVAILABLEになる時間帯があった**（17:3x〜17:41ごろ。run・checkが成功した直後から）。原因の手がかりは応答になく、30秒おきに再試行して回復した。Codexの連絡によると、同じ時期にDocker buildの `no space left on device` が起き、boundary.pyが変更されていた。共有環境の状態に左右されることと、そのときに理由が見えないこと（CA-01の実害）を利用者として体験した。
5. **timeoutMs 10000に対し、1回のsolveは実時間で約12〜13秒。** READMEどおり、準備と回収は期限に含まれない。呼出し側の期限は余裕をもって120秒にした。
6. capabilitiesの `enumeration: "raw"` と `lookahead: false` の意味が、READMEに説明されていない。
7. 証人の名前 `$EveryNodeHasLeft_n`（Skolemの命名規則）を、自分で推測して使う必要がある。
8. 良かった点: 一文書・終了値・completionの規則が明快で、判定するクライアントを短く書けた。プロファイル、snapshotId、indexが固定されていて、誤った要求は解析を起動する前に即座に拒否される。強制的に切断しても残骸が出なかった。
