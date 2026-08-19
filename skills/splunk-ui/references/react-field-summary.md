# @splunk/react-field-summary — Reference

**npm**: `@splunk/react-field-summary`  
**Current version**: 28.5.3  
**Category**: UI Components  
**Docs**: https://splunkui.splunk.com/Packages/react-field-summary/

## Description

React component displaying a summary of the fields in a Splunk search result,
similar to the "Fields" panel in Splunk Enterprise Search. Shows value
distribution and statistics, and allows field selection.

## Installation

```bash
yarn add @splunk/react-field-summary
```

## Basic usage

```jsx
import FieldSummary from '@splunk/react-field-summary';

function MyFieldSummary({ searchResults }) {
  return (
    <FieldSummary
      dataSources={{ primary: searchResults }}
    />
  );
}
```

## Main props

| Prop | Type | Description |
|------|------|-------------|
| `dataSources` | object | `{ primary: DataSource }` — search results |
| `onFieldClick` | function | Callback on field click `(fieldName) => void` |
| `selectedFields` | string[] | Currently selected fields |
| `onSelectedFieldsChange` | function | Selection change callback |

## Integration with SearchJob

```jsx
import FieldSummary from '@splunk/react-field-summary';
import SearchJob from '@splunk/search-job';
import { useState, useEffect } from 'react';

function SearchWithFieldSummary({ query }) {
  const [dataSource, setDataSource] = useState(null);
  const [selectedFields, setSelectedFields] = useState([]);

  useEffect(() => {
    const job = SearchJob.create({
      search: query,
      earliest_time: '-1h',
      latest_time: 'now',
    });

    job.getResults({ count: 1000 }).subscribe(results => {
      setDataSource({ data: results });
    });

    return () => job.cancel();
  }, [query]);

  return (
    <div style={{ display: 'flex', gap: '16px' }}>
      <FieldSummary
        dataSources={{ primary: dataSource }}
        selectedFields={selectedFields}
        onSelectedFieldsChange={(e, { value }) => setSelectedFields(value)}
        onFieldClick={(fieldName) => {
          console.log('Selected field:', fieldName);
        }}
      />
    </div>
  );
}
```

## Usage in the Dashboard Framework (UDF)

```json
{
  "visualizations": {
    "viz_fields": {
      "type": "splunk.fieldsummary",
      "dataSources": { "primary": "ds_search" }
    }
  }
}
```
