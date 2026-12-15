# Splunk スキル

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

Splunk を扱うための [Agent Skills](https://www.anthropic.com/news/skills) のコレクションです。SPL、正規表現とフィールド抽出、プラットフォーム管理、トラブルシューティング、UCC フレームワークによるアドオン（TA）開発、Splunk UI Design System、ライブの読み取り専用サーチ、Dashboard Studio への変換、セットアップページ付きのカスタムビジュアライゼーションに対応しています。

スキルは、その `description` が質問内容に一致すると自動的に読み込まれます。実行するコマンドも、手動で選ぶスキルもありません。Splunk に関する質問をすると、該当するスキルが自動的に起動します。

## スキル

| スキル | 用途 |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | SPL サーチの作成、レビュー、デバッグ、最適化 |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`、フィールド抽出、`props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | 稼働中のプラットフォーム管理：デプロイ、保持期間、キャパシティ、認証 |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | 内部インデックスを使った、障害または劣化したプラットフォームの診断 |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | UCC フレームワークによるテクノロジーアドオン（TA）の構築 |
| [`splunk-ui`](./skills/splunk-ui) | `@splunk/*` Design System による React アプリとダッシュボードの構築 |
| [`splunk-live-search`](./skills/splunk-live-search) | API を通じた、ライブインスタンスに対する読み取り専用サーチと REST 読み取りの実行 |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Simple XML ダッシュボードの Dashboard Studio への変換（変換できなかった項目のレポート付き） |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Dashboard Studio のカスタムビジュアライゼーションとアプリのセットアップページを 1 つのアプリにまとめたもの |
| [`splunk-env-template`](./skills/splunk-env-template) | 顧客・環境ごとにコピーして使うテンプレート。実際のインデックス名、ソースタイプ、固有の癖を記録します |

スキル間の境界（例：`rex` は `splunk-spl` ではなく `splunk-regex` に属する、「ops」は稼働中の運用を、「troubleshooting」はインシデント対応を扱う）は意図的なものであり、[AGENTS.md](./AGENTS.md) に記載されています。

## Claude Code にインストールする

このリポジトリはプラグインマーケットプレイス（`.claude-plugin/marketplace.json`）であり、上記 9 個のスキルを含む 1 つのプラグイン `splunk-skills` を提供します（`splunk-env-template` は含まれません。環境ごとにコピーして使ってください。下記を参照）。

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` は GitHub リポジトリです。ミラーの Git URL でも同じ手順で使えます（`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`）。インストール後は Claude Code を再起動してください。新しいバージョンを取得するには：

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

claude.ai にスキルをアップロードする場合は、そのフォルダを zip に圧縮してください（例：`skills/splunk-spl/` を `splunk-spl.zip` として、アーカイブのルートに `splunk-spl/` フォルダが来るように）。

## リポジトリの構成

```
<skill-name>/
├── SKILL.md                Always loaded when the skill triggers. Short, decision rules.
├── references/*.md         Loaded on demand, one file per problem area.
├── scripts/                Executable helpers, if any.
└── evals/evals.json        Test cases.
```

ルーターやインデックスのスキルは意図的に用意していません。ルーティングはすべて各スキルの `description` によって行われます。

## 顧客環境の利用

`splunk-env-template` はテンプレートであり、単独で使えるスキルではありません。`splunk-env-<customer>` にコピーし、`COLLECT.md` に従ってその環境の実際のインデックス名、ソースタイプ、フィールド、固有の癖を収集し、`SKILL.md` を埋めてください。実際の顧客データを `splunk-env-template` 自体に記入したりコミットしたりしないでください。

## コントリビューション

変更を提出する前に、まず [AGENTS.md](./AGENTS.md) を読んでください。スキルの境界、記述規則、提出前に実行する検証・パッケージング手順が定義されています。
