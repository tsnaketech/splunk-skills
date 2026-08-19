---
name: splunk-ui
description: >
  Expert guide for developing Splunk applications using the Splunk UI Design System
  (@splunk/* packages). Use this skill whenever the user mentions Splunk app development,
  Splunk UI, @splunk/react-ui, @splunk/create, @splunk/visualizations, @splunk/themes,
  SplunkThemeProvider, Dashboard Framework, @splunk/splunk-utils, @splunk/search-job,
  or any @splunk/* npm package. Also trigger for questions about building custom Splunk
  dashboards, custom Splunk apps with React, or integrating React components into
  Splunk Enterprise/Cloud. Always use this skill before writing any Splunk UI code —
  it contains critical patterns, known pitfalls, and correct import paths.
---

# Splunk UI Design System — Skill Guide

## Overview

The **Splunk UI Design System** (SUIT) is the official suite of npm packages under the
`@splunk/*` scope for building Splunk applications with React. It powers Dashboard Studio,
ITSI and Splunk Enterprise Security.

**Reference site**: https://splunkui.splunk.com/Packages  
**Current version**: `@splunk/react-ui` v5.x (active), v4.x (maintenance only)

---

## Package categories

### 🎨 Design System
| Package | npm | Description |
|---------|-----|-------------|
| Splunk UI MCP | `@splunk/splunk-ui-mcp` | MCP server for the Design System |
| React UI | `@splunk/react-ui` | **Core library** of React components |
| Themes | `@splunk/themes` | Theme variables and mixins |

### 🛠️ Toolkit / Scaffold
| Package | npm | Description |
|---------|-----|-------------|
| Create | `@splunk/create` | CLI generator for Splunk projects |
| Babel Preset | `@splunk/babel-preset` | Babel config for Splunk apps |
| Webpack Configs | `@splunk/webpack-configs` | Preconfigured Webpack setup |

### 📊 Dashboard Framework
| Package | npm | Description |
|---------|-----|-------------|
| Splunk Dashboard Framework | `@splunk/dashboard-docs` | UDF — renders JSON dashboards |
| Visualizations | `@splunk/visualizations` | Visualization components (20+ types) |
| Dashboard Extension Webpack Plugin | `@splunk/dashboard-extension-webpack-plugin` | Webpack plugin for dashboard extensions |

### 🧩 UI Components
| Package | npm | Description |
|---------|-----|-------------|
| React Icons | `@splunk/react-icons` | Splunk icon collection |
| React Page | `@splunk/react-page` | Integration into the Splunk Enterprise layout |
| React Visualization Utils | `@splunk/react-visualization-utils` | Utilities for React visualizations |
| Events Viewer | `@splunk/react-events-viewer` | Events Viewer components |
| Field Summary | `@splunk/react-field-summary` | Field Summary component |
| Time Range Picker | `@splunk/react-time-range` | Time range selector |
| Search | `@splunk/react-search` | Splunk search component |
| React Sparkline *(deprecated)* | `@splunk/react-sparkline` | Sparkline charts |
| React Toast Notifications *(deprecated)* | `@splunk/react-toast-notifications` | Toast notifications |

### 🔧 Utilities
| Package | npm | Description |
|---------|-----|-------------|
| Splunk Utils | `@splunk/splunk-utils` | Utilities for interacting with Splunk Enterprise |
| SearchJob | `@splunk/search-job` | Class for creating/managing search jobs |
| Time Range Utils | `@splunk/time-range-utils` | Time range manipulation utilities |
| UI Utils | `@splunk/ui-utils` | Common UI utilities |
| Moment | `@splunk/moment` | Moment.js plugins for Splunk timezones |

### ✅ Code Quality
| Package | npm | Description |
|---------|-----|-------------|
| ESLint Config | `@splunk/eslint-config` | Standardized ESLint config |
| StyleLint Config | `@splunk/stylelint-config` | Standardized StyleLint config |

---

## Anatomy of a Splunk UI app

```
my-splunk-project/           ← monorepo root (yarn workspaces)
├── packages/
│   ├── my-splunk-app/       ← Splunk app (.conf, default/, appserver/)
│   │   └── src/main/resources/splunk/
│   │       ├── default/
│   │       │   ├── app.conf
│   │       │   └── data/ui/
│   │       │       ├── nav/default.xml
│   │       │       └── views/my-page.xml
│   └── my-page/             ← React component
│       ├── src/
│       │   └── MyPage.jsx
│       ├── package.json
│       └── webpack.config.js
├── package.json             ← workspaces: ["packages/*"]
└── yarn.lock
```

---

## Base pattern — SplunkThemeProvider

**ALWAYS** wrap the application in `SplunkThemeProvider`:

```jsx
import SplunkThemeProvider from '@splunk/themes/SplunkThemeProvider';
import layout from '@splunk/react-page';
import MyPage from './MyPage';

layout(
  <SplunkThemeProvider family="enterprise" density="comfortable" colorScheme="dark">
    <MyPage />
  </SplunkThemeProvider>,
  { pageTitle: 'My Page', layout: 'fixed' }
);
```

`SplunkThemeProvider` props:
- `family`: `"enterprise"` (default) | `"prisma"`
- `density`: `"comfortable"` | `"compact"`
- `colorScheme`: `"dark"` | `"light"`

Automatic system theme detection:
```jsx
colorScheme={window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'}
```

---

## Critical pitfalls to avoid

### 1. Multiple instances of @splunk/react-ui
```js
// ❌ Never mix versions in the same bundle
// ✅ Force a single version via a webpack alias
resolve: { alias: { '@splunk/react-ui': require.resolve('@splunk/react-ui') } }
```

### 2. Webpack 5 + querystring polyfill
```js
// webpack.config.js — required with @splunk/splunk-utils
resolve: {
  fallback: { querystring: require.resolve('querystring-es3') }
}
```

### 3. Dependency version — major only
```json
// ✅ Correct
"@splunk/react-ui": "^5.0"
// ❌ Incorrect — a minor-pinned range creates duplicates
"@splunk/react-ui": "~5.0"
```

### 4. styled-components deduplication
```js
// @splunk/webpack-configs enables this automatically via SC_ATTR
// If configuring manually:
plugins: [new webpack.DefinePlugin({ SC_ATTR: JSON.stringify('data-styled-splunk') })]
```

---

## Quick start with @splunk/create

```bash
mkdir my-project && cd my-project
npx @splunk/create
# Choose: Splunk App or React Component
# then:
export SPLUNK_HOME=/opt/splunk
yarn run setup
cd packages/my-splunk-app && yarn link:app
yarn start
```

---

## Reference files

Read the matching reference file BEFORE writing any code:

| Need | File |
|--------|---------|
| UI components (Button, Table, Select…) | `references/react-ui.md` |
| Theming and design tokens | `references/themes.md` |
| Dashboard Framework (UDF) | `references/dashboard-docs.md` |
| Visualizations (charts, maps…) | `references/visualizations.md` |
| Scaffolding and build | `references/create.md` · `references/webpack-configs.md` · `references/babel-preset.md` |
| Splunk integration (search, utils) | `references/splunk-utils.md` · `references/search-job.md` · `references/react-search.md` |
| Splunk Enterprise layout | `references/react-page.md` |
| Icons | `references/react-icons.md` |
| Time range picker | `references/react-time-range.md` · `references/time-range-utils.md` |
| UI utilities | `references/ui-utils.md` · `references/moment.md` · `references/react-visualization-utils.md` |
| Specialized components | `references/react-events-viewer.md` · `references/react-field-summary.md` |
| Code quality | `references/eslint-config.md` · `references/stylelint-config.md` |
| MCP server | `references/splunk-ui-mcp.md` |
| Deprecated packages | `references/deprecated.md` |
