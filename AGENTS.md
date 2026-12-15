# AGENTS.md

Instructions for agents working in this repository.

## What this repository is

A collection of Anthropic Skills for Splunk work. Each directory under `skills/` is one
skill: a `SKILL.md` with YAML frontmatter, plus optional `references/`, `scripts/` and
`evals/`.

Skills are loaded by their `description` matching what the user asks. They are not
imported, called, or routed to by other skills. A skill that does not trigger is a
description problem, not a content problem.

## Layout

```
skills/
├── splunk-spl/                 SPL: writing, reviewing, optimising searches
├── splunk-regex/               Regex and field extraction, search-time and index-time
├── splunk-ops/                 Platform administration (steady state)
├── splunk-troubleshooting/     Diagnosing a broken or degraded platform
├── splunk-ucc-framework/       Add-on (TA) development with the UCC framework
├── splunk-ui/                  Splunk UI Design System (@splunk/* React packages)
├── splunk-live-search/         Running read-only searches and REST reads against a live instance
├── splunk-studio-converter/    Simple XML to Dashboard Studio conversion and Studio JSON linting
├── splunk-app-viz-setup/       Studio custom visualizations and app setup pages, packaged together
└── splunk-env-template/        Template for per-environment fact files
.claude-plugin/marketplace.json   Plugin marketplace manifest (see Releasing)
VERSION                           Release version, same value as the plugin version
README.md, README.<lang>.md       User-facing README in nine languages
```

Per-skill structure:

```
<skill-name>/
├── SKILL.md                Always loaded when the skill triggers. Keep it short.
├── references/*.md         Loaded on demand. One file per problem area.
├── scripts/                Executable helpers, if any
└── evals/evals.json        Test cases
```

## Skill boundaries

Overlapping descriptions are the main cause of wrong or missing triggers. The dividing
lines currently in force:

| Question | Skill |
|---|---|
| How do I write / fix / speed up this search? | `splunk-spl` |
| How do I write this regex, or where does the extraction go? | `splunk-regex` |
| How do I configure / size / deploy / change the platform? | `splunk-ops` |
| Why did it stop working? | `splunk-troubleshooting` |
| How do I build a TA? | `splunk-ucc-framework` |
| How do I build a React app or dashboard on Splunk? | `splunk-ui` |
| What does this search actually return on the instance? | `splunk-live-search` |
| How do I move this classic dashboard to Dashboard Studio? | `splunk-studio-converter` |
| How do I ship a Studio custom viz, or a setup page for my app? | `splunk-app-viz-setup` |
| What are the real names in *this* environment? | `splunk-env-<customer>` |

Boundaries that took work and should not be re-blurred:

- **`rex` lives in `splunk-regex`, not `splunk-spl`.** `splunk-spl/references/fields-extraction.md`
  keeps `spath`, multivalue fields, nulls and typing, and points to `splunk-regex` for
  pattern writing. Do not reintroduce `rex` documentation in `splunk-spl`.
- **Writing SPL is `splunk-spl`; running it is `splunk-live-search`.** The live skill
  holds no SPL guidance beyond what its read-only guard refuses.
- **A TA's configuration page is UCC's, not a setup page.** `splunk-app-viz-setup`
  covers apps without UCC; Dashboard Studio JSON authoring by hand stays in
  `splunk-studio-converter`, React dashboards in `splunk-ui`.
- **`splunk-ops` is steady state, `splunk-troubleshooting` is incident.** "How do I set
  retention" is ops; "why did my data disappear" is troubleshooting, even though the
  answer may be a retention setting.

When adding content, ask which side of these lines it falls on before writing it. If it
genuinely straddles, put it in one place and cross-reference from the other — never
duplicate.

## Cross-references

Cross-references between skills are allowed only when they prevent duplication or
prevent an error. `splunk-regex` pointing at `splunk-ops/references/deployment.md` for
which tier `props.conf` must reach is justified — getting it wrong means the config
silently does nothing.

"See also" links that merely note a related topic are not justified. They add coupling
and go stale.

There is deliberately **no router skill**. Routing happens through descriptions. A
central skill that lists the others would either trigger on everything or compete with
the skills it describes, and it would need editing every time a skill is added.

## Writing conventions

**Language: English.** All skill content, including comments in code blocks and
user-facing strings in examples. Descriptions trigger fine on French prompts without
French content, and several descriptions list French phrasings explicitly for that
reason.

One deliberate exception: `skills/splunk-app-viz-setup/scripts/readme_i18n/*.json` are
translation catalogs for the README that `app_readme.py` generates inside a user's app.
`en.json` is the source; the other files hold the same keys, placeholders and backtick
spans in their language. The stray-French check below only reads `*.md`, so it does
not flag them. Edit `en.json` first, then update every other catalog.

**SKILL.md is the always-loaded part.** It carries the decision rules and the pointers
to references — not the reference material itself. Target roughly 120–180 lines. If it
grows past that, something belongs in `references/`.

**References are organised by problem, not by command.** One file per area where things
commonly go wrong. A file per SPL command or per `.conf` setting reproduces the official
documentation, which the model already has, and forces it to guess which file it needs
before knowing what it is missing.

**Content should be what the model gets wrong**, not what it already knows. `stats` and
`eval` need no explanation. `summariesonly=t` silently returning nothing outside the
acceleration window does. When in doubt, ask whether a competent practitioner would be
surprised.

**State what does not work, not only what does.** Several skills deliberately say that
raising queue sizes will not fix a saturated `indexQueue`, that `srchFilter` is not a
security boundary, that deduplication after ingest is not really possible. These are as
valuable as the positive guidance.

**Flag irreversibility inline**, in the step or setting itself, never in a closing note.

**Do not assert version-dependent facts** that have changed recently — licensing
behaviour, upgrade ordering, cluster path names. Say what varies and how to check it for
the deployed version.

## Validating and packaging

The scripts come with the `skill-creator` skill; their location depends on where it is
installed (for example `/mnt/skills/examples/skill-creator` on claude.ai, or the
`skill-creator` plugin directory under `~/.claude/plugins/` in Claude Code). Set
`SKILL_CREATOR` to that directory:

```bash
python "$SKILL_CREATOR/scripts/quick_validate.py" skills/<skill-name>
PYTHONPATH="$SKILL_CREATOR" \
  python "$SKILL_CREATOR/scripts/package_skill.py" skills/<skill-name>
```

Frontmatter constraints enforced by the validator:

- `name` must be kebab-case: lowercase letters, digits and hyphens only.
- `description` must not contain angle brackets.
- `name` must match the directory name.
- `description` must be at most 1024 characters.
- The frontmatter must parse as YAML: an unquoted `: ` inside the description breaks
  it. Rephrase (a parenthesis or a comma) rather than quoting.

Check for stray French before packaging:

```bash
python3 -c "
import re, pathlib, sys
pat = re.compile(r'[àâäéèêëïîôöùûüçÀÂÉÈÊËÏÎÔÖÙÛÜÇœ]')
for f in sorted(pathlib.Path(sys.argv[1]).rglob('*.md')):
    for i, l in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
        if pat.search(l): print(f'{f}:{i}: {l[:70]}')
" <skill-dir>
```

Em dashes in descriptions will match that pattern — check the hits rather than assuming.

## Releasing

The repository is also a Claude Code plugin marketplace:
`.claude-plugin/marketplace.json` declares one plugin, `splunk-skills`, whose `skills`
list names every skill to ship. Installed plugins only update when that `version`
changes, so for every release:

1. Bump `VERSION` and the plugin `version` in `.claude-plugin/marketplace.json`
   (same value).
2. When adding or removing a skill, update the `skills` list.
   `splunk-env-template` stays out of it.
3. When a skill is added, removed or renamed, update every README: `README.md` and its
   translations (`README.fr.md`, `.de`, `.es`, `.it`, `.ja`, `.ko`, `.zh-CN`, `.zh-TW`).
   They must keep the same headings, table rows, code blocks and links as `README.md`;
   the skill count in each intro changes with them.
4. Run `claude plugin validate .`.

## Adding a skill

1. Check the boundary table above. If the new skill overlaps an existing description,
   fix the boundary before writing content.
2. Write the `description` first. It is what determines whether the skill is ever used.
   Include the concrete triggers — command names, file names, symptom phrasings — and an
   explicit "do NOT use for X, see skill Y" clause where a neighbour exists.
3. Write `SKILL.md` as decision rules plus pointers.
4. Split the rest into `references/` by problem area.
5. Add `evals/evals.json` with at least three cases, including one where the correct
   behaviour is to refuse to guess and ask for a real sample or a measurement instead.
6. Update the layout and boundary tables in this file.
7. Follow the release steps above: `skills` list, version bump, READMEs.

## Things not to do

- Do not add a router or index skill.
- Do not duplicate content across skills to avoid a cross-reference.
- Do not write reference files that mirror the official Splunk documentation.
- Do not commit a filled `splunk-env-<customer>` skill containing real hostnames, IP
  addresses, usernames or customer data. `splunk-env-template/COLLECT.md` has the
  sanitisation rules; they exist because an environment inventory is a map of someone's
  infrastructure.
- Do not edit `splunk-env-template` to hold real data. Copy it.