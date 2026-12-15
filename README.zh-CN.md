# Splunk 技能

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [繁體中文](./README.zh-TW.md)*

一组用于 Splunk 的 [Agent Skills](https://www.anthropic.com/news/skills)，涵盖 SPL、正则表达式与字段提取、
平台管理、故障排查、使用 UCC 框架进行的附加组件（TA）开发、Splunk UI 设计系统、
针对运行中实例的只读搜索、Dashboard Studio 转换，
以及带设置页面的自定义可视化。

当你的提问与技能的 `description` 匹配时，技能会自动加载——无需运行任何命令，
也无需手动选择技能。提出一个 Splunk 相关问题，
相关技能会自动触发。

## 技能

| 技能 | 用途 |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | 编写、审查、调试和优化 SPL 搜索 |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`、字段提取、`props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | 平台日常运维管理：部署、保留策略、容量、认证 |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | 通过内部索引诊断故障或性能下降的平台 |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | 使用 UCC 框架构建技术附加组件（TA） |
| [`splunk-ui`](./skills/splunk-ui) | 使用 `@splunk/*` 设计系统构建 React 应用和仪表板 |
| [`splunk-live-search`](./skills/splunk-live-search) | 通过 API 对运行中的实例执行只读搜索和 REST 读取 |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | 将 Simple XML 仪表板转换为 Dashboard Studio，并附带未能转换内容的报告 |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Dashboard Studio 自定义可视化和应用设置页面，打包在一个应用中 |
| [`splunk-env-template`](./skills/splunk-env-template) | 按客户/环境复制使用的模板，记录真实的索引名、sourcetype 和特殊情况 |

技能之间的划分——例如 `rex` 属于 `splunk-regex` 而不是 `splunk-spl`，
“ops”关注日常稳定运行，而“troubleshooting”关注事件响应——
是有意设计的，并记录在 [AGENTS.md](./AGENTS.md) 中。

## 在 Claude Code 中安装

该仓库是一个插件市场（`.claude-plugin/marketplace.json`），包含一个插件 `splunk-skills`，
内含上述九项技能（`splunk-env-template` 不包含在内：
请按环境复制使用，见下文）。

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` 是 GitHub 仓库；任何镜像的 Git URL 使用方式相同
（`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`）。
安装后请重启 Claude Code。获取新版本：

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

如需将某个技能上传到 claude.ai，请压缩其文件夹（例如将 `skills/splunk-spl/` 压缩为 `splunk-spl.zip`，
压缩包根目录下为 `splunk-spl/` 文件夹）。

## 仓库结构

```
<skill-name>/
├── SKILL.md                Always loaded when the skill triggers. Short, decision rules.
├── references/*.md         Loaded on demand, one file per problem area.
├── scripts/                Executable helpers, if any.
└── evals/evals.json        Test cases.
```

仓库中刻意没有路由或索引类技能。
路由完全通过各技能的 `description` 完成。

## 使用客户环境

`splunk-env-template` 是一个模板，本身并非可直接使用的技能。将其复制为 `splunk-env-<customer>`，
按照 `COLLECT.md` 收集该平台的真实索引名、sourcetype、字段和特殊情况，
并填写 `SKILL.md`。
切勿在 `splunk-env-template` 本身中填写或提交真实的客户数据。

## 贡献

请先阅读 [AGENTS.md](./AGENTS.md)——其中定义了技能边界、写作约定，
以及提交更改前需要运行的验证/打包步骤。
