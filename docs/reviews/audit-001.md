# Task 002 独立監査 — design-001.md

2026-12-29 / Claude Code（独立レビュー担当）/ 基点 8191bfd

## 対象と前提

- 対象: `docs/reviews/design-001.md`（未コミット・新規のみ）。SHA-256 `7eb11c8e2d28d711df448deba3c580576301025dfe75c0be03e44fb1672a9a3f` を監査開始時に照合し一致。`git status` の差分は同ファイルのみ。
- 照合した基準: spec/testera-output-v02.schema.json（正本）、docs/contract.md（INV-01〜10）、docs/decisions.md（D-01〜09）、docs/roadmap.md（AC-01〜11）、原ブリーフ（eidos_note/memo/eidos-ai-tool-brief-2026-12-01.md §2〜4）、docs/evidence.md、保存XML・モデル・Javaハーネス。
- 監査中に対象文書、期待値、元資料は変更していない。本ファイルのみ新規作成。
- 依頼はagent-mcp経由のCodexからの連絡（id K6PFM723LDLYPSNOKLKQTZMTOM）。開始は松田さんの事前指示による。「起動前チェック確認済み」はCodex経由の伝聞で、監査担当は独自に確認していない。

## 自分で実行した検証

環境: Darwin、Python 3.15.3。スクラッチ用venvにjsonschema 4.26.0（requirements-dev.txtの範囲）を導入。リポジトリには何も追加していない。

| コマンド / 手順 | 結果 | 根拠・範囲 |
|---|---|---|
| `make test-evidence` | PASS（9件） | 保存データの検証。本体の検証ではない |
| `make test-tmux-guard` | PASS（6件） | フック単体と設定の接続。実機の拒否判定とは別 |
| `make test-schema PYTHON=<scratch venv>` | PASS（正例4件、拒否例9件） | design-001ではINCONCLUSIVEとされていた項目を今回確認 |
| `shasum -a 256 binary-tree.als int-model.als` | 保存済みv0.2の `model.sourceHash` と一致 | sourceHashはルートの生バイトに対するもので、`sha256:` 接頭辞付き |
| 正本に対するプローブ（下表） | 下表のとおり | 正本が何を許容・拒否するかの確認。意味の正しさとは別 |
| Alloy実行・Scalaビルド | INCONCLUSIVE | Alloy JARとJDK 17が手元にない（design-001の報告と同じ状況） |

正本プローブ（jsonschema Draft 2020-12）:

| ID | 入力 | 判定 | 監査上の意味 |
|---|---|---|---|
| P1 | 空の `cases` | VALID | 失敗時に添付した空のdataは、v0.2として正常な解なしと見分けられない（F-01） |
| P2 | 同名の証人2件、各二項 | VALID | 複数タプルの証人表現は正本では制約されていない（F-05） |
| P3 | 0項の証人（`atoms: []`） | INVALID | design-001の「0項は未対応」は正しい |
| P4 | instanceに `witnesses` を付けたもの | VALID | runに証人を付けないという規則は正本では強制されず、意味検査が必要 |
| P5 | Intの `value` が文字列 | VALID | 意味検査での拒否が必要（design-001の記載どおり） |
| P6 | 存在しないアトムへの参照 | VALID | INV-03は意味検査で担保する必要がある（design-001の記載どおり） |
| P7 | 単項の関係タプル | INVALID | subset sigなど単項の関係はfieldとして出力できない |
| P8 | scopeに `exactly: true` | INVALID | exactly指定はscopeに入らない（design-001の記載どおり） |

design-001に記載された事実の照合:

- run Showが `#Node = 3` を要求する → binary-tree.als 26-28行目で確認。
- Intの保存XMLに `$Show_i` がある → out-int/solution-0.xml で確認。v0.2のIntフィクスチャには証人がない。
- 静的XMLにも `tracelength="1"` がある → out/solution-0.xml、out-enum/enum-0-0.xml で確認。
- EnumAlloyは上限に達すると `next()` を呼ばずに停止する → EnumAlloy.java 29-35行目。「N件確定時点で次解を探索しない」という設計と整合する。

## 判定一覧

| 基準 | 判定 | 要旨 |
|---|---|---|
| INV-01 正本への適合 | PASS | 正本は変更しない。外側のdataは正本で検証する |
| INV-02 ID同一性 | PASS | ケース内で1回だけ登録し、ケースIDは連番にする |
| INV-03 参照の解決 | PASS | 参照切れを意味検査で拒否する方針（正本では通ることをP6で確認） |
| INV-04 情報を欠落・捏造しない | PASS（注記あり） | 空field、位置、三項の区別を扱う。単項の関係は出力できない（P7）ので、未対応と明示すること |
| INV-05 run/checkの分類 | PASS | unsatにケースがあれば拒否する試験がある |
| INV-06 Int | PASS | D-04と整合。文字列value、範囲外、-0を拒否する |
| INV-07 証人 | INCONCLUSIVE | どのSkolemを証人にするかの規則が未定（F-02）。複数タプルの表現は人間の承認が必要（F-05） |
| INV-08 メタデータ | FAIL | commandの表記が既存の承認済み例と食い違う（F-03）。scopeの意味が未定義（F-04） |
| INV-09 未完了と解なしの区別 | FAIL | 状態表は妥当だが、失敗時に添付する空dataが解なしに見える（F-01） |
| INV-10 未検証を成功に数えない | PASS（F-01に依存） | INCONCLUSIVEの扱い、終了値、試験の方針は妥当 |
| D-02 / D-03 / D-04 / D-05 / D-06 / D-07 | PASS / INCONCLUSIVE（F-02） / PASS / PASS / PASS / PASS | |
| D-08 / D-09 | PASS | 通信はagent-mcp経由。再配布の確認はP-09に留保している |
| ブリーフ §4（選択肢・推奨・理由、変更提案の分離、未実測の数値を書かない） | PASS | P-01〜08のすべてに選択肢・推奨・理由がある。性能値は書いていない |
| Task 001 項目1〜6 | PASS（項目5は注記あり） | 外部契約はまだ表形式の草案で、機械検証できない（F-09） |
| P-09 | NOT_APPLICABLE | Task 001の範囲外 |

## 指摘

深刻度は High（承認前に必ず修正）、Medium（承認前に方針の決定または明記が必要）、Low（承認後や実装時に扱える）。

### F-01 High — 失敗した応答に、正本として有効な空のdataが入る

- 場所: design-001.md 51行目「ゼロ件でもformat/versionと空casesを含む」、38行目「既存読者には状態を確認した呼出側がdataだけを渡す」、58〜60行目（timeout/errorで0件以上）。
- 関連: INV-09、INV-10、D-06、Task 003「空casesの成功を返さない」、ブリーフ §3.4。
- 反例: worker異常終了などでsearch=unknown、completion=error、0件になったsolve応答を考える。dataは `{"format":"testera-output","version":"0.2","cases":[]}` で、正本では有効（P1）。呼出側（AIエージェント）が状態の確認を省いてdataだけを下流に渡すと、初回UNSATの正常応答と同じバイト列になる。この取り違えは、設計の第一の目的である「存在」と「提供できたもの」の区別を壊す。timeoutで正の件数が入っている場合も、dataだけでは全件のように読める。
- 修正案（採否は松田さん）: (a) 正常完了（completion=exhausted または limit_reached で、errorなし）以外は `data` を省略するか null にし、部分結果は `partialData` のように別の名前で返す。(b) この場合に限り0件のdataを禁止する。(c) 少なくとも「error/timeoutの応答からdataを取り出しても、v0.2単体では完了を主張しない」ことを、能力表と試験（M3c）で機械的に確認する。(a) を推奨する。

### F-02 Medium — checkで証人に含めるSkolemの範囲が決まっていない

- 場所: 88行目（checkのSkolem）、72行目（solver設定の記録）。
- 関連: INV-07、D-03。正本の説明は witnesses を「which atoms broke the assertion」としている。
- 懸念: Alloyは否定した主張だけでなく、factやpredicate中の最上位の存在量化もSkolem化し得る。その場合、checkの解の `<skolem>` には主張の違反と関係しない名前も入る。design-001は「名前を保つ」としか書いておらず、どの由来のSkolemを witnesses に入れるか、名前だけで由来を判定できるかを定義していない。また、`A4Options.skolemDepth` によってSkolemの有無と項数が変わるのに、この設定を固定するのか記録するのかも書かれていない。
- 証拠の状態: 保存モデルのfactは `one r` だけでSkolem化されないため、保存データではこの事象を確かめられない。Alloyを実行できないため PLAUSIBLE / INCONCLUSIVE。
- 修正案: M2bに、factに `some x | ...` を含むcheckモデルを追加し、実際のSkolemの一覧を確認する。結果に応じて「主張由来のみ」「すべて」「由来を区別できなければ未対応」のどれにするかを、P-06の採択事項として松田さんに出す。skolemDepthは固定値をauditに記録する。

### F-03 Medium — model.commandの「原文」が既存の承認済み例と食い違う

- 場所: 48行目（commandsの `text 原文`）、90行目「model.commandに選択原文」。
- 関連: INV-08、AC-03。
- 証拠: 承認済みのv0.2資料 `eidos_note/java-loop/binary-tree-output-v02.json` は `"command": "Run Show for 3 Node"`（AlloyのCommand.toString形式で、XMLの `command=` と同じ）。一方ソースは `run Show for 3 Node`（binary-tree.als 37行目）。design-001はこの変更に触れていない。AlloyのCommandオブジェクトはソース文字列を保持していないため、原文を得るには位置情報からの切り出しが必要で、その実現性も確認されていない。
- 関連する小さな点: 72行目のsourceHashに形式の指定がない。既存の例は `sha256:<16進>` で、今回の照合でもルートの生バイトに対するものと一致した。
- 修正案: model.commandを原文にするかtoString形式にするかを明示の決定事項にする。原文にするなら切り出し規則（コメント、改行、マクロ）と、XMLの `command=` との対応試験を追加する。sourceHashは既存の `sha256:` 形式に合わせると明記する。

### F-04 Medium — scopeの意味（宣言値か実効値か、どこに置くか）が未定義

- 場所: 90行目「scopeには確定したsig別の単一数値だけ」。
- 関連: INV-08、AC-05。
- 懸念: 「確定した」が、コマンドに明示された値なのか、AlloyのScopeComputerが算出した実効上限（未言及sigの既定値3、`one sig` の1、subsigからの導出など）なのかが曖昧。正本には `model.scope` と `case.scope` の両方があるが、どちらに書くかも書かれていない。どちらを採るかで、消費側が読み取る「探索範囲」が変わる。
- 修正案: どちらの値を採るかを明記し、(宣言, 実効) の両方を外側のauditに出す案も比較する。M2cに、`for 3` で未言及のsig、`one sig`、`but` 句、subsigの組み合わせによる試験を追加する。

### F-05 Medium — 複数タプルの証人表現は正本の解釈であり、承認事項として分離すべき

- 場所: 88行目「同一Skolemの各タプルを同名の別要素で表現する案」。
- 関連: INV-07、D-03、design-001の「契約変更の要否」節（93〜95行目）。
- 根拠: 正本の説明は「The witness tuple ... (usually one)」で、同じ名前の繰り返しを許すかは定めていない。正本自体は許容する（P2）ため、スキーマ検証ではこの解釈を管理できない。contract.md のINV-07も、これを未実験の境界として挙げている。
- 修正案: 「契約変更の要否」節の判断順に、正本の解釈を確定する事項として明記し、松田さんの決定に回す。消費側が同じ名前の要素を1つの関係として再構成する規則も併記する。

### F-06 Medium — 実際のプラットフォームでの隔離の実現性を評価していない（M3前に解決）

- 場所: 101行目「隔離不能なら外部入力を拒否」。
- 関連: P-07、INV-10、AC-11。
- 懸念: 現在の開発環境はDarwin arm64だが、ファイルとネットワークの隔離をどの仕組みで実現するか、OSごとの可否が示されていない。実現できない環境ではすべての入力を拒否することになり、MVPがその環境で使えない。あるいは実装時に条件を緩める圧力が生じる。安全側に倒すこと自体は妥当。
- 修正案: 対象OSと候補の仕組み（OSサンドボックス、コンテナ、専用ユーザーなど）を列挙して実測項目に加え、隔離できない場合の扱いを松田さんの決定事項として明示する。

### F-07 Low — limit_reachedに件数上限と出力上限の二つの原因が混在する

- 場所: 57〜58行目。
- 内容: 二つは error の有無と終了値（0か2か）でしか区別できない。design-001の最後で監査に問われている点について、区別は可能だが一つのフィールドでは判別できない、と判断する。
- 修正案: `stopReason`（cases / outputBytes / time）のような項目を追加するか、組み合わせ表と試験で「limit_reached + errorなし = 件数上限のみ」を固定する。

### F-08 Low — 「初期は両方未対応」の対象が曖昧

- 場所: 85行目。
- 内容: 継承（extends）とsubsetの両方を未対応にするのか、重なるsubsetの二つの場合を指すのかが読み取れない。extendsまで未対応にすると、一般的なAlloyモデルの多くが対象外になり、AC-05の「継承」は対象外扱いになる。
- 修正案: 対象を明確にし、MVPの範囲として松田さんの決定に回す。

### F-09 Low — 外部契約が表形式のみで、機械検証できない

- 場所: 40〜51行目。
- 内容: `audit` の構造、`error.stage` の値の範囲、状態ごとの `data` の有無（F-01と関連）、`schema` opの `target` ごとの応答などが未定義。承認前にrequest-v1 / response-v1の草案スキーマがあれば、組み合わせ表と突き合わせて検証できる。
- 修正案: P-03の採択前に草案スキーマを作り、表の各行（正例）と禁止する組み合わせ（負例）の機械検証を併せて提出する。

### 情報（指摘ではない）

- I-01: Scala 3.3.6、sbt 1.10.11、Alloy 6.2.0のリンクと、現時点での最新性・互換性は監査担当がネットワークで確認していない（INCONCLUSIVE）。design-001は「版の存在と組合せ動作は別」と明記しており、記述として問題はない。
- I-02: run Skolemを出力しないこと（89行目）と、正本がinstanceへのwitnessesを拒否しないこと（P4）を踏まえ、意味検査で「runに証人がない」ことを確認する試験をM2cに入れることを推奨する。
- I-03: design-001が `make test-schema` をINCONCLUSIVEとしていた件は、監査担当の隔離環境ではPASSだった。

## 承認前に解決すべきものと後から扱えるもの

- **承認前（P-03、P-06、M2の合格条件の決定前）**: F-01、F-02、F-03、F-04、F-05。
- **M3の着手前**: F-06。
- **承認後・実装時でもよい**: F-07、F-08（MVP範囲の決定と同時に扱ってもよい）、F-09（P-03の採択時に必要）。

## 人間（松田さん）に決めてほしい事項

1. F-01: 失敗時の応答にdataを入れるか（推奨は、正常完了以外ではdataを省略し、部分結果を別の名前にする案）。
2. F-02 / F-05: checkの証人に含めるSkolemの範囲と、複数タプルの表現（正本の解釈の確定）。
3. F-03 / F-04: model.commandの表記（原文かtoString形式か）とscopeの定義（宣言値か実効値か、置き場所）。
4. F-06 / F-08: 隔離の仕組みと隔離できない場合の扱い、MVPでの継承・subsetの扱い。

## 残るリスクと未検証事項

- Alloyの実行、Scalaのビルド、Skolemの実際の出方（F-02）、ScopeComputerの値（F-04）は、いずれもJARとJDK 17がないため INCONCLUSIVE。
- 本監査は設計文書の監査であり、実装はまだ存在しない。PASSは設計の記述が契約と矛盾しないという意味で、機能の動作を保証しない。
- レビュー完了の宣言と採否は松田さんが行う。指摘の修正後は別ファイルで再監査する。
