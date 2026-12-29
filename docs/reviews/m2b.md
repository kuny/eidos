# M2b 固定モデルのアダプター 2026-12-29

M2a独立監査で重大問題なし。松田の条件付き承認に従い継続。D-05/07、F-03/04/06/08、N-05、AC-01/06/07、INV-05/08/09/10。環境はm2a.mdに同じ。配布対象にせずTest内で開発する。Fixtureはソース定数の閉じた列挙型で、呼出側の文字列もパスも受け取らない。Tree/Itemsは旧二モデルの本文を埋め込み。解析済みコマンドを範囲検査済みindexで選ぶ。監査情報にはコマンドのAPI表記、選択元、全体指定、個別宣言・exact、実効幅・深さを保持。正確な原文の切り出しは行わない。

AdapterはSATだけ解を持つ。UNSATと失敗は別の型。MissingScopeの解析後ErrorSyntaxは固定版で観測した文言だけをScopeとし、未知の実行例外はSolverとする。extends/inと可変sigは解を求める前に拒否。任意の式や時相全般の検知は保証しない。Empty/Mixed等のSATは解の存在だけを表し、証人の採否や出力可能性はM2cで判定する。

- project/m2 'Test/runMain eidos.AdapterTest' PASS。SAT 13、矛盾runと恒真checkのUNSAT 2、構文・負index・末尾外・scope不足・継承・subset・可変sigの拒否7。結果の順序や時間を比較しない。
- M2A-01はcheck.pyでbootのsbt本体必須、ivy内のJAR禁止に変更。boot全ファイル欠落の網羅検出は保証しない。M2A-02は上記UNSAT対照で対応。
- 再現は依存取得済みルートで python3 project/trial.py。試験専用の監督期限は180秒。外部実行環境の隔離を意味しない。
