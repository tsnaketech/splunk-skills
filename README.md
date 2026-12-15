# Splunk Skills

*[Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

A collection of [Agent Skills](https://www.anthropic.com/news/skills) for working with
Splunk — SPL, regex and field extraction, platform administration, troubleshooting,
add-on (TA) development with the UCC framework, the Splunk UI Design System, live
read-only searches, Dashboard Studio conversion, and custom visualizations with setup pages.

Skills are loaded automatically when their `description` matches what you ask — there
is no command to run and no skill to pick by hand. Ask a Splunk question and the
relevant skill triggers on its own.

## Skills

| Skill | Use it for |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | Writing, reviewing, debugging and optimizing SPL searches |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`, field extractions, `props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | Platform administration in steady state: deployment, retention, capacity, auth |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | Diagnosing a broken or degraded platform via the internal indexes |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | Building Technology Add-ons (TAs) with the UCC framework |
| [`splunk-ui`](./skills/splunk-ui) | Building React apps and dashboards with the `@splunk/*` Design System |
| [`splunk-live-search`](./skills/splunk-live-search) | Running read-only searches and REST reads against a live instance, through the API |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Converting Simple XML dashboards to Dashboard Studio, with a report of what did not convert |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Dashboard Studio custom visualizations and app setup pages, packaged in one app |
| [`splunk-env-template`](./skills/splunk-env-template) | Template to copy per customer/environment, documenting real index names, sourcetypes and quirks |

The dividing lines between skills — e.g. `rex` belongs to `splunk-regex` and not
`splunk-spl`, "ops" is steady state while "troubleshooting" is incident response — are
deliberate and documented in [AGENTS.md](./AGENTS.md).

## Install in Claude Code

The repository is a plugin marketplace (`.claude-plugin/marketplace.json`) holding one
plugin, `splunk-skills`, with the nine skills above (`splunk-env-template` is not
included: copy it per environment, see below).

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` is the GitHub repository; any Git URL of a mirror works the
same way (`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`).
Restart Claude Code after installing. To get a new version:

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

To upload a skill to claude.ai instead, zip its folder (for example `skills/splunk-spl/`
as `splunk-spl.zip`, with the `splunk-spl/` folder at the root of the archive).

## Repository layout

```
<skill-name>/
├── SKILL.md                Always loaded when the skill triggers. Short, decision rules.
├── references/*.md         Loaded on demand, one file per problem area.
├── scripts/                Executable helpers, if any.
└── evals/evals.json        Test cases.
```

There is deliberately no router or index skill. Routing happens entirely through each
skill's `description`.

## Using a customer environment

`splunk-env-template` is a template, not a usable skill on its own. Copy it to
`splunk-env-<customer>`, follow `COLLECT.md` to gather the real index names,
sourcetypes, fields and quirks of that platform, and fill in `SKILL.md`. Never fill in
or commit real customer data inside `splunk-env-template` itself.

## Contributing

Read [AGENTS.md](./AGENTS.md) first — it defines the skill boundaries, writing
conventions, and the validation/packaging steps to run before submitting a change.
