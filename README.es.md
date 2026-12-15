# Splunk Skills

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [한국어](./README.ko.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

Una colección de [Agent Skills](https://www.anthropic.com/news/skills) para trabajar
con Splunk — SPL, regex y extracción de campos, administración de la plataforma,
diagnóstico de incidentes, desarrollo de add-ons (TA) con el framework UCC, el Design System Splunk UI,
búsquedas en vivo de solo lectura, la conversión a Dashboard Studio, y
visualizaciones personalizadas con páginas de setup.

Las skills se cargan automáticamente cuando su `description` coincide con lo que se
pide — no hay ningún comando que ejecutar ni skill que elegir a mano. Haz una
pregunta sobre Splunk y la skill pertinente se activa por sí sola.

## Skills

| Skill | Úsala para |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | Escribir, revisar, depurar y optimizar búsquedas SPL |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`, extracciones de campos, `props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | Administración de la plataforma en régimen estable: despliegue, retención, capacidad, auth |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | Diagnosticar una plataforma caída o degradada mediante los índices internos |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | Construir Technology Add-ons (TA) con el framework UCC |
| [`splunk-ui`](./skills/splunk-ui) | Construir apps React y dashboards con el Design System `@splunk/*` |
| [`splunk-live-search`](./skills/splunk-live-search) | Ejecutar búsquedas y lecturas REST de solo lectura en una instancia, mediante la API |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Convertir dashboards Simple XML a Dashboard Studio, con un informe de lo que no se convirtió |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Visualizaciones personalizadas de Dashboard Studio y páginas de setup, empaquetadas en una app |
| [`splunk-env-template`](./skills/splunk-env-template) | Plantilla a copiar por cliente/entorno, documentando los nombres reales de índices, sourcetypes y particularidades |

Los límites entre skills — p. ej. `rex` pertenece a `splunk-regex` y no a
`splunk-spl`, "ops" es régimen estable mientras que "troubleshooting" es respuesta a
incidentes — son deliberados y están documentados en [AGENTS.md](./AGENTS.md).

## Instalar en Claude Code

El repositorio es un marketplace de plugins (`.claude-plugin/marketplace.json`) que contiene un único plugin, `splunk-skills`, con las nueve skills indicadas arriba (`splunk-env-template` no se incluye: se copia por entorno, ver más abajo).

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills` es el repositorio de GitHub; cualquier URL Git de un espejo funciona igual (`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`). Reiniciar Claude Code tras la instalación. Para obtener una nueva versión:

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

Para subir una skill a claude.ai en su lugar, comprimir su carpeta en un zip (por ejemplo `skills/splunk-spl/` como `splunk-spl.zip`, con la carpeta `splunk-spl/` en la raíz del archivo).

## Estructura del repositorio

```
<nombre-de-la-skill>/
├── SKILL.md                Se carga siempre que la skill se activa. Corto, reglas de decisión.
├── references/*.md         Se carga bajo demanda, un archivo por área de problema.
├── scripts/                Scripts ejecutables, si los hay.
└── evals/evals.json        Casos de prueba.
```

No existe deliberadamente ninguna skill router o índice. El enrutamiento ocurre
enteramente a través de la `description` de cada skill.

## Usar un entorno de cliente

`splunk-env-template` es una plantilla, no una skill utilizable tal cual. Cópiala a
`splunk-env-<cliente>`, sigue `COLLECT.md` para recoger los nombres reales de
índices, sourcetypes, campos y particularidades de esa plataforma, y completa
`SKILL.md`. Nunca rellenes ni hagas commit de datos reales de cliente dentro de
`splunk-env-template` en sí.

## Contribuir

Lee primero [AGENTS.md](./AGENTS.md) — define los límites entre skills, las
convenciones de escritura y los pasos de validación/empaquetado que hay que
ejecutar antes de enviar un cambio.
