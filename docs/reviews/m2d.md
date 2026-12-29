# M2d 独立消費試験 2026-12-29

audit-m2cで重大指摘なしを確認後、AC-04を中心にAC-01〜07とINV-01〜10を固定入力で回帰。前段からの変更はtests/m2_semantics.py、project/trial.py最終行、C-01〜03への対応（Fixture末尾4例、ConversionTest、Extractの失敗分類、m2_xmlの列役割）。実行環境と依存はm2a/c記録の通り。

## 判定根拠

- tests/m2_semantics.py のmeaningはScala抽出器やXMLから期待値を作らず、JSONの関係を使い元モデルの制約をPythonで評価。木は左右別のlone、親集合、唯一根、全到達、非循環、runの3点、checkの左辺欠落と証人を検査。Itemsは所有者ごとの一意性、幅4と値、2を超える値の存在。旧木v0.2の2例と旧Intの派生v0.2にも同じ検査を適用。
- 三項の位置、共有・循環・孤立、空field、負値、証人のみのInt、集合証人、無証人、fact付きrunも確認。名前衝突や0項は実際のsolver生成を前提にせずScala側で変異試験。Empty、EmptyMixed、Mixedのcheck、PredicateはSAT確認と変換拒否を分離。継承、subset、scope不足はAdapterTestで拒否。Schemaを通る13変異を同一解のXML等と照合し拒否。SATに空cases、kind逆転、原文とAPI表記の混同、未知ID、項数不足、Int型違いなどを含む。意味検査単独でも自己辺、全値2、誤った二項束縛を拒否。
- C-01 Nestedは各xに対してy≠xを確認し、TSVに引数xと値yを記録。対称な解だけでは列の反転を検出できないため別型XとYの対照モデルを追加。深さ1のXMLでXが2点、Yが1点、各組の順がX→Yであることを確認。この対照モデルはJSON変換対象に加えず、固定例を越えた列の一般的解釈は保証しない。
- C-02 checkの変換対象はTreeのEveryNodeHasLeft、WitnessInt、Multi、Nested、Plainの5件だけ。未登録はSkolemがなくても拒否。C-03 型の直積が一つでない場合やuniv列をUnsupportedとし、内部例外を別分類。未登録check、union、univで拒否を試験。未対応の一般化や将来の公開能力の宣言は行わない。

## 実行記録

python3 project/trial.py 終了0。専用キャッシュ検査、clean、JDK 17.0.21.1+2 sat4j SAT、アダプター13 SAT / 2 UNSAT / 19拒否と例外分類、変換試験、XML/正本11件と4件の未対応、意味検査11+3、列対照、負例3+13すべてPASS。make test-evidence 9件、make test-tmux-guard 6件、make test-schema PYTHON=work/m1env/bin/python 13件PASS。263a978比でspec、eidos_note、experiments、旧フィクスチャに差分なし。外部入力、列挙、外部応答、OS隔離はこの判定に含まない。
