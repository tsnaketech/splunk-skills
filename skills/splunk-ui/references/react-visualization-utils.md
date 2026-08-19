# @splunk/react-visualization-utils — Reference

**npm**: `@splunk/react-visualization-utils`  
**Current version**: 2.0.0  
**Category**: UI Components  
**Docs**: https://splunkui.splunk.com/Packages/react-visualization-utils/

## Description

Utilities for fetching, parsing, evaluating and manipulating React visualization props.
Provides the common helpers used by `@splunk/visualizations` and custom visualizations.

## Installation

```bash
yarn add @splunk/react-visualization-utils
```

## Main functions

### formatDataSource — Data normalization

```js
import { formatDataSource } from '@splunk/react-visualization-utils';

// Converts SearchJob results into a visualizations-compatible dataSource
const dataSource = formatDataSource(searchJobResults);
```

### getDataFromDataSource — Data extraction

```js
import { getDataFromDataSource } from '@splunk/react-visualization-utils';

const { fields, columns, rows } = getDataFromDataSource(dataSource);
// fields: [{ name: '_time' }, { name: 'count' }]
// columns: [['val1', 'val2'], ['10', '20']]
// rows: [['val1', '10'], ['val2', '20']]
```

### parseProps — Option validation and normalization

```js
import { parseProps } from '@splunk/react-visualization-utils';

// Validates and normalizes a visualization's options
const parsedOptions = parseProps(rawOptions, optionsSchema);
```

### getFieldsAndColumns — Structured data access

```js
import { getFieldsAndColumns } from '@splunk/react-visualization-utils';

function MyViz({ dataSources }) {
  const { fields, columns } = getFieldsAndColumns(dataSources.primary);

  const fieldNames = fields.map(f => f.name);
  const firstColumn = columns[0] || [];

  return (
    <ul>
      {firstColumn.map((val, i) => (
        <li key={i}>{val}</li>
      ))}
    </ul>
  );
}
```

## Building a custom visualization for the Dashboard Framework

```jsx
import { getFieldsAndColumns } from '@splunk/react-visualization-utils';

// UDF-compatible custom visualization
const MyCustomViz = ({ dataSources, options, width, height }) => {
  const { fields, columns } = getFieldsAndColumns(dataSources?.primary);

  if (!fields.length) {
    return <div>No data</div>;
  }

  return (
    <div style={{ width, height }}>
      {/* Custom rendering */}
      <pre>{JSON.stringify({ fields, columns }, null, 2)}</pre>
    </div>
  );
};

// Metadata required for registration in a preset
MyCustomViz.config = {
  dataContract: {
    requiredDataSources: [{ name: 'primary', description: 'Primary data' }],
  },
  optionsSchema: {
    // Option definitions via JSON Schema
  },
  key: 'custom.myViz',
  name: 'My Custom Visualization',
};

export default MyCustomViz;
```

## Registering in a Dashboard preset

```js
import { EnterpriseViewOnlyPreset } from '@splunk/dashboard-presets';
import MyCustomViz from './MyCustomViz';

export const MyPreset = {
  ...EnterpriseViewOnlyPreset,
  visualizations: {
    ...EnterpriseViewOnlyPreset.visualizations,
    [MyCustomViz.config.key]: MyCustomViz,
  },
};
```
