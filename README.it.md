# Splunk Skills

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

Una raccolta di [Agent Skills](https://www.anthropic.com/news/skills) per lavorare con
Splunk — SPL, regex ed estrazione dei campi, amministrazione della piattaforma,
diagnosi dei problemi, sviluppo di add-on (TA) con il framework UCC, il Design System Splunk UI, ricerche
live in sola lettura, la conversione a Dashboard Studio e visualizzazioni
personalizzate con pagine di setup.

Le skill vengono caricate automaticamente quando la loro `description` corrisponde
alla richiesta — non c'è alcun comando da eseguire né una skill da scegliere a mano.
Poni una domanda su Splunk e la skill pertinente si attiva da sola.

## Skill

| Skill | Da usare per |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | Scrivere, rivedere, eseguire il debug e ottimizzare ricerche SPL |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`, estrazioni di campi, `props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | Amministrazione della piattaforma a regime stabile: deployment, retention, capacità, auth |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | Diagnosticare una piattaforma guasta o degradata tramite gli indici interni |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | Sviluppare Technology Add-on (TA) con il framework UCC |
| [`splunk-ui`](./skills/splunk-ui) | Costruire app React e dashboard con il Design System `@splunk/*` |
| [`splunk-live-search`](./skills/splunk-live-search) | Eseguire ricerche e letture REST in sola lettura su un'istanza, tramite l'API |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Convertire dashboard Simple XML in Dashboard Studio, con un report di ciò che non è stato convertito |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Visualizzazioni personalizzate di Dashboard Studio e pagine di setup, impacchettate in un'unica app |
| [`splunk-env-template`](./skills/splunk-env-template) | Template da copiare per cliente/ambiente, che documenta i nomi reali di indici, sourcetype e particolarità |

I confini tra le skill — ad es. `rex` appartiene a `splunk-regex` e non a
`splunk-spl`, "ops" è il regime stabile mentre "troubleshooting" è la gestione degli
incidenti — sono deliberati e documentati in [AGENTS.md](./AGENTS.md).

## Installazione in Claude Code

Il repository è un marketplace di plugin (`.claude-plugin/marketplace.json`) che contiene un solo plugin, `splunk-skills`, con le nove skill indicate sopra (`splunk-env-template` non è incluso: va copiato per ambiente, vedi sotto).

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` è il repository GitHub; qualsiasi URL Git di un mirror funziona allo stesso modo (`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`). Riavviare Claude Code dopo l'installazione. Per ottenere una nuova versione:

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

Per caricare una skill su claude.ai, comprimere la sua cartella in un file zip (ad esempio `skills/splunk-spl/` come `splunk-spl.zip`, con la cartella `splunk-spl/` alla radice dell'archivio).

## Struttura del repository

```
<nome-skill>/
├── SKILL.md                Sempre caricato quando la skill si attiva. Breve, regole decisionali.
├── references/*.md         Caricato su richiesta, un file per area di problema.
├── scripts/                Script eseguibili, se presenti.
└── evals/evals.json        Casi di test.
```

Non esiste deliberatamente alcuna skill router o indice. Il routing avviene
interamente tramite la `description` di ciascuna skill.

## Usare un ambiente cliente

`splunk-env-template` è un template, non una skill utilizzabile così com'è. Copiala in
`splunk-env-<cliente>`, segui `COLLECT.md` per raccogliere i nomi reali di indici,
sourcetype, campi e particolarità di quella piattaforma, quindi completa `SKILL.md`.
Non compilare né mai fare commit di dati reali del cliente all'interno di
`splunk-env-template` stesso.

## Contribuire

Leggi prima [AGENTS.md](./AGENTS.md) — definisce i confini tra le skill, le
convenzioni di scrittura e i passaggi di validazione/packaging da eseguire prima di
inviare una modifica.
