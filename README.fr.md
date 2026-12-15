# Splunk Skills

*[English](./README.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

Une collection d'[Agent Skills](https://www.anthropic.com/news/skills) pour travailler
avec Splunk — SPL, regex et extraction de champs, administration de la plateforme,
diagnostic d'incidents, développement d'add-ons (TA) avec le framework UCC, le Design System Splunk UI,
les recherches en direct en lecture seule, la conversion vers Dashboard Studio, et les
visualisations personnalisées avec pages de setup.

Les skills se chargent automatiquement quand leur `description` correspond à la
demande — il n'y a ni commande à lancer ni skill à choisir à la main. Posez une
question Splunk et la skill pertinente se déclenche d'elle-même.

## Skills

| Skill | À utiliser pour |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | Écrire, relire, déboguer et optimiser des recherches SPL |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`, extractions de champs, `props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | Administration de la plateforme en régime stable : déploiement, rétention, capacité, auth |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | Diagnostiquer une plateforme en panne ou dégradée via les index internes |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | Développer des Technology Add-ons (TA) avec le framework UCC |
| [`splunk-ui`](./skills/splunk-ui) | Construire des apps React et dashboards avec le Design System `@splunk/*` |
| [`splunk-live-search`](./skills/splunk-live-search) | Lancer des recherches et lectures REST en lecture seule sur une instance, via l'API |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Convertir des dashboards Simple XML en Dashboard Studio, avec un rapport de ce qui n'a pas été converti |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Visualisations personnalisées Dashboard Studio et pages de setup d'app, réunies dans une même app |
| [`splunk-env-template`](./skills/splunk-env-template) | Gabarit à copier par client/environnement, documentant les vrais noms d'index, sourcetypes et particularités |

Les frontières entre skills — par exemple `rex` appartient à `splunk-regex` et non à
`splunk-spl`, "ops" est le régime stable tandis que "troubleshooting" est l'incident —
sont volontaires et documentées dans [AGENTS.md](./AGENTS.md).

## Installer dans Claude Code

Le dépôt est une marketplace de plugins (`.claude-plugin/marketplace.json`) qui contient un seul plugin, `splunk-skills`, avec les neuf skills ci-dessus (`splunk-env-template` n'est pas inclus : il se copie par environnement, voir plus bas).

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` est le dépôt GitHub ; toute URL Git d'un miroir fonctionne de la même façon (`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`). Redémarrer Claude Code après l'installation. Pour obtenir une nouvelle version :

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

Pour téléverser un skill sur claude.ai à la place, compresser son dossier (par exemple `skills/splunk-spl/` en `splunk-spl.zip`, avec le dossier `splunk-spl/` à la racine de l'archive).

## Structure du dépôt

```
<nom-de-la-skill>/
├── SKILL.md                Toujours chargé quand la skill se déclenche. Court, règles de décision.
├── references/*.md         Chargé à la demande, un fichier par domaine de problème.
├── scripts/                Scripts exécutables, le cas échéant.
└── evals/evals.json        Cas de test.
```

Il n'y a volontairement aucune skill routeur ou index. Le routage se fait entièrement
via la `description` de chaque skill.

## Utiliser un environnement client

`splunk-env-template` est un gabarit, pas une skill utilisable telle quelle. Copiez-le vers
`splunk-env-<client>`, suivez `COLLECT.md` pour recueillir les vrais noms d'index,
sourcetypes, champs et particularités de cette plateforme, puis complétez `SKILL.md`.
Ne remplissez et ne commitez jamais de données client réelles dans
`splunk-env-template` lui-même.

## Contribuer

Lisez d'abord [AGENTS.md](./AGENTS.md) — il définit les frontières entre skills, les
conventions de rédaction, et les étapes de validation/packaging à exécuter avant de
soumettre une modification.
