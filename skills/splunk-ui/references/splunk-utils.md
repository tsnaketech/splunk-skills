# @splunk/splunk-utils — Reference

**npm**: `@splunk/splunk-utils`  
**Current version**: 3.4.0  
**Category**: Utilities  
**Docs**: https://splunkui.splunk.com/Packages/splunk-utils/

## Description

Collection of utilities for interacting with Splunk Enterprise from a React app.  
Provides helpers for URLs, authentication, tokens, and Splunk API calls.

## Installation

```bash
yarn add @splunk/splunk-utils
```

> ⚠️ **Webpack 5**: requires a `querystring` polyfill:
> ```bash
> yarn add querystring-es3
> ```
> ```js
> // webpack.config.js
> resolve: { fallback: { querystring: require.resolve('querystring-es3') } }
> ```

## Main modules

### URL utilities

```js
import { createURL } from '@splunk/splunk-utils/url';

// Build a Splunk URL relative to the current context
const url = createURL('search/jobs');
// → /en-US/splunkd/__raw/search/jobs

// URL with namespace
const url = createURL('saved/searches', {
  app: 'my-app',
  owner: 'admin',
});
```

### Config utilities

```js
import { getConfig } from '@splunk/splunk-utils/config';

// Read the current Splunk configuration
const app = getConfig('app');         // current app name
const username = getConfig('username'); // logged-in user
const locale = getConfig('locale');    // active locale
const root = getConfig('root');        // Splunk root URL
```

### Authentication / CSRF token

```js
import { getDefaultFetchInit } from '@splunk/splunk-utils/fetch';

// Headers with CSRF token for fetch requests
const init = getDefaultFetchInit();
// → { headers: { 'X-Splunk-Form-Key': '...', 'X-Requested-With': 'XMLHttpRequest' } }

const response = await fetch(createURL('saved/searches'), {
  ...getDefaultFetchInit(),
  method: 'GET',
});
const data = await response.json();
```

### Full example — Splunk REST API call

```js
import { createURL } from '@splunk/splunk-utils/url';
import { getDefaultFetchInit } from '@splunk/splunk-utils/fetch';

async function getSavedSearches(app) {
  const url = createURL(`saved/searches`, {
    app,
    output_mode: 'json',
    count: 100,
  });

  const response = await fetch(url, {
    ...getDefaultFetchInit(),
    method: 'GET',
  });

  if (!response.ok) {
    throw new Error(`Splunk API error: ${response.status}`);
  }

  const { entry } = await response.json();
  return entry;
}
```

### getCurrentApp

```js
import { getCurrentApp } from '@splunk/splunk-utils/config';

const appName = getCurrentApp(); // e.g. "my-splunk-app"
```

### Token helpers

```js
import { getCSRFToken } from '@splunk/splunk-utils/csrf';

const token = getCSRFToken();
// Used automatically by getDefaultFetchInit()
```

## Available modules

| Module | Import | Description |
|--------|--------|-------------|
| URL builder | `@splunk/splunk-utils/url` | Builds context-aware Splunk URLs |
| Config | `@splunk/splunk-utils/config` | Reads the Splunk config |
| Fetch | `@splunk/splunk-utils/fetch` | Fetch headers with Splunk auth |
| CSRF | `@splunk/splunk-utils/csrf` | CSRF token for requests |
| Build | `@splunk/splunk-utils/build` | Splunk build info |
| Localization | `@splunk/splunk-utils/i18n` | Internationalization utilities |

## Common pitfall — Webpack 5

```
ERROR in ../../node_modules/@splunk/splunk-utils/url.js
Module not found: Error: Can't resolve 'querystring'
```

**Fix**:
```bash
yarn add querystring-es3
```
```js
// webpack.config.js
resolve: {
  fallback: { querystring: require.resolve('querystring-es3') }
}
```
