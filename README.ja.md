# calli-mcp

[English](README.md) | **日本語**

calli の CLI (`calli`) を **MCP (Model Context Protocol) のツール**として公開する、
最小構成の**応用例**です。

> **重要: これは calli 本体ではありません。**
> calli 本体は「電話を CLI / ローカル API から扱える汎用ツール」です。
> このプロジェクトは、その汎用 CLI を AI エージェントから使うための一例であり、
> 別プロジェクトとして管理します。calli の Rust クレートや制御プロトコルには
> 依存せず、公開されている `calli --json <command>` だけを subprocess で呼びます。
>
> MCP 連携を calli 本体に含めるか、将来 MCP と CLI を同じプロジェクトへ統合するかは
> **未定**です（現時点では決めていません）。

> **状態: 実験的（MVP）**
> MCP stdio サーバーとして動作し、`status` / `devices` / `calls` / `dial` /
> `answer` / `hangup` をツール化しています。実機の電話への発信は HFP 経由で
> Claude Code から確認済みです（Debian、Android 10）。MCP 経由の着信・応答・
> 通話音声は未確認です。自動テストはモックのデーモンと偽 CLI のみを使います。

## 構成

```text
MCP クライアント (Claude Code / Claude Desktop / OpenCode など)
        │  MCP over stdio (JSON-RPC)
        ▼
   calli-mcp  ──subprocess──▶  calli --json status|devices|calls|dial|...
                                      │ Unix socket
                                      ▼
                                   phoned ──▶ backend (mock / hfp)
```

- 上流の境界は **`calli` CLI の JSON 出力だけ**です。
- `calli` の場所は `--calli` または `CALLI_CLI` で指定します。
- calli の CLI 名変更前に書いた設定向けに、`--phone` と `CALLI_PHONE` も
  非推奨の別名として受け付けます。
- ソケットは `--socket` または `CALLI_SOCKET` で指定します（calli 側の既定値も使えます）。
- ログはすべて stderr に出します。stdout は MCP の JSON-RPC 専用です。

## ツール

| ツール | 内容 | 種別 |
|---|---|---|
| `calli_status` | デーモン・バックエンド・現在の通話 | 読み取り |
| `calli_devices` | 接続中の端末一覧 | 読み取り |
| `calli_calls` | 通話一覧（現状は最大 1 件） | 読み取り |
| `calli_dial` | 発信（`number` を指定） | **課金・実発信** |
| `calli_answer` | 着信に応答 | 状態変更 |
| `calli_hangup` | 通話を切断 | 状態変更 |

`calli_status` を最初に呼ぶと、デーモンが起動しているか・バックエンドが何かを
確認できます。

### 発信の扱い

`calli_dial` は**実発信・課金につながる**ため、既定で無効です。有効化するには
サーバー側で次のどちらかを設定します。

```sh
# 方法 1: 環境変数
CALLI_MCP_ALLOW_DIAL=1 calli-mcp

# 方法 2: 起動フラグ
calli-mcp --allow-dial
```

有効化する前に、MCP クライアント側で**ツール呼び出しの承認**を有効にしてください。
`calli` CLI 自体は非対話環境で `--yes` なしの発信を拒否しますが、このアダプタは
MCP クライアントの承認を人間の確認とみなして `--yes` を付けます。

## 必要環境

- calli 側
  - `calli` バイナリ（`cargo build --release` などでビルド）
  - `phoned` が起動している（`calli serve` または `phoned`）
  - 実発信する場合は HFP バックエンドとペアリング済みのスマートフォン
- このプロジェクト側
  - Python 3.11 以上
  - [uv](https://docs.astral.sh/uv/)（推奨）または pip

## インストール

```sh
cd path/to/calli-mcp
uv sync --extra dev
```

pip の場合:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

## calli 側の準備

calli リポジトリで:

```sh
cd path/to/calli
cargo build --release

# モックで試す場合
./target/release/callid --backend mock

# 実機の HFP で試す場合
./target/release/callid --backend hfp
```

## 動作確認

MCP クライアントにつなぐ前に、`calli` CLI が見えることを確認します。

```sh
cd path/to/calli-mcp

CALLI_CLI=/path/to/calli/target/release/calli \
CALLI_SOCKET=/run/user/1000/calli/phoned.sock \
uv run calli-mcp --check
```

出力例:

```text
calli:  /path/to/calli/target/release/calli
socket: /run/user/1000/calli/phoned.sock
dial:   disabled (CALLI_MCP_ALLOW_DIAL=1 to enable)
status:
{
  "daemon_version": "0.1.0",
  "protocol_version": 2,
  "backend": "mock",
  "call": null
}
```

`CALLI_SOCKET` を省略した場合は calli の既定のソケットを使います
（`$XDG_RUNTIME_DIR/calli/phoned.sock`、なければ `/tmp/calli-<uid>/phoned.sock`）。

## MCP クライアント設定

いずれも **stdio** で起動します。`command` は `uv sync` で作られた
`.venv/bin/calli-mcp` を指定するのが確実です。

### OpenCode

`opencode.json`（プロジェクト設定）またはグローバル設定:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "calli": {
      "type": "local",
      "command": [
        "/path/to/calli-mcp/.venv/bin/calli-mcp",
        "--calli",
        "/path/to/calli/target/release/calli"
      ],
      "enabled": true,
      "environment": {
        "CALLI_SOCKET": "/run/user/1000/calli/phoned.sock"
      }
    }
  }
}
```

### Claude Desktop

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "calli": {
      "command": "/path/to/calli-mcp/.venv/bin/calli-mcp",
      "args": [
        "--calli",
        "/path/to/calli/target/release/calli"
      ],
      "env": {
        "CALLI_SOCKET": "/run/user/1000/calli/phoned.sock"
      }
    }
  }
}
```

### その他の stdio クライアント

次のコマンドを stdio で起動するよう設定してください。

```sh
/path/to/calli-mcp/.venv/bin/calli-mcp \
  --calli /path/to/calli/target/release/calli
```

`CALLI_SOCKET` / `CALLI_CLI` を環境変数で渡しても構いません。

## 設計上の境界

- calli 本体の Rust クレート、`calli-core` の型、Unix ソケットのプロトコルは
  直接使いません。
- 使うのは `calli` の公開 CLI と `--json` 出力だけです。これは「calli の CLI が
  他言語・別プロジェクトから汎用的に使えるか」を確かめる実装でもあります。
- そのため calli 側の内部変更には影響されにくい一方、CLI の JSON 形が変わると
  影響を受けます。形は calli の `docs/protocol.md` に記載されています。
- アダプタは別プロセス・別言語でよい、という calli の設計方針に沿った例です。

## 検証記録

実機検証は手動で、テスト用番号のみを使います。端末を特定する情報や電話番号は
記録しません。

| 日付 | 環境 | 内容 | 結果 |
|---|---|---|---|
| 2026-12-15 | Debian (x86_64)、Android 10 端末（HFP）、Claude Code | Claude Code から `calli_dial` でテスト用番号へ発信 | テスト用番号への実発信が成功。このテストでは他の MCP ツール・応答・通話音声は未確認 |

下記の自動テストは実機不要で、モックのデーモンと偽 CLI で確認した内容を記録しています。

## 未実装・制約

- `calli watch` のイベント購読は未対応です。MCP のツール呼び出しは 1 回ごとに
  完了する短い処理として実装しています。
- 通話音声（`calli audio` の WebSocket）は MCP 経由で扱いません。
- MCP の resources / prompts は未実装です（tools のみ）。
- 認証はありません。ローカルの stdio 前提です。
- 同時通話は calli 側と同じく 1 本です。
- `calli` の JSON 出力をそのまま返すため、calli 側のスキーマ変更には追従が必要です。
- `calli_dial` による実機への発信は HFP 経由で確認済みです。MCP 経由の着信・
  応答・通話音声は未検証です。[検証記録](#検証記録) と calli の
  `docs/PROGRESS.md` を参照してください。

## 今後の扱い（未定）

calli 本体に MCP 連携を含めるかは決めていません。将来、次のような選択肢があり得ます。

- このリポジトリを独立したアダプタとして維持する
- calli の `adapters/` に例として取り込む
- MCP サーバーを calli 本体のバイナリ（例: `calli mcp`）に統合する

どれにするかは未定です。現時点では、calli 本体は汎用 CLI のままにし、
MCP はその応用例として切り離しておきます。

## テスト

```sh
uv run --extra dev pytest
```

テストは実機・実デーモン不要です。偽の `calli` スクリプトを一時ディレクトリに
作って、CLI 出力の解釈と MCP ツールの登録・呼び出しを確認します。

## コントリビューション

日本語・英語どちらのコントリビューションも歓迎します。ライセンス、ドキュメントの
言語、認証情報や個人情報をコミットしない方針など、共通のルールは calli の
[CONTRIBUTING.ja.md](https://github.com/sunoi221/calli/blob/main/CONTRIBUTING.ja.md)
を参照してください。

## ライセンス

このプロジェクトは Apache-2.0 です（`LICENSE`）。

実行時に使う主な依存:

| 依存 | ライセンス |
|---|---|
| `mcp` (Python SDK) | MIT |

詳細は `THIRD_PARTY_NOTICES.md` を参照してください。
