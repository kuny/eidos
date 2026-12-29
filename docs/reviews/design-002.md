# M1 監査対応案 2026-12-29

基点88e6ed9。前回[設計](design-001.md)と[監査](audit-001.md)を保持し、以下を該当箇所に優先する。[松田さんの部分決定](../decisions.md)以外は提案。[追加実験・環境・再現手順](../../experiments/m1/README.md)を参照。Scala本体は未着手。

## F-01、F-07、F-09（P-02/03、INV-01/05/09/10、AC-08〜10）

親が検証済みケースを確定する単位で予算と期限を検査する。Nは受理済み正整数。下表の「部分」は正件数ならpartialData、ゼロなら両キーなし。null禁止。両キーは排他、値は正本v0.2、caseCountは実際に返した件数。完全な検証には参照・所属・証人等の意味検査も必要。

|事実|search|completion|件数|格納先|error.code|終了|
|---|---|---|---|---|---|---|
|初回解なし|unsat|exhausted|0|data|なし|0|
|次解なし確認|sat|exhausted|1〜N未満|data|なし|0|
|N件到達、次解は調べない|sat|case_limit|N|partialData|なし|0|
|次の解が出力予算を超過|sat|output_limit|0〜N未満|部分|OUTPUT_LIMIT|2|
|期限前にSAT未確認|unknown|timeout|0|なし|TIMEOUT|2|
|SAT確認後に期限到達|sat|timeout|0〜N未満|部分|TIMEOUT|2|
|選択・隔離・初回探索失敗|unknown|error|0|なし|原因別|2|
|SAT後の抽出・列挙等の失敗|sat|error|0〜N未満|部分|原因別|2|
|初回UNSAT確定後の契約検査失敗|unsat|error|0|なし|CONTRACT_VIOLATION|2|

N件停止は依頼件数を満たすため正常終了とし、完全性はdataの有無でも判別できる。出力超過は要求分を渡せないため異常。N件目も予約済みの外枠込みで収まって初めて確定する。期限以降の通知は採らず、確定後は探索時計で結果を上書きしない。終端確定と応答検査を一体化し、最終契約検査で信頼性が崩れた場合は全件破棄しerror、既知のsearchは保持する。配送不能・打切りは可能なら終了3、呼出側は応答欠落・矛盾をINCONCLUSIVEとし断片を読まない。件数到達を全列挙、終了0をテスト合格、異常応答を空解に変換しない。

選択後のauditはsnapshotId、index、kind、apiCommand、取得可能ならsourceText、版・設定・予算を保持。error.stage候補は input / isolation / parse / select / solve / extract / validate / serialize。隔離不能はISOLATION_UNAVAILABLE。その他は前案の原因別コード。識別不能要求と非solve失敗にもdataを付けない。

[states.py](../../experiments/m1/states.py)で正本を参照し、表を12例に展開、両キーの有無・空/非空と終了値を変えた禁止204例を確認。F-09は部分対応。全opのrequest/response Schema、auditの型、stageと原因の対応、schema targetの照合、状態遷移の障害注入は未完。P-03全体の採択前に独立試験する。

## F-02、F-05（P-06、INV-02〜07、AC-03〜05）

観測した36初解のうち、同じassert Plainにfactを加えると $Plain_fv が現れた。Mixedではfactとassertionの変数が並び、predicateにも由来する変数がある。接頭辞や行位置による選別は不可。Nestedは深さ0でなし、1と2で二項二組。証人なしと評価失敗は別扱い。

**推奨案**はcheckでAPIが返した全Skolemを「反例を含む解の束縛」として保存し、直接の違反原因・違反者一覧という解釈を禁止する。fact等も含むため正本の説明との意味上の整合は松田さんの判断が必要。assertion限定案では由来を確証できないモデルを拒否し、推測による間引きはしない。決定までは混在例を対応済みにしない。runは $Show_i が得られてもwitnessesなしを意味検査する。深さは実効設定を記録し、Nestedを観測できた1を比較候補とする。任意の深さ・式への一般化、由来の自動復元は未対応。

F-05は独立の承認事項。単一変数の各タプルにつき同じnameの要素を一つ置く案。Nestedなら atoms が [A$0,A$1] と [A$1,A$0] の二要素。名前ごとに再集合化して元の組と項数を照合する。未承認時は複数組を拒否。異なる変数の名前衝突、空関係、0項、未知参照、型不明は常に拒否。証人だけのIntも実効幅と型を検査して合成する。木の違反確認は独立に式を評価し、束縛の意味を一般化しない。

## F-03、F-04、F-08（P-01/04/06、INV-04/08、AC-03/05）

- dataとpartialDataのmodel.commandはCommand.toString()。旧木二件・Int一件を三深さで照合し一致。commands一覧のtextもAPI表記に統一する案。選択はsnapshotIdとindex、種別を照合。原文は同一スナップショット上の位置・範囲と符号化を検証できる場合のみsourceTextに保持し、欠落を復元しない。
- F-04は宣言値案を推奨。model.scopeだけに明示された個別sigの単一上限を置き、case.scopeを省略。該当なしならscope自体を省略。for 3だけ、one sigの暗黙1、実体数、親からの導出値は書かない。for 3 but exactly 2 AならAに2、auditに全体指定3とexact指定を分離。実効値併記案は算出根拠が必要で未実証。実効Int幅は別途必須。M2で上記とsubsigを含む拒否例を試験する。採否未決。
- F-08は初期範囲からextendsによるユーザーsig継承とinによるsubset sigの双方を除外する案。暗黙のuniv所属はこの判定に含めない。いずれも解析段階でUNSUPPORTED_FEATUREとし、所属欠落を許容しない。

## F-06（P-07、INV-09/10、AC-09/11）

外部入力のcommandsとsolveは現状ともに**実行拒否**。固定入力実験を代替経路にしない。macOS以外、署名・権限・隔離設定の不一致、資源上限や停止保証の欠落、事前検査失敗はいずれもモデルを開く前に拒否する。M2を承認する場合も信頼済み固定試験のみ。

次の検証候補は署名したApp Sandboxヘルパー。親がルートから各成分をリンク非追跡で開き、絶対パス・親遡行・特殊ファイルを拒否。同じ記述子から上限付きで固定コピーし、子には入力バイトだけを渡す。実行ごとの一時領域、最小の読取専用ランタイム、外部open禁止、不要な記述子・環境・ネットワーク権限なしを要求する。子生成禁止または全子孫を確実に停止できる機構、CPU・メモリの強制上限、親異常終了後の回収を実機で証明できるまで公開しない。

試験では限定パスとloopbackを拒否、CPU超過と同一群の子停止、一時領域の通常回収を確認。メモリ設定失敗、非推奨sandbox-execの限定プロファイル、署名済みJVM未試験のため総合INCONCLUSIVE。別セッション、リンク差替え、他の通信、資源上限の同時適用、クラッシュ回収を負例に加える。プロセス分離・JVMヒープ制限だけでは不足。

## 判定依頼

F-01/03の決定反映とF-07の分岐を再監査し、F-02/04/05/08の採否、F-09の残作業、F-06の実用可否を分けて判断する。I-01のScala/sbt/JDK 17互換性は未確認、I-02はrun負例を追加予定、I-03は隔離venvで正例4・拒否9 PASS。変更前make test-evidence 9件、make test-tmux-guard 6件PASS。現時点でM2移行は保留。監査と松田さんの最終承認後にのみ進める。

## audit-002 後の補足（上記初回測定と区別）

- N-01 追加6解で空の単項Skolemが実在した。0項とは異なる。M2ではEmptySet単独・fact混在とも変数を先に検査し、空ならsat/error、UNSUPPORTED_FEATURE、extract、初件なら両データなしを要求する。未対応の構文（継承・subset）は解析段階で拒否する。
- N-02 states.pyを修正。以下はsolveの検査対象の提案。unknownは0件、satは検証済み0〜N未満。CONTRACT_VIOLATIONはvalidateでsat/unsatとも全件破棄し、unknownは禁止。最終応答自体が作れない場合は配送不能扱い。正例14、格納・終了値の負例238、追加変異10件PASS。全opのSchema検査はF-09として残る。

|段階|コード|search|
|---|---|---|
|input|INVALID_INPUT、ACCESS_DENIED|unknown|
|isolation|ISOLATION_UNAVAILABLE|unknown|
|select|COMMAND_NOT_FOUND、STALE_MODEL|unknown|
|parse|MODEL_PARSE_ERROR、UNSUPPORTED_FEATURE|unknown|
|solve|SOLVER_ERROR、WORKER_FAILED|unknown / sat|
|extract|EXTRACTION_ERROR、UNSUPPORTED_FEATURE|sat|
|validate|CONTRACT_VIOLATION|sat / unsat、0件限定|
|serialize|OUTPUT_LIMIT|sat|
|各段階|TIMEOUT|solveより前はunknown、solveはunknown / sat、以後はsat|

- N-03〜05 M2試験にfact付きrunの証人省略、改行・コメント・Int表記のAPI比較、解析後のscope不足例外を追加する案。原文の先頭大文字化による期待値をverify.pyから除去。scope不足の例外はsolveの処理失敗でありUNSATとはしない。専用原因コードはF-09で検討。
- N-06 決定記録の根拠と影響を追記。松田さんによる記録の最終確認待ち。

### audit-003 後の補足 N-07（上記TIMEOUT行を置換）

親が記録した探索事実と応答のsearchは一致必須。初回UNSAT通知の受理と、応答検証・直列化を経た最終確定を区別する。最終確定前に期限が来た場合は下表。確定後の配送不能は従来どおり断片不採用。エラー通知の猶予内にも返せなければ呼出側はINCONCLUSIVEとする。

|TIMEOUTの段階|保持するsearch|
|---|---|
|solve前|unknown|
|solve（初回UNSAT通知の受理と同時にvalidateへ遷移）|unknown / sat|
|extract（解のみ）|sat|
|validate / serialize|sat / unsat|

既知unsatの期限到達は unsat / timeout / 0 / TIMEOUT、終了2、dataもpartialDataもなし。正常な空dataと明確に分ける。後段で契約違反になった場合も既知の探索事実を保持する。states.pyのobservedは試験側が与える独立の観測値で、外部応答には追加しない。実行時に状態を保持できることはM3で障害注入して検証する。
