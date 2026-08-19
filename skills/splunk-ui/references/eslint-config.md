# @splunk/eslint-config — Reference

**npm**: `@splunk/eslint-config`  
**Current version**: 5.1.0  
**Category**: Code Quality  
**Docs**: https://splunkui.splunk.com/Packages/eslint-config/

## Description

Standardized ESLint configuration for Splunk UI projects.  
Based on Airbnb with Splunk-specific adjustments.

## Installation

```bash
yarn add -D @splunk/eslint-config eslint
```

## .eslintrc.js configuration

```js
module.exports = {
  extends: ['@splunk/eslint-config'],
};
```

## .eslintrc.json configuration

```json
{
  "extends": ["@splunk/eslint-config"]
}
```

## Available variants

```js
// Base config (JS + React)
{ "extends": ["@splunk/eslint-config"] }

// With TypeScript
{ "extends": ["@splunk/eslint-config/typescript"] }

// For test files (Jest)
{ "extends": ["@splunk/eslint-config/jest"] }
```

## Script in package.json

```json
{
  "scripts": {
    "lint": "eslint src --ext .js,.jsx,.ts,.tsx",
    "lint:fix": "eslint src --ext .js,.jsx,.ts,.tsx --fix"
  }
}
```

## Main rules applied

- Airbnb rules (strict base)
- Import order and module resolution
- React Hooks rules (`react-hooks/rules-of-hooks`, `react-hooks/exhaustive-deps`)
- jsx-a11y accessibility
- No `console.log` in production (warning)
- Props destructuring
- Prefer `const` over `let`

## Disabling rules locally

```js
// Disable a rule for one line
const x = require('module'); // eslint-disable-line import/no-commonjs

// Disable for a block
/* eslint-disable no-console */
console.log('debug');
/* eslint-enable no-console */
```

## .eslintignore

```
node_modules/
dist/
build/
coverage/
*.config.js
```
