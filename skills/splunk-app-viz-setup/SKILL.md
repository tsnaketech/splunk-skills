---
name: splunk-app-viz-setup
description: Build and package a Splunk app that ships Dashboard Studio custom visualizations and/or a first-run setup page, with standard-library scripts that generate the setup page (settings in a .conf, secrets in storage/passwords), package visualizations with the other app files, and check the result. Use whenever the user wants a custom visualization for Dashboard Studio (@splunk/dashboard-studio-extension, @splunk/create dashboard-studio-extension, config.json, visualizations.conf), a setup or configuration page for an app (setup_view, is_configured, "Set up" in Manage Apps, storing an API key), or asks why a custom viz does not appear in Studio or why the setup page never shows. Also use for French phrasings ("créer une visualisation personnalisée Dashboard Studio", "page de configuration de mon app Splunk"). Do NOT use for add-ons built with UCC, whose configuration page comes from globalConfig.json (see splunk-ucc-framework), nor for full React pages with @splunk/react-ui (see splunk-ui).
---

# Studio custom visualizations and setup pages

Two features that usually travel together: an app ships a visualization, and the
visualization (or the app's searches) needs a URL, an interval or an API key that the
administrator enters once. Each is easy alone. The traps are at the seams:

- The official packager (`yarn package` in a `@splunk/create` extension project) stages
  only app.conf and the built visualizations. **Every other file — setup view, nav,
  conf files, lookups — is silently left out.** Package with `scripts/package_app.py`.
- A legacy custom viz (`framework_type = legacy_visualization`, formatter.html) is
  **never offered in Dashboard Studio**. A Studio viz needs `framework_type =
  studio_visualization` and is built with `@splunk/dashboard-studio-extension`.
- A setup page that "skips saving when the app is already configured" makes the
  Set up link a no-op forever after the first run. Always save.

## Decide first

| Need | Build |
|---|---|
| A viz for Dashboard Studio | Studio extension (this skill, `references/studio-visualizations.md`) |
| A viz for classic Simple XML only | Legacy custom viz framework (Splunk's API docs); it will not appear in Studio |
| A handful of settings + a secret for an app's searches or scripts | Setup page (this skill, `references/setup-pages.md`) |
| A technology add-on with inputs, accounts, proxy, logging | UCC (splunk-ucc-framework), not a hand-made setup page |
| A full interactive page (wizard, tables, editing) | React app (splunk-ui) |

## Workflow

1. **Visualizations.** `npx @splunk/create` → mode *dashboard-studio-extension*, pick a
   template (javascript, typescript, react, react-typescript). Write
   `visualizations/<viz>/src/visualization.js` (or `.jsx`/`.ts`/`.tsx`, matching the
   project's `--entry`), declare options in `config.json`, `yarn build:prod`.
   Viz directory names: lowercase letters, digits, underscores.
2. **Setup page.** Write a field spec (JSON) and run
   `python3 scripts/setup_page.py --app-dir <app> --spec fields.json --dry-run`, then
   without `--dry-run`. It writes the view, JS, CSS and conf spec and adds the
   app.conf / default.meta entries; it never overwrites an existing file without
   `--force`.
3. **README.** `python3 scripts/app_readme.py --app-dir <app> --spec fields.json --project <viz project>`
   writes `README.md` and `README.<lang>.md` in the nine languages of this repository's
   READMEs (en, fr, de, es, it, ja, ko, zh-CN, zh-TW), from what the app really contains.
   Fixed text is translated in `scripts/readme_i18n/`; the app's own text (description,
   field labels, viz names) stays as written unless the spec gives translations, and the
   script lists what is still untranslated. Restrict with `--langs`.
4. **Package.** `python3 scripts/package_app.py --app-dir <app> --project <viz project> --out dist`.
5. **Check.** `python3 scripts/check_app.py dist/<id>-<version>.tar.gz`, then Splunk
   AppInspect (`splunk-appinspect inspect … --included-tags cloud` for Splunk Cloud).
6. **Test on a dev instance**, never first on production: install, confirm the Set up
   page opens on first launch, save, reopen and save again, and add the viz to a
   Studio dashboard from the visualization picker.

Installing or upgrading an app on a shared search head affects every user of it, and on
a search head cluster it goes through the deployer. Confirm the target before any
install command.

## Non-negotiable rules for setup pages

- **Secrets** go to `storage/passwords` (encrypted by splunkd), never to a `.conf`,
  never into a URL, never to `console.log`, never echoed back into the form.
- **Read them back only from server-side code** (a modular input, a custom command, a
  REST handler) with the app's own service account context — not from browser JS.
- Re-validate settings wherever they are read: the page's checks can be bypassed by
  anyone who can POST to the endpoint.
- Write permission on the settings and on the setup view: `admin` **and** `sc_admin`.
- No `default/setup.xml`: deprecated and refused on Splunk Cloud.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/setup_page.py` | Field spec → setup view, JS (REST via splunkjs), CSS, `README/<conf>.conf.spec`, app.conf and default.meta wiring, nav and home view if missing |
| `scripts/package_app.py` | App tree + built vizs → one `.tar.gz`; merges visualizations.conf and default.meta (`export = system`), fills the build number, writes app.manifest if missing |
| `scripts/app_readme.py` | Multilingual README.md / README.<lang>.md from app.conf, the setup spec and the vizs |
| `scripts/check_app.py` | Static checks: identity and versions, local/ shipped, setup wiring, viz framework and config.json, `sc_admin`, secrets in .conf, XML well-formedness |

## Reference files

- **`references/studio-visualizations.md`** — extension API (data, options, theme,
  tokens, drilldown), config.json and the editor, data format, sandbox limits, debugging
  "my viz is not in the picker".
- **`references/setup-pages.md`** — REST endpoints used, first-run flow, storage/passwords
  ids and ACLs, reading the values from Python, upgrades, Splunk Cloud specifics.
