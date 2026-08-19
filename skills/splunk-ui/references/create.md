# @splunk/create — Reference

**npm**: `@splunk/create`  
**Current version**: 10.4.0  
**Category**: Toolkit / Scaffold  
**Docs**: https://splunkui.splunk.com/Packages/create/

## Description

CLI generator for Splunk projects — the `create-react-app` equivalent for Splunk apps.  
Creates a monorepo structure (yarn workspaces) with a React component and a Splunk app.

## Prerequisites

- Node.js (LTS version recommended)
- Yarn
- Splunk Enterprise installed locally with `$SPLUNK_HOME` set

## Generating a project

```bash
mkdir my-project && cd my-project
npx @splunk/create
```

### Questions asked during generation

1. **Type**: `Splunk App` (with a React page) or `React Component` (standalone)
2. **Splunk app name**: e.g. `MySplunkApp`
3. **React page name**: e.g. `MyPage`

## Generated structure (Splunk App)

```
my-project/
├── packages/
│   ├── my-splunk-app/                        ← Splunk app
│   │   └── src/main/resources/splunk/
│   │       └── default/
│   │           ├── app.conf
│   │           └── data/ui/
│   │               ├── nav/default.xml
│   │               └── views/my-page.xml
│   └── my-page/                              ← React component
│       ├── src/
│       │   ├── MyPage.jsx
│       │   └── index.jsx
│       ├── package.json
│       └── webpack.config.js
├── package.json                              ← workspaces: ["packages/*"]
└── yarn.lock
```

## Available scripts (project root)

```bash
yarn run setup          # Install + initial build
yarn start              # Start the watcher (rebuild on every change)
yarn run build          # Production build
yarn run test           # Run tests
yarn run lint           # ESLint + StyleLint
```

## Scripts in packages/my-splunk-app

```bash
yarn link:app           # Symlink into $SPLUNK_HOME/etc/apps/
yarn run build          # Build the Splunk app
```

## Development workflow

```bash
# 1. Initial setup
export SPLUNK_HOME=/opt/splunk
yarn run setup

# 2. Link the app to the local Splunk instance
cd packages/my-splunk-app
yarn link:app

# 3. Start Splunk
splunk restart

# 4. Start the watcher from the root
cd ../../
yarn start
# → http://localhost:8000 (inside Splunk)
# → http://localhost:8080 (standalone development mode)
```

> ⚠️ No hot-reload inside Splunk — refresh the page manually after each change.

## Standalone development mode

Develop without a running Splunk instance:

```bash
cd packages/my-page
yarn start:demo
# → http://localhost:8080
```

## Packaging for Splunkbase

```bash
yarn run package
# Produces a Splunkbase-ready .tar.gz in packages/my-splunk-app/
```

## Generated webpack.config.js

```js
const path = require('path');
const { merge } = require('webpack-merge');
const baseConfig = require('@splunk/webpack-configs/component.config').default;

module.exports = merge(baseConfig, {
  entry: {
    MyPage: path.join(__dirname, 'src/index.jsx'),
  },
  output: {
    path: path.join(__dirname, 'src/main/resources/splunk/default/data/ui/pages'),
  },
});
```

## Common fix — Webpack 5 + querystring

If the error `Module not found: Can't resolve 'querystring'` appears:

```bash
yarn add querystring-es3
```

```js
// webpack.config.js
module.exports = merge(baseConfig, {
  resolve: {
    fallback: {
      querystring: require.resolve('querystring-es3'),
    },
  },
});
```
