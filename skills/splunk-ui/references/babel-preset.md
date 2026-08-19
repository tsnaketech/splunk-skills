# @splunk/babel-preset — Reference

**npm**: `@splunk/babel-preset`  
**Current version**: 4.0.0  
**Category**: Build Tools  
**Docs**: https://splunkui.splunk.com/Packages/babel-preset/

## Description

Standardized Babel preset for transpiling JavaScript/JSX/TypeScript code  
in Splunk UI projects. Targets the browsers supported by Splunk Enterprise.

## Installation

```bash
yarn add -D @splunk/babel-preset
```

> ⚠️ Usually installed automatically via `@splunk/webpack-configs`. Manual installation is rare.

## Usage in .babelrc

```json
{
  "presets": ["@splunk/babel-preset"]
}
```

## Or in babel.config.js

```js
module.exports = {
  presets: ['@splunk/babel-preset'],
};
```

## What this preset configures

- **@babel/preset-env**: ES6+ → ES5 transpilation with the Splunk browserslist
- **@babel/preset-react**: JSX transpilation
- **@babel/preset-typescript**: TypeScript support (optional)
- **babel-plugin-transform-imports**: import optimization (tree-shaking)
- Polyfills targeted at the browsers supported by Splunk Enterprise

## Splunk Enterprise browserslist

The targeted browsers match the versions supported by Splunk Enterprise:
- Chrome (latest versions)
- Firefox (latest versions)
- Safari (latest versions)
- Edge (latest versions)

## Usage with @splunk/webpack-configs

`@splunk/webpack-configs` already includes `@splunk/babel-preset` in its loaders.  
**No need to configure Babel separately when webpack-configs is used.**

```js
// webpack.config.js — babel-preset included automatically
const baseConfig = require('@splunk/webpack-configs/component.config').default;
```

## TypeScript configuration

```json
// tsconfig.json
{
  "compilerOptions": {
    "target": "ES6",
    "module": "ESNext",
    "jsx": "react",
    "moduleResolution": "node",
    "strict": true
  }
}
```
