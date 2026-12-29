# Eidos

**Alloyのモデルから、AIエージェントがテストに利用できる構造化データを取り出すツール。**

EidosはTestEraの考え方を簡略化・汎用化し、Alloy 6のインスタンスや反例を言語非依存のグラフ形式（JSON）として渡す。Claude Code、Codexなどが、そのデータから対象プログラムに適したテストを構築することを想定する。

人間がモデル、出力契約、合格ラインを決める。Eidosはソルバが得た事実を正確に伝え、AIがそれを利用する。未検証のものを合格扱いしない。

## 状態

**開発準備段階・本体未実装。** 2026年11〜12月のMuseとの実験記録をもとに整備した。実装言語はScala（2026-12-29決定）、解析エンジンはAlloy 6 JAR。既存Scala本体は提供資料に含まれないため、このリポジトリでの新規実装を前提とする。

- 正本: [testera-output v0.2 JSON Schema](spec/testera-output-v02.schema.json)
- [仕様と不変条件](docs/contract.md)
- [承認済み決定・未決事項](docs/decisions.md)
- [MVPの設計提案（未承認）](docs/design-proposal.md)
- [実験の再現方法と注意点](docs/evidence.md)
- [開発ロードマップ](docs/roadmap.md)
- [エージェント間通信とClaude Codeのtmux制限](docs/agent-communication.md)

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
- v0.2のJSONデータ自体は、探索が完了したか、解がないのか、解析に失敗したのかを表現しない。外側の状態通知は設計提案として別途承認する。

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

Alloyとの実行経路はまだ用意されていない。環境の準備、設計レビュー、実装、独立検証は [ロードマップ](docs/roadmap.md) に従う。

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
