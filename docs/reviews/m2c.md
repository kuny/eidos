# M2c 静的な初解の変換 2026-12-29

audit-m2b-revisionの必須条件PASS後に実施。AC-02/03/05/07、INV-01〜10。m2aの構成に同梱のGson 2.8.9（GsonBuildConfig.VERSION、Apache-2.0、ハッシュはAlloy配布JAR単位）をJsonObject生成だけに使用。検証はM1のPython環境。実行は専用環境を用意したルートで python3 project/trial.py。M2bの再開差分に対する変更はAdapterのseq/String拒否、Fixture末尾4例、Extract、GraphDataとJson02、ConversionTest、tests/m2_xml.py、trial.pyの試験追加。Test内の固定入力限定。target/m2casesはクリーン試験ごとの一時証拠で外部出力経路ではない。

## 方法

- Outcome.Satだけを抽出。コマンド・幅・trace設定を照合。静的木でもisTemporalが真になるため、M2bの解析時拒否とmin/maxTrace=-1を使用。trace長だけから推論しない。
- 所属はトップレベル単一sig限定。宣言からfieldを列挙し空でも保持。型の直積を一つに限定、実際の各位置と照合。参照Intだけを合成。0などはtuple.sigでSEQIDXとなるため宣言Intと照合した上でIntとして扱う。明示seq/Stringは拒否。値・範囲・同一性・項数・参照・重複を検査。
- 証人の根拠は固定した全文SHA-256とコマンド位置、深さ1、確認済みの束縛集合。任意モデルの由来推定ではない。Treeの唯一の対象assertは全称nのleft条件で、旧XMLとM1各深さで対応を観測。factの親集合・根の制約を違反証人に含めない。WitnessInt、Multiは単一assertの単一束縛、Nestedは外側someの否定下での内側yの二項関係、Plainには量化変数なし。これらにはfactやpredicateがない。固定例の変更・未知の由来・空集合・0項を拒否。runのSkolemは出力対象外。別変数の名前衝突は拒否し、同一変数の複数組は組ごとに同名で出力。モデルの真偽・束縛値の独立意味検証はM2d。
- 各初解で同一A4SolutionからwriteXMLとAPI評価を行い、Scalaの変換を共有しないPython側でXMLの型ID、親ID、全タプル、証人再集合化、宣言scopeとexact、コマンド、旧資料を照合。JSON候補はSchema・比較の両方が通るまで合格にしない。監査TSVはルート生バイトのSHA-256、index、check、API表記、深さ、幅、全体、exact対象、変換成否。原文復元なし。

## 結果

trial.py PASS。既存13/2/19と例外分類、seq/Stringの拒否、15件のXML中11文書のDraft 2020-12検証と比較、4件の明示拒否（Empty、EmptyMixed、Mixedのcheck、Predicate）。Graphは空field・共有・循環・三項、Isolatedは孤立点と幅5、Numbersは-8/0/7、WitnessIntは証人限定の-1。Multiに対する衝突・0項・空・型不明・未知ID変異も拒否。make test-evidence、make test-tmux-guard、make test-schema PYTHON=work/m1env/bin/python PASS。初回実行時に静的解の内部形式、0の組込み所属、trial成功時の早期終了を修正し最終一括ログでXML比較まで確認した。
