# @splunk/stylelint-config — Reference

**npm**: `@splunk/stylelint-config`  
**Current version**: 5.0.0  
**Category**: Code Quality  
**Docs**: https://splunkui.splunk.com/Packages/stylelint-config/

## Description

Standardized StyleLint configuration for Splunk UI projects.  
Checks CSS/SCSS and styled-components consistency in Splunk apps.

## Installation

```bash
yarn add -D @splunk/stylelint-config stylelint
```

## .stylelintrc.js configuration

```js
module.exports = {
  extends: ['@splunk/stylelint-config'],
};
```

## .stylelintrc.json configuration

```json
{
  "extends": ["@splunk/stylelint-config"]
}
```

## Variants

```js
// Standard CSS / SCSS
{ "extends": ["@splunk/stylelint-config"] }

// For styled-components
{ "extends": ["@splunk/stylelint-config/styled"] }
```

## Script in package.json

```json
{
  "scripts": {
    "lint:css": "stylelint 'src/**/*.{css,scss}'",
    "lint:css:fix": "stylelint 'src/**/*.{css,scss}' --fix"
  }
}
```

## Main rules applied

- CSS property order (alphabetical or logical)
- No units on zero values (`0px` → `0`)
- Consistent quotes in values
- Valid selectors
- No magic-number colors (favors CSS variables)
- Splunk Enterprise browser compatibility

## .stylelintignore

```
node_modules/
dist/
build/
```
