# Eidos

**Alloyのモデルから、AIエージェントがテストに利用できる構造化データを取り出すツール。**

EidosはTestEraの考え方を簡略化・汎用化し、Alloy 6のインスタンスや反例を言語非依存のグラフ形式（JSON）として渡す。Claude Code、Codexなどが、そのデータから対象プログラムに適したテストを構築することを想定する。

人間がモデル、出力契約、合格ラインを決める。Eidosはソルバが得た事実を正確に伝え、AIがそれを利用する。未検証のものを合格扱いしない。

## 状態

**M4a・ローカルCLI試用中。** Scala 3とAlloy 6をLinuxコンテナで実行する。固定入力専用の暫定契約で、公開APIや製品既定値は未確定。

- 正本: [testera-output v0.2 JSON Schema](spec/testera-output-v02.schema.json)
- [仕様と不変条件](docs/contract.md)
- [承認済み決定・未決事項](docs/decisions.md)
- [MVPの設計提案（未承認）](docs/design-proposal.md)
- [実験の再現方法と注意点](docs/evidence.md)
- [開発ロードマップ](docs/roadmap.md)
- [エージェント間通信とClaude Codeのtmux制限](docs/agent-communication.md)

## ローカルCLIを使う

リポジトリ直下で実行。検証環境はApple SiliconのmacOS、Python 3.15.3、Docker Desktop（desktop-linux、cgroup v2、/usr/local/bin/docker）。準備済みなら下のJSON例から始める。

1. [M2aの取得表](docs/reviews/m2a.md)のmacOS用JDK 17、sbt、Alloyを指定先に置き、SHA-256照合後にJDKを展開する。旧記録のネイティブ実行は行わない。
2. [Linux実行環境](docs/reviews/m3b-linux.md)に記載のUbuntu 24.04 arm64のイメージIDとタグ、Linux JDKアーカイブ work/linux/jdk.tar.gz を用意しDocker Desktopを起動する。別IDは拒否される。
3. 初回は以下を実行。依存取得にはネットワークが必要。work/m1env とコンパイル済みクラスを使用する。再ビルド中はsolveを実行しない。

```sh
python3 -m venv work/m1env
work/m1env/bin/python -m pip install jsonschema==4.26.0
project/m2 clean Test/compile
python3 project/check.py
```

標準入出力とstderrを開き、引数なしの `./eidos` にUTF-8 JSONを1文書渡してstdinを閉じる。EOFが届くまで入力待ちになる。次の例は固定の二分木。solveには直前のcommandsのsnapshotIdとindex、capabilitiesのlimits.profilesにある組合せを使う。schemaのtargetは request / response / data。

```sh
echo '{"apiVersion":"1","op":"capabilities"}' | ./eidos
echo '{"apiVersion":"1","op":"schema","target":"response"}' | ./eidos
echo '{"apiVersion":"1","op":"commands","path":"binary-tree.als"}' | ./eidos
echo '{"apiVersion":"1","op":"solve","path":"binary-tree.als","snapshotId":"3816274f3c9956cf5e107f6fbd22021de0e6ac9dba9fdfe5200543809d85db62","commandIndex":0,"maxCases":2,"timeoutMs":10000,"maxOutputBytes":4194304}' | ./eidos
```

- pathは論理名 binary-tree.als / unsat.als のみ。引数、ファイル指定、Docker設定の追加は不可。検証済みのM3bイメージがあれば完全IDで再利用し、なければローカルでビルドする（Dockerの空き容量が必要）。solveごとに実行物と隔離を検証して新しいコンテナで解析する。timeoutMsはワーカーの実行時間で、事前準備、検証、回収待ち（Guardian終了待ちは最大44秒）は別。呼出側の期限には余裕を持たせる。
- stdoutは応答1文書、stderrは診断。終了0でもsolveのcompletionを確認する。exhaustedはdata（unsatなら空）、case_limitはpartialData。runのinstanceとcheckのcounterexampleを区別し、対象プログラムの合否は別に判定する。
- 終了2は構造化失敗。検証済みpartialDataがあっても完了扱いしない。終了3、切断、応答欠落、Schema違反、要求や終了値との矛盾は判定不能として破棄する。

`raw` は形状でまとめずに列挙する方式。`lookahead: false` は上限到達時に次の解を調べないことを表す。テストの期待値を決める際は[二分木モデル](eidos_note/java-loop/binary-tree.als)のfact・述語・assertionも確認する。証人は違反者の全集合とは限らない。

## データの形

入力はAlloyのモデルと実行対象コマンド。出力の中心は、アトムと関係タプルからなるv0.2 JSON。

```json
{
  "format": "testera-output",
  "version": "0.2",
  "cases": [
    {
      "id": "case-001",
      "kind": "counterexample",
      "atoms": [{"id": "Node$0", "sigs": ["Node"]}],
      "relations": [
        {"field": "Node.left", "tuples": []},
        {"field": "Node.right", "tuples": []}
      ],
      "witnesses": [
        {"name": "$EveryNodeHasLeft_n", "atoms": ["Node$0"]}
      ]
    }
  ]
}
```

- `run` の充足解は `instance`、`check` の反例は `counterexample`。
- 同一アトムへの参照、共有、循環、空の関係を失わない。
- v0.2のJSONデータ自体は、探索が完了したか、解がないのか、解析に失敗したのかを表現しない。M4aでは外側の応答のsearch、completion、errorを参照する。

## 開発を始める

まずリポジトリ直下の [AGENTS.md](AGENTS.md) と [CLAUDE.md](CLAUDE.md) を読む。

```sh
make test-evidence
make test-tmux-guard
```

保存済みXML・JSON・実験の集計と、Claude Code向けtmuxフックをPython標準ライブラリだけで検証する。AlloyやScala本体、Claude Codeの実際のツール実行ではない。

JSON Schemaの完全な検証は、別途Pythonの依存を入れたうえで行う。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
make test PYTHON=.venv/bin/python
```

Linux隔離環境での一括回帰試験は `python3 project/trial.py`。環境の準備、設計レビュー、実装、独立検証は [ロードマップ](docs/roadmap.md) に従う。

## エージェント間通信

Claude Code・Codexの会話は登録済みのagent-mcpを通す。Claude Codeにはプロジェクト単位のdenyルールとBash実行前フックを設定済み。Claude Codeをリポジトリ直下から起動し、利用前に [通信ポリシー](docs/agent-communication.md) のチェック手順を実施する。個人のMCP登録は人間が管理し、このリポジトリは特定端末のセッション・認証情報を含めない。

## 構成

| 場所 | 内容 |
|---|---|
| `spec/` | 開発で使う承認済みスキーマ（正本） |
| `docs/` | 契約、設計候補、実験の評価、ロードマップ |
| `tasks/` | エージェントへの作業指示 |
| `tests/` | 独立したオフライン検証、通信制限テストと派生テストフィクスチャ |
| `.claude/` | tmux直接実行を拒否するプロジェクト設定・フック |
| `eidos_note/` | Museとの元の実験資料。保存用であり、本体ではない |

## 最初の依頼

Codexには [Task 001](tasks/001-design-review.md) の設計レビューを、Claude Codeには [Task 002](tasks/002-independent-review.md) の独立監査を依頼する。未決事項の承認後、[Task 003](tasks/003-implementation.md) からScala本体の実装を開始する。

## ライセンス

Eidosは [MIT License](LICENSE) の下で提供する。Alloyやその他の第三者依存ライブラリにはそれぞれのライセンスが適用される。
