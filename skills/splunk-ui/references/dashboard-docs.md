# @splunk/dashboard-docs — Dashboard Framework (UDF) — Reference

**npm (docs)**: `@splunk/dashboard-docs`  
**Category**: Dashboard Framework (Toolkit)  
**Docs**: https://splunkui.splunk.com/Packages/dashboard-docs/

## Dashboard Framework packages

The Unified Dashboard Framework (UDF) is made up of several complementary packages:

| npm package | Description |
|-------------|-------------|
| `@splunk/dashboard-core` | Renders a dashboard from a JSON definition |
| `@splunk/dashboard-presets` | Ready-made presets (e.g. EnterpriseViewOnlyPreset) |
| `@splunk/dashboard-context` | Context and additional rendering components |
| `@splunk/dashboard-utils` | Shared framework utilities |
| `@splunk/visualization-context` | Context for visualizations |

## Installation

```bash
yarn add @splunk/dashboard-core @splunk/dashboard-presets @splunk/dashboard-context @splunk/visualization-context
```

## Concept: JSON dashboard definition

A UDF dashboard is defined by a JSON object:

```json
{
  "visualizations": {
    "viz_001": {
      "type": "splunk.line",
      "dataSources": { "primary": "ds_001" },
      "options": {
        "xAxisTitleText": "Time"
      }
    }
  },
  "dataSources": {
    "ds_001": {
      "type": "ds.search",
      "options": {
        "query": "index=_internal | timechart count",
        "queryParameters": { "earliest": "-24h", "latest": "now" }
      }
    }
  },
  "layout": {
    "type": "absolute",
    "options": { "width": 1440, "height": 960 },
    "structure": [
      {
        "item": "viz_001",
        "type": "block",
        "position": { "x": 0, "y": 0, "w": 600, "h": 300 }
      }
    ]
  }
}
```

## Usage in React

```jsx
import DashboardCore from '@splunk/dashboard-core';
import { EnterpriseViewOnlyPreset } from '@splunk/dashboard-presets';
import DashboardContextProvider from '@splunk/dashboard-context';
import SplunkThemeProvider from '@splunk/themes/SplunkThemeProvider';
import dashboardDefinition from './dashboard.json';

function MyDashboard() {
  return (
    <SplunkThemeProvider family="enterprise" density="comfortable" colorScheme="dark">
      <DashboardContextProvider>
        <DashboardCore
          definition={dashboardDefinition}
          preset={EnterpriseViewOnlyPreset}
          width={1440}
          height={960}
        />
      </DashboardContextProvider>
    </SplunkThemeProvider>
  );
}
```

## Available presets

| Preset | Usage |
|--------|-------|
| `EnterpriseViewOnlyPreset` | Read-only dashboard with Enterprise components |
| `EnterprisePreset` | Full dashboard (editor included) |

Create a custom preset to add custom visualizations:

```js
import { EnterpriseViewOnlyPreset } from '@splunk/dashboard-presets';
import MyCustomViz from './MyCustomViz';

const CustomPreset = {
  ...EnterpriseViewOnlyPreset,
  visualizations: {
    ...EnterpriseViewOnlyPreset.visualizations,
    'custom.myViz': MyCustomViz,
  },
};
```

## DataSource types

| Type | Description |
|------|-------------|
| `ds.search` | Splunk SPL search |
| `ds.savedSearch` | Saved search |
| `ds.inputchange` | Source bound to a dashboard input |
| `ds.chain` | Chained sources |

## Built-in visualization types

```
splunk.line        splunk.area        splunk.bar
splunk.column      splunk.pie         splunk.scatter
splunk.bubble      splunk.singlevalue splunk.singlevalueicon
splunk.singlevalueradial               splunk.table
splunk.choropleth  splunk.choropleth.svg
splunk.punchcard   splunk.sankey      splunk.parallelcoordinates
splunk.map         splunk.fillergauge splunk.markergauge
splunk.linkgraph   splunk.eventsviewer
```

## Layout types

| Type | Description |
|------|-------------|
| `absolute` | Absolute positioning (x, y, w, h) — Dashboard Studio style |
| `grid` | Responsive grid |

## Dashboard inputs

```json
{
  "inputs": {
    "input_001": {
      "type": "input.timerange",
      "options": {
        "defaultValue": "-24h,now",
        "token": "time_token"
      }
    }
  }
}
```

## UDF vs Dashboard Studio

| Aspect | Dashboard Studio | UDF (React) |
|--------|-----------------|-------------|
| Visual editor | ✅ | ❌ |
| PDF/PNG export | ✅ | ❌ |
| Custom components | Limited | ✅ Full |
| Complex interactions | Limited | ✅ Full |
| External API calls | ❌ | ✅ |
| Layout control | Via UI | ✅ Total |

> An app can combine both approaches — UDF pages + Dashboard Studio + Classic Dashboards.

## Webpack plugin for extensions

```bash
yarn add -D @splunk/dashboard-extension-webpack-plugin
```

```js
// webpack.config.js
const DashboardExtensionWebpackPlugin = require('@splunk/dashboard-extension-webpack-plugin');

module.exports = merge(baseConfig, {
  plugins: [
    new DashboardExtensionWebpackPlugin(),
  ],
});
```
