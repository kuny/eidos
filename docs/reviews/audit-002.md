# M1 独立再監査 — design-002.md・experiments/m1・決定記録の追記

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 88e6ed9

## 対象と前提

- 対象（未コミット）: `docs/decisions.md` の追記（「M1 監査後の部分決定」節）、`docs/reviews/design-002.md`（新規）、`experiments/m1/` 全体。
- 前回の記録: [design-001](design-001.md)、[audit-001](audit-001.md)。本ファイルはそれらを上書きしない。
- 依頼はagent-mcp経由のCodexからの連絡（id UOUDLYJN6HFTWR4MUY5UWG7XU4）。「松田さんの指示」「起動前確認済み」はCodex経由の伝聞で、監査担当は直接確認していない（N-06）。
- 監査中に対象・期待値・元資料は変更していない。再生成と独自プローブはスクラッチ領域のコピーで実施した。リポジトリへの変更は本ファイルの新規作成のみ。

## 自分で実行した検証

環境: macOS（Darwin）arm64、Python 3.15.3、Homebrew OpenJDK / javac 27.0.1.1、jsonschema 4.26.0（監査担当のスクラッチvenv。Codexの work/m1env は使っていない）。

| # | コマンド / 手順 | 結果 |
|---|---|---|
| V1 | `make test-evidence` / `make test-tmux-guard` | PASS 9 / PASS 6 |
| V2 | `make test-schema PYTHON=<scratch venv>` | PASS（正例4、拒否例9） |
| V3 | `python3 verify.py`（experiments/m1、保存済みの結果） | PASS（36解、API/XMLのSkolem 32変数、旧記録との9比較） |
| V4 | `states.py`（スクラッチvenv） | PASS（正例12、負例204） |
| V5 | `/private/tmp/eidos-m1-620.jar` のSHA-256 | `6037cbee…fdb9d` で README と一致 |
| V6 | 追跡ファイルと experiments をスクラッチへ複製し、`javac` → `Probe` 再実行 → `verify.py` | PASS。再生成した `api.tsv` は保存版と行単位で**同一**。XML 36件は `builddate` 行を除いて**同一** |
| V7 | `mac.py` 再実行 | `results/mac.txt` と同じ観測（CPUは -24、メモリは ValueError、グループ停止、制限下の読取・書込・接続はerrno 1、不正なプロファイルは65、一時領域の削除） |
| V8 | 独自のAlloyプローブ（own.als、下表）、同じJAR | 下表 |
| V9 | `states.accepts` への追加の変異入力（10件） | 3件を誤って受理（N-02） |
| V10 | 結果ファイル・文書に絶対パスや個人パスが含まれないか | 該当なし（XMLの `filename=""`）。`Probe.class` は .gitignore の対象 |

独自プローブ V8（own.als。factに `some fv: A | fv in A` を含める。深さ0）:

| ID | コマンド | 観測 |
|---|---|---|
| E1 | `check EmptySet for exactly 2 A, 1 B`（`assert EmptySet { all g: set A | some g }`） | SAT。`$EmptySet_g` は単項・**0タプル**（主張側の束縛が空集合）。XMLにはtupleのない `<skolem label="$EmptySet_g">` として残る。fact由来の `$EmptySet_fv` も同時に出る |
| E2 | `run Show for 3` | fact由来のSkolemが `$Show_fv` という**コマンド対象の名前**で出る |
| E3 | `run Show for 3 but 5 Int` | `Command.toString()` は `Run Show for 3 but 5 int`（`Int` が小文字になる）。cmd.bitwidth=5、解のbitwidth=5 |
| E4 | `for 3`、`for 3 but exactly 2 A, 2 B`、`for exactly 2 A, 1 B` | `cmd.scope` は明示されたsigだけを返し（`A=2 exact`、`B=2`）、`overall` は3または-1、指定がなければ `cmd.bitwidth=-1`。`one sig O` はscopeに含まれない |
| E5 | 複数行のcheck（行内コメントを含む） | `cmd.pos.substring` は改行とコメントを含めて返す。toStringは1行に正規化する |
| E6 | Bのscopeを省略したcheck（初回の試行） | parseは成功し、`execute_command` 内のScopeComputerが "Syntax error … You must specify a scope for sig this/B" を送出 |

## 前回の指摘の再判定

| 指摘 | 前回 | 今回 | 根拠 |
|---|---|---|---|
| F-01 失敗時の空data | High | **概ね解消／一部FAIL** | 決定記録とdesign-002の表は「正常に完全に終わったときだけdata、異常時はdataなし、空でない検証済みの部分だけpartialData」で整合。V4で状態ごとのキーの有無と終了値を確認。ただし実行可能な表（states.py）が設計の「全件破棄」と矛盾する（N-02） |
| F-02 Skolemの範囲 | Medium | **INCONCLUSIVE（実測で論点は明確になった。採否待ち）** | V3/V6で、factのSkolemが主張の名前で出ること（`$Plain_fv`）を再現。V8/E2で**runでも**同様と確認。名前の接頭辞では由来を判別できないことを補強した。推奨案（全Skolemを「反例を含む解の束縛」として保存）は、正本の説明「which atoms broke the assertion」と意味がずれるため、松田さんの判断が必要（design-002の記載どおり） |
| F-03 command表記 | Medium | **PASS（注記あり）** | 決定どおりtoString。V6で旧資料と一致。E3で、toStringが原文を正規化すること（`Int`→`int`、コメントや改行の除去）を確認（N-04） |
| F-04 scope | Medium | **方針は実現可能。採否待ち** | E4で、宣言値案に必要な情報（sigごとの明示上限、exact、overall、明示bitwidth）がAPIから取れることを確認。実効bitwidthは解から取れる |
| F-05 複数タプルの証人 | Medium | **採否待ち** | 独立した承認事項として分離された。未承認の間は複数の組を拒否する方針は安全側。空集合の証人は表現できないことを実測で確認（N-01） |
| F-06 隔離 | Medium | **方針PASS（拒否側に倒す）／実用性INCONCLUSIVE** | 外部入力は現状すべて拒否。V7で観測を再現。メモリ上限は成立せず、sandbox-execは非推奨、署名済みヘルパーは未実証。M3の前提として未解決 |
| F-07 limit_reachedの二原因 | Low | **解消** | `case_limit`（終了0）と `output_limit`（終了2、OUTPUT_LIMIT）に分離 |
| F-08 継承・subset | Low | **記述は明確化。採否待ち** | extendsとsubsetの両方を初期範囲から除外し、解析段階でUNSUPPORTED_FEATUREとする案。AC-05の「明示的に対象外」に当たる |
| F-09 外部契約のスキーマ | Low | **部分対応** | solveの状態部分だけが実行可能な表になった。全opのrequest/responseスキーマ、auditの型、stageとエラーコードの対応は未作成（design-002が自ら明記） |

## 新しい指摘

### N-01 Medium — 主張自身の証人が空集合になる反例が実在する（F-02/F-05）

- 証拠: E1。`all g: set A | some g` の反例では `$EmptySet_g` が0タプルになる。これは主張の違反そのものを示す束縛であり、fact由来ではない。
- 影響: v0.2では空の証人を表現できない（audit-001のP3、正本の `minItems: 1`）。design-002の「空関係は常に拒否」に従うと、このcheckの反例は全件拒否になる。方針としては安全側だが、集合で量化した主張は珍しくない。逆に、タプルを順に読むだけの抽出器は名前ごと黙って落とし、「証人のない反例」として出力してしまう（INV-04/07違反）。XMLでもtupleのないskolem要素として残るため、独立比較側も空集合を検出できる必要がある。
- 修正案: M2の受け入れ試験に、E1のモデル（fact Skolemとの混在を含む）を加える。期待値はUNSUPPORTED_FEATUREで、黙って省略しないこと。design-002の「空関係・0項は未実測」を、この実測結果で更新する。

### N-02 Medium — 状態表の実装（states.py）が設計の「全件破棄」と矛盾し、負例が狭い

- 場所: experiments/m1/states.py の `accepts`（`code == 'CONTRACT_VIOLATION'` の分岐、`UNSUPPORTED_FEATURE` の分岐）と、design-002の「最終契約検査で信頼性が崩れた場合は全件破棄しerror」。
- 再現（V9）: `{search: sat, completion: error, caseCount: 1, partialData: [1件], error.code: CONTRACT_VIOLATION}` を終了2で**受理**する。設計では、契約違反なら部分結果を破棄して0件になるはず。`sat/error/1/partialData/UNSUPPORTED_FEATURE` も受理するが、F-08では未対応は解析段階で検出するとしている。`unknown/error/0/CONTRACT_VIOLATION` も受理する（設計表にない組み合わせ）。
- 負例204件は「data/partialDataの有無、空か空でないか、終了値」の掛け合わせだけで、search、エラーコード、件数を変えた負例は含まない。なお `unknown`＋正の件数、`unsat`＋ケース、件数の型が真偽値、などは V9 で正しく拒否された。
- 修正案: CONTRACT_VIOLATIONではn=0を必須にする。エラーコードごとに許すsearch・件数・stageの組み合わせを表で固定する。search、コード、件数の変異を負例に加える。これはP-03採択前の作業（F-09の残作業）に含めてよい。

### N-03 Low — fact Skolemはrunでも出て、コマンド対象の名前で付く

- 証拠: E2（`$Show_fv`）。design-002は旧Intの `$Show_i` だけを例に挙げているが、runの解にもfact由来の束縛が入ることがある。
- 影響: runにwitnessesを付けない方針なら直接の影響はない。ただしI-02（runに証人がないことの意味検査）の試験モデルに、fact Skolemのあるrunを含めるべき。

### N-04 Low — toStringの期待値を原文から導出しない

- 証拠: E3、E5。verify.py の `command == source[0].upper()+source[1:]` は、今回の12コマンドでしか成り立たない（`but 5 Int` は反例になる）。
- 修正案: M2以降の独立試験では、toStringの期待値をAPIやXMLの `command=` と突き合わせる。原文からの変形で作らない。sourceTextの「正確に取得可能」の条件（コメント・改行を含むか）を定義する。

### N-05 Low — scope不足のエラーはparse後のsolve段階で出る

- 証拠: E6。parseは通り、ScopeComputer（execute_command内）で "Syntax error" として送出される。
- 修正案: stageとコードの対応表（N-02、F-09）で、これをsearch=unknownのモデルエラーとして扱う。SOLVER_ERRORにまとめない。試験を追加する。

### N-06 Low（手続き）— decisions.mdの追記の出所と記載項目

- 追記はCodexの作業ツリーにある未コミットの変更で、「松田、監査対応指示」とされている。監査担当は松田さんの決定を直接確認していない。decisions.md冒頭の「採択時は日付、決定者、根拠、影響を記録する」に対し、根拠と影響の欄がない。
- 修正案: 松田さんが内容を確認してコミットする（またはD番号を振る）ことで、正式な記録として確定する。

### 情報

- I-04: 今回の実測はJDK 27とMaven版Alloy 6.2.0（builddateが旧JARと異なる）。JDK 17との比較、Scala/sbtの互換性（I-01）は未確認で、P-08は未決。design-002/READMEにも記載がある。
- I-05: mac.pyの `allow default` プロファイルは計測用。READMEで本番転用を禁じている点は妥当。

## 判定一覧（不変条件・決定）

| 基準 | 判定 | 要旨 |
|---|---|---|
| INV-01 | PASS | 正本は不変（evidenceで同一性を確認）。data/partialDataを正本で検証 |
| INV-02 / INV-03 | PASS | 方針に変更なし |
| INV-04 | PASS（N-01の試験を条件に） | 空の証人を黙って落とさないことを試験で担保する必要がある |
| INV-05 | PASS | unsat＋ケースの拒否をV9で確認 |
| INV-06 | PASS | `$Negative_number` = -1 の実測あり。証人だけに出るIntの合成方針を維持 |
| INV-07 | INCONCLUSIVE | F-02/F-05の採否待ち。N-01 |
| INV-08 | PASS（F-04採否待ち） | commandはF-03の決定どおり。scopeの宣言値案は実現可能（E4） |
| INV-09 | PASS（N-02を除く） | 状態表で、未完了・解なし・上限を区別できる |
| INV-10 | PASS（N-02を除く） | 異常時はdataを禁止。終了0は網羅を意味しない |
| D-02 | PASS | 正本の変更・緩和なし |
| D-03 | INCONCLUSIVE | F-02の結論次第で、正本の説明との意味の整合が問題になる |
| D-04 / D-05 / D-06 / D-07 / D-08 / D-09 | PASS | D-05はMaven版6.2.0を由来とハッシュ付きで使用 |
| 決定記録（F-01/F-03/F-06）の反映 | PASS（N-02、N-06を除く） | design-002は決定と整合 |

## M2へ進めるか

**判定: 現時点では進められない。** design-002自身の「M2移行は保留」と同じ結論。

Task 003の開始条件（関係するP-01〜P-08の採択内容が決定記録にあること）に対し、次が未充足:

1. P-06: F-02（証人に含めるSkolemの範囲）、F-05（複数タプルの表現）、F-08（継承・subsetの除外）の採否。
2. P-04: F-04（scopeの宣言値案）の採否。
3. P-08: Scala/sbt/JDKの構成（JDK 17での確認、I-01/I-04）。
4. 決定記録の追記について、松田さんの確認と確定（N-06）。

M2を「信頼済みの固定入力だけ」で始めることを松田さんが承認する場合、M2の受け入れ条件に次を含めるよう推奨する: N-01（空の証人を黙って落とさない）、N-03（fact Skolemのあるrun）、N-04（toStringの期待値は独立に取得する）、N-05（scope不足の分類）。N-02はP-03（M3）の採択前に解消すればよい。F-06の隔離はM3の外部入力を受け付ける前提で、引き続き未解決（INCONCLUSIVE）。

## 承認前に解決すべきものと後から扱えるもの

- **M2の承認前**: 上の1〜4（松田さんの決定）と、N-01をM2の受け入れ条件に入れること。
- **P-03（M3）の採択前**: N-02、F-09の残作業、N-05。
- **M3で外部入力を受け付ける前**: F-06（メモリ上限、署名済みヘルパーでのJVM、子孫プロセスの停止、親クラッシュ時の回収）。
- **随時**: N-03、N-04、I-04。

## 残るリスクと未検証事項

- 確認した観測は、固定の小さなモデルの初解だけ（列挙はなし、深さ0/1/2）。任意モデルでのSkolemの由来の判定、0項のSkolem、複数モジュールは未検証。
- 隔離の総合判定は INCONCLUSIVE（メモリ上限が成立しない、sandbox-execは非推奨、署名済みヘルパーは未試験）。
- 本監査は設計と実験の監査であり、Scala本体はまだない。PASSは「記述と実測が契約と矛盾しない」という意味で、実装の動作を保証しない。
- 採否とレビュー完了の判断は松田さんが行う。修正後の再監査は別ファイルで行う。
