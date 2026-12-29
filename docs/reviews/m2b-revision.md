# M2b 再開差分 2026-12-29（263a978比）

対象は閉じたFixtureのみ。承認後の決定記録参照。AC-06、INV-05/08/09/10。

- H-01 可変sig/fieldのAST検査、全コマンドのhasTemporal、未使用述語も含む演算子の保守的な字句検査。コメントを除く。汎用字句解析器ではなく、文字列など範囲外構文で過剰拒否し得る。外部入力の安全境界には使えない。
- M-01 明示openは解析前に拒否。Alloyの暗黙の組込みは維持。
- M-02 位置なしの合成コマンドを選択不可とする。名前Defaultで判定しない。
- M-03 APIの始点・終点・増分と範囲記法を検査、同じ両端の指定も拒否。静的モデルのstepsはScope。
- M-04 解析時ErrorSyntaxとErrorType、実行時ErrorSyntax（固定例はscope不足）をモデル側として分類。その他の実行時例外はSolver。文字列による原因推定は廃止。詳細分類はM3。
- L-01 check.pyはアーカイブ3点、専用Maven JAR一覧、boot内JARの既知ハッシュとsbt本体の存在、ivy内JAR不在を検査。global、展開JDK、全bootファイルの完全性、署名は未検査。L-02は例外クラス名に限定したが外部診断の秘匿試験はM3。Makefile統合は将来課題。

macOS・JDK等はm2a記録どおり。python3 project/trial.py PASS（13 SAT、2 UNSAT、拒否19、分類関数に対する障害注入）。監査V5全例、増分、同値範囲、未使用時相述語、型エラーを含む。make test-evidence 9件、make test-tmux-guard 6件、make test-schema PYTHON=work/m1env/bin/python 13件 PASS。
