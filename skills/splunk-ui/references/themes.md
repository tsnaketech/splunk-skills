# @splunk/themes — Reference

**npm**: `@splunk/themes`  
**Current version**: 1.7.0  
**Category**: Design System  
**Docs**: https://splunkui.splunk.com/Packages/themes/

## Description

Collection of CSS variables and mixins defining the Splunk design language.  
Provides `SplunkThemeProvider`, the mandatory root component for any Splunk UI app.

## Installation

```bash
yarn add @splunk/themes
```

## SplunkThemeProvider — mandatory usage

**Every Splunk UI application MUST be wrapped in `SplunkThemeProvider`.**

```jsx
import SplunkThemeProvider from '@splunk/themes/SplunkThemeProvider';

<SplunkThemeProvider family="enterprise" density="comfortable" colorScheme="dark">
  <MyApp />
</SplunkThemeProvider>
```

## SplunkThemeProvider props

| Prop | Type | Values | Default | Description |
|------|------|---------|--------|-------------|
| `family` | string | `"enterprise"` \| `"prisma"` | `"enterprise"` | Theme family |
| `density` | string | `"comfortable"` \| `"compact"` | `"comfortable"` | Display density |
| `colorScheme` | string | `"dark"` \| `"light"` | `"dark"` | Color scheme |

## Theme families

### enterprise
Standard Splunk Enterprise/Cloud theme. The most commonly used family for Splunk apps.
- Fonts: Splunk Platform Sans (alias Proxima Nova), Splunk Platform Mono (alias Inconsolata)

### prisma
Modern theme — used in newer Splunk interfaces.

## Densities

- `comfortable`: generous spacing, optimal readability
- `compact`: reduced spacing, more information on screen

## Automatic system theme detection

```jsx
import SplunkThemeProvider from '@splunk/themes/SplunkThemeProvider';
import layout from '@splunk/react-page';

const prefersDark = window.matchMedia?.('(prefers-color-scheme: dark)').matches;

layout(
  <SplunkThemeProvider
    family="enterprise"
    density="comfortable"
    colorScheme={prefersDark ? 'dark' : 'light'}
  >
    <MyApp />
  </SplunkThemeProvider>
);
```

## CSS variables (design tokens)

CSS variables are injected by `SplunkThemeProvider` and available in styles:

```css
/* Colors */
var(--color-background)
var(--color-background-section)
var(--color-text)
var(--color-text-secondary)
var(--color-accent)
var(--color-border)

/* Typography */
var(--font-family)
var(--font-size)
var(--font-size-small)
var(--font-size-large)
var(--font-weight-bold)
var(--line-height)

/* Spacing */
var(--spacing-quarter)    /* ~4px */
var(--spacing-half)       /* ~8px */
var(--spacing)            /* ~16px */
var(--spacing-double)     /* ~32px */

/* Z-index */
var(--zindex-modal)
var(--zindex-popover)
var(--zindex-tooltip)
```

## Usage with styled-components

```jsx
import styled from 'styled-components';

const MyDiv = styled.div`
  background: var(--color-background-section);
  color: var(--color-text);
  padding: var(--spacing);
  border: 1px solid var(--color-border);
  border-radius: var(--border-radius);
`;
```

## Fonts — declaration required

Fonts are NOT bundled. Declare `@font-face`:

```css
@font-face {
  font-family: 'Proxima Nova';
  src: url('/path/to/proxima-nova.woff2') format('woff2');
}

/* Fallback stack (if no Proxima Nova license) */
body {
  font-family: 'Splunk Platform Sans', 'Proxima Nova', Roboto, 'Helvetica Neue', Arial, sans-serif;
}
```

> ⚠️ Obtain the required licenses for Proxima Nova and Inconsolata before using them in production.

## Integration with @splunk/webpack-configs

`@splunk/webpack-configs` automatically configures `SC_ATTR` for styled-components,
avoiding style conflicts between multiple instances:

```js
// webpack.config.js
const baseConfig = require('@splunk/webpack-configs/component.config').default;
const { merge } = require('webpack-merge');

module.exports = merge(baseConfig, {
  // your additional config
});
```
