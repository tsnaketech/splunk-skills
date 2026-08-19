# @splunk/react-events-viewer — Reference

**npm**: `@splunk/react-events-viewer`  
**Current version**: 28.5.3  
**Category**: UI Components  
**Docs**: https://splunkui.splunk.com/Packages/react-events-viewer/

## Description

React components for displaying Splunk events in an interface similar to the
Splunk Enterprise events viewer. Supports event expansion, fields, tags and
contextual actions.

## Installation

```bash
yarn add @splunk/react-events-viewer
```

## Basic usage

```jsx
import EventsViewer from '@splunk/react-events-viewer';

function MyEventsView({ searchResults }) {
  return (
    <EventsViewer
      dataSources={{ primary: searchResults }}
      options={{
        rowNumbers: true,
        wrap: false,
        maxLines: 10,
      }}
    />
  );
}
```

## Main props

| Prop | Type | Description |
|------|------|-------------|
| `dataSources` | object | `{ primary: DataSource }` — search results |
| `options` | object | Display options |
| `width` | number | Width in pixels |
| `height` | number | Height in pixels |

## Display options

| Option | Type | Default | Description |
|--------|------|--------|-------------|
| `rowNumbers` | boolean | `false` | Shows row numbers |
| `wrap` | boolean | `false` | Automatic line wrapping |
| `maxLines` | number | `5` | Max lines per event before expansion |
| `drilldown` | string | `'none'` | Drilldown mode: `'none'` \| `'row'` \| `'cell'` |
| `fields` | string[] | `[]` | Fields to display as columns |
| `count` | number | `100` | Number of events to display |

## Integration with SearchJob

```jsx
import EventsViewer from '@splunk/react-events-viewer';
import SearchJob from '@splunk/search-job';
import WaitSpinner from '@splunk/react-ui/WaitSpinner';
import { useState, useEffect } from 'react';

function LiveEventsViewer({ query }) {
  const [dataSource, setDataSource] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const job = SearchJob.create({
      search: query,
      earliest_time: '-15m',
      latest_time: 'now',
    });

    const sub = job.getResults({ count: 100 }).subscribe(results => {
      setDataSource({ data: results });
      setLoading(false);
    });

    return () => {
      sub.unsubscribe();
      job.cancel();
    };
  }, [query]);

  if (loading) return <WaitSpinner />;

  return (
    <EventsViewer
      dataSources={{ primary: dataSource }}
      options={{
        rowNumbers: true,
        wrap: true,
        maxLines: 5,
        drilldown: 'row',
      }}
    />
  );
}
```

## Usage in the Dashboard Framework (UDF)

In a JSON dashboard definition:
```json
{
  "visualizations": {
    "viz_events": {
      "type": "splunk.eventsviewer",
      "dataSources": { "primary": "ds_search" },
      "options": {
        "rowNumbers": true,
        "count": 50
      }
    }
  }
}
```
