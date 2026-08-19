# @splunk/webpack-configs — Reference

**npm**: `@splunk/webpack-configs`  
**Current version**: 7.0.3  
**Category**: Build Tools  
**Docs**: https://splunkui.splunk.com/Packages/webpack-configs/

## Description

Preconfigured, standardized Webpack configurations for Splunk UI apps and components.  
Handles automatically: styled-components (`SC_ATTR`), Babel, loaders, and Splunk specifics.

## Installation

```bash
yarn add -D @splunk/webpack-configs
```

## Available configurations

| Config | Path | Usage |
|--------|------|-------|
| Component | `@splunk/webpack-configs/component.config` | Standalone React component |
| App | `@splunk/webpack-configs/app.config` | Full Splunk application |

## Usage — component configuration

```js
// webpack.config.js
const path = require('path');
const { merge } = require('webpack-merge');
const baseConfig = require('@splunk/webpack-configs/component.config').default;

module.exports = merge(baseConfig, {
  entry: {
    MyComponent: path.join(__dirname, 'src/index.jsx'),
  },
  output: {
    path: path.join(__dirname, 'dist'),
    filename: '[name].js',
    library: '[name]',
    libraryTarget: 'umd',
  },
});
```

## Usage — Splunk app (embedded React page)

```js
// webpack.config.js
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

## What baseConfig sets up automatically

- **Babel** via `@splunk/babel-preset` — JS/JSX/TypeScript transpilation
- **styled-components SC_ATTR** — avoids style conflicts between instances
- **CSS/SCSS loaders** — style handling
- **Source maps** in development
- **Minification** in production (`NODE_ENV=production`)
- **Extension resolution**: `.js`, `.jsx`, `.ts`, `.tsx`

## Production build

```bash
NODE_ENV=production webpack --config webpack.config.js
```

Or in `package.json`:

```json
{
  "scripts": {
    "build": "cross-env NODE_ENV=production webpack",
    "start": "webpack --watch"
  }
}
```

## Adding Webpack 5 polyfills

```js
// For @splunk/splunk-utils (querystring required)
module.exports = merge(baseConfig, {
  resolve: {
    fallback: {
      querystring: require.resolve('querystring-es3'),
    },
  },
});
```

## Deduplicating @splunk/react-ui (forced version)

```js
module.exports = merge(baseConfig, {
  resolve: {
    alias: {
      '@splunk/react-ui': require.resolve('@splunk/react-ui'),
      'react': require.resolve('react'),
      'react-dom': require.resolve('react-dom'),
      'styled-components': require.resolve('styled-components'),
    },
  },
});
```

## Demo mode (standalone development)

`@splunk/create` generates a demo config automatically:

```js
// demo/webpack.standalone.config.js — generated automatically
// Runs a dev server without a Splunk instance
```

```bash
webpack serve --config demo/webpack.standalone.config.js --port 8080
```
