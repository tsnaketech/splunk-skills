# Splunk Skills

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md)*

Una raccolta di [Agent Skills](https://www.anthropic.com/news/skills) per lavorare con
Splunk — SPL, regex ed estrazione dei campi, amministrazione della piattaforma,
diagnosi dei problemi, sviluppo di add-on (TA) con il framework UCC e il Design
System di Splunk UI.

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
| [`splunk-env-template`](./skills/splunk-env-template) | Template da copiare per cliente/ambiente, che documenta i nomi reali di indici, sourcetype e particolarità |

I confini tra le skill — ad es. `rex` appartiene a `splunk-regex` e non a
`splunk-spl`, "ops" è il regime stabile mentre "troubleshooting" è la gestione degli
incidenti — sono deliberati e documentati in [AGENTS.md](./AGENTS.md).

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
