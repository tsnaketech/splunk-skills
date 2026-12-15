# Splunk Skills

*[English](./README.md) · [Français](./README.fr.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

Eine Sammlung von [Agent Skills](https://www.anthropic.com/news/skills) für die Arbeit
mit Splunk — SPL, Regex und Feldextraktion, Plattformadministration,
Fehlerdiagnose, Add-on-Entwicklung (TA) mit dem UCC-Framework, das Splunk UI Design System,
schreibgeschützte Live-Suchen, die Konvertierung nach Dashboard Studio sowie eigene
Visualisierungen mit Setup-Seiten.

Skills werden automatisch geladen, wenn ihre `description` zur Anfrage passt — es
gibt keinen Befehl zum Ausführen und keine Skill, die man manuell auswählt. Stellen
Sie eine Splunk-Frage, und die passende Skill löst sich von selbst aus.

## Skills

| Skill | Einsatzbereich |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | SPL-Suchen schreiben, überprüfen, debuggen und optimieren |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`, Feldextraktionen, `props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | Plattformadministration im Regelbetrieb: Deployment, Aufbewahrung, Kapazität, Auth |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | Diagnose einer gestörten oder ausgefallenen Plattform über die internen Indizes |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | Technology Add-ons (TAs) mit dem UCC-Framework entwickeln |
| [`splunk-ui`](./skills/splunk-ui) | React-Apps und Dashboards mit dem `@splunk/*` Design System bauen |
| [`splunk-live-search`](./skills/splunk-live-search) | Suchen und REST-Abfragen schreibgeschützt auf einer laufenden Instanz ausführen, über die API |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Simple-XML-Dashboards nach Dashboard Studio konvertieren, mit Bericht über nicht Konvertiertes |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Eigene Dashboard-Studio-Visualisierungen und Setup-Seiten, gemeinsam in einer App verpackt |
| [`splunk-env-template`](./skills/splunk-env-template) | Vorlage, pro Kunde/Umgebung zu kopieren, dokumentiert echte Index-Namen, Sourcetypes und Besonderheiten |

Die Grenzen zwischen den Skills — z. B. gehört `rex` zu `splunk-regex` und nicht zu
`splunk-spl`, "ops" ist Regelbetrieb, während "troubleshooting" Vorfallbearbeitung
ist — sind bewusst gewählt und in [AGENTS.md](./AGENTS.md) dokumentiert.

## Installation in Claude Code

Das Repository ist ein Plugin-Marketplace (`.claude-plugin/marketplace.json`) mit einem einzigen Plugin, `splunk-skills`, das die neun oben genannten Skills enthält (`splunk-env-template` ist nicht enthalten: Es wird pro Umgebung kopiert, siehe unten).

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` ist das GitHub-Repository; jede Git-URL eines Mirrors funktioniert auf dieselbe Weise (`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`). Claude Code nach der Installation neu starten. Um eine neue Version zu erhalten:

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

Um stattdessen einen Skill auf claude.ai hochzuladen, den Ordner zippen (zum Beispiel `skills/splunk-spl/` als `splunk-spl.zip`, wobei der Ordner `splunk-spl/` im Wurzelverzeichnis des Archivs liegt).

## Repository-Struktur

```
<skill-name>/
├── SKILL.md                Wird immer geladen, wenn die Skill auslöst. Kurz, Entscheidungsregeln.
├── references/*.md         Wird bei Bedarf geladen, eine Datei pro Problembereich.
├── scripts/                Ausführbare Hilfsskripte, falls vorhanden.
└── evals/evals.json        Testfälle.
```

Es gibt absichtlich keine Router- oder Index-Skill. Das Routing erfolgt ausschließlich
über die `description` jeder Skill.

## Eine Kundenumgebung verwenden

`splunk-env-template` ist eine Vorlage, keine direkt nutzbare Skill. Kopieren Sie sie nach
`splunk-env-<kunde>`, folgen Sie `COLLECT.md`, um die echten Index-Namen, Sourcetypes,
Felder und Besonderheiten dieser Plattform zu erfassen, und füllen Sie `SKILL.md` aus.
Füllen oder committen Sie niemals echte Kundendaten in `splunk-env-template` selbst.

## Mitwirken

Lesen Sie zuerst [AGENTS.md](./AGENTS.md) — es definiert die Grenzen zwischen den
Skills, die Schreibkonventionen sowie die Validierungs-/Packaging-Schritte, die vor
dem Einreichen einer Änderung auszuführen sind.
