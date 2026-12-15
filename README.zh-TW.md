# Splunk Skills

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md)*

一組用於處理 Splunk 的 [Agent Skills](https://www.anthropic.com/news/skills)，
涵蓋 SPL、regex 與欄位擷取、平台管理、疑難排解，
使用 UCC 框架開發技術附加元件（TA）、Splunk UI 設計系統、
對執行中執行個體的唯讀搜尋、Dashboard Studio 轉換，以及附設定頁面的自訂視覺化。

當你的提問與 `description` 相符時，技能會自動載入，
無需執行任何指令，也無需手動挑選技能。
提出 Splunk 相關問題時，相關技能會自動觸發。

## 技能

| 技能 | 用途 |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | 撰寫、審閱、除錯與最佳化 SPL 搜尋 |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`、欄位擷取、`props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | 穩定運作狀態下的平台管理：部署、保留、容量、驗證 |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | 透過內部索引診斷損壞或效能降低的平台 |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | 使用 UCC 框架建置技術附加元件（TA） |
| [`splunk-ui`](./skills/splunk-ui) | 使用 `@splunk/*` 設計系統建置 React 應用程式與儀表板 |
| [`splunk-live-search`](./skills/splunk-live-search) | 透過 API 對執行中的執行個體執行唯讀搜尋與 REST 讀取 |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | 將 Simple XML 儀表板轉換為 Dashboard Studio，並附上未能轉換項目的報告 |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Dashboard Studio 自訂視覺化與應用程式設定頁面，打包於同一個應用程式中 |
| [`splunk-env-template`](./skills/splunk-env-template) | 每個客戶／環境複製使用的範本，記錄實際的索引名稱、sourcetype 與特殊情況 |

各技能之間的界線（例如 `rex` 屬於 `splunk-regex` 而非 `splunk-spl`，
以及「ops」為穩定運作狀態、「troubleshooting」為事件回應）
是刻意設計，並記載於 [AGENTS.md](./AGENTS.md) 中。

## 在 Claude Code 中安裝

此儲存庫為外掛程式市集（`.claude-plugin/marketplace.json`），內含一個外掛程式 `splunk-skills`，
包含上述九個技能（`splunk-env-template` 不包含在內：請依下方說明，
於每個環境中自行複製）。

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` 為 GitHub 儲存庫；任何 Git 網址的鏡像都可以用相同方式運作
（`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`）。
安裝後請重新啟動 Claude Code。若要取得新版本：

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

若要改為將技能上傳至 claude.ai，請將其資料夾壓縮（例如將 `skills/splunk-spl/` 壓縮為 `splunk-spl.zip`，
且 `splunk-spl/` 資料夾位於壓縮檔的根目錄）。

## 儲存庫結構

```
<skill-name>/
├── SKILL.md                Always loaded when the skill triggers. Short, decision rules.
├── references/*.md         Loaded on demand, one file per problem area.
├── scripts/                Executable helpers, if any.
└── evals/evals.json        Test cases.
```

刻意不設置路由或索引技能。
所有路由皆完全透過各技能的 `description` 進行。

## 使用客戶環境

`splunk-env-template` 是範本，本身不能單獨作為可用的技能。
請將其複製為 `splunk-env-<customer>`，依照 `COLLECT.md` 蒐集該平台的實際索引名稱、
sourcetype、欄位與特殊情況，並填入 `SKILL.md`。
切勿在 `splunk-env-template` 本身填入或提交真實的客戶資料。

## 貢獻

請先閱讀 [AGENTS.md](./AGENTS.md)，
其中定義了技能邊界、撰寫慣例，以及提交變更前應執行的驗證與打包步驟。
