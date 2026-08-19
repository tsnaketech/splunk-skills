# @splunk/visualizations — Reference

**npm**: `@splunk/visualizations`  
**Current version**: 28.5.3  
**Category**: Toolkit / Dashboard Framework  
**Docs**: https://splunkui.splunk.com/Packages/visualizations/

## Description

Library of React visualization components built on Highcharts and D3.js.  
Usable directly in a React app or through the Dashboard Framework (UDF).

## Installation

```bash
yarn add @splunk/visualizations
```

## Direct usage (without the Dashboard Framework)

```jsx
import Line from '@splunk/visualizations/Line';

function MyChart({ dataSource }) {
  return (
    <Line
      width={600}
      height={400}
      dataSources={{ primary: dataSource }}
    />
  );
}
```

## Available components

### Time-series charts
| Component | Import | UDF type |
|-----------|--------|----------|
| `Line` | `@splunk/visualizations/Line` | `splunk.line` |
| `Area` | `@splunk/visualizations/Area` | `splunk.area` |
| `Column` | `@splunk/visualizations/Column` | `splunk.column` |
| `Bar` | `@splunk/visualizations/Bar` | `splunk.bar` |

### Categorical charts
| Component | Import | UDF type |
|-----------|--------|----------|
| `Pie` | `@splunk/visualizations/Pie` | `splunk.pie` |
| `Punchcard` | `@splunk/visualizations/Punchcard` | `splunk.punchcard` |
| `Sankey` | `@splunk/visualizations/Sankey` | `splunk.sankey` |
| `ParallelCoordinates` | `@splunk/visualizations/ParallelCoordinates` | `splunk.parallelcoordinates` |

### Correlation
| Component | Import | UDF type |
|-----------|--------|----------|
| `Scatter` | `@splunk/visualizations/Scatter` | `splunk.scatter` |
| `Bubble` | `@splunk/visualizations/Bubble` | `splunk.bubble` |

### Single Value
| Component | Import | UDF type |
|-----------|--------|----------|
| `SingleValue` | `@splunk/visualizations/SingleValue` | `splunk.singlevalue` |
| `SingleValueIcon` | `@splunk/visualizations/SingleValueIcon` | `splunk.singlevalueicon` |
| `SingleValueRadial` | `@splunk/visualizations/SingleValueRadial` | `splunk.singlevalueradial` |

### Gauges
| Component | Import | UDF type |
|-----------|--------|----------|
| `FillerGauge` | `@splunk/visualizations/FillerGauge` | `splunk.fillergauge` |
| `MarkerGauge` | `@splunk/visualizations/MarkerGauge` | `splunk.markergauge` |

### Geospatial
| Component | Import | UDF type |
|-----------|--------|----------|
| `ChoroplethSvg` | `@splunk/visualizations/ChoroplethSvg` | `splunk.choropleth.svg` |
| `Choropleth` | `@splunk/visualizations/Choropleth` | `splunk.choropleth` |
| `Map` | `@splunk/visualizations/Map` | `splunk.map` |

### Tabular data
| Component | Import | UDF type |
|-----------|--------|----------|
| `Table` | `@splunk/visualizations/Table` | `splunk.table` |
| `EventsViewer` | `@splunk/visualizations/EventsViewer` | `splunk.eventsviewer` |

### Graph
| Component | Import | UDF type |
|-----------|--------|----------|
| `LinkGraph` | `@splunk/visualizations/LinkGraph` | `splunk.linkgraph` |

## dataSource structure

```js
const dataSource = {
  // Metadata
  requestParams: {
    count: 10000,
  },
  // Data
  data: {
    fields: [
      { name: '_time' },
      { name: 'count' },
    ],
    columns: [
      ['2024-01-01T00:00:00.000Z', '2024-01-02T00:00:00.000Z'],
      ['42', '87'],
    ],
  },
};
```

## Example: Line chart with live data

```jsx
import Line from '@splunk/visualizations/Line';
import { useState, useEffect } from 'react';
import SearchJob from '@splunk/search-job';

function LiveLineChart() {
  const [dataSource, setDataSource] = useState(null);

  useEffect(() => {
    const job = SearchJob.create({
      search: 'index=_internal | timechart count',
      earliest_time: '-1h',
      latest_time: 'now',
    });

    job.getResults().subscribe(results => {
      setDataSource({ data: results });
    });

    return () => job.cancel();
  }, []);

  if (!dataSource) return null;

  return (
    <Line
      width={800}
      height={400}
      dataSources={{ primary: dataSource }}
      options={{
        xAxisTitleText: 'Time',
        yAxisTitleText: 'Events',
        legendDisplay: 'bottom',
      }}
    />
  );
}
```

## Example: SingleValue

```jsx
import SingleValue from '@splunk/visualizations/SingleValue';

<SingleValue
  width={200}
  height={100}
  dataSources={{ primary: dataSource }}
  options={{
    unit: 'req/s',
    unitPosition: 'after',
    majorColor: '#22d4a3',
    trendDisplay: 'percent',
  }}
/>
```

## Example: ChoroplethSvg (custom SVG)

```jsx
import ChoroplethSvg from '@splunk/visualizations/ChoroplethSvg';

// Register custom visualizations in a UDF preset
export default {
  visualizations: {
    'splunk.choropleth.svg': ChoroplethSvg,
  },
};
```

## Common options

| Option | Type | Description |
|--------|------|-------------|
| `width` | number | Width in pixels |
| `height` | number | Height in pixels |
| `dataSources` | object | `{ primary: DataSource }` |
| `options` | object | Options specific to the visualization type |

## Choosing a visualization — quick guide

| Case | Recommended visualization |
|-----|--------------------------|
| Change over time | `Line`, `Area` |
| Comparing categories | `Bar`, `Column` |
| Share of a whole (1 series) | `Pie` |
| Single metric | `SingleValue` |
| Thresholds/gauge | `FillerGauge`, `MarkerGauge` |
| 2 quantitative variables | `Scatter` |
| 3 quantitative variables | `Bubble` |
| Geographic data | `Map`, `Choropleth` |
| Flows/transitions | `Sankey` |
| Multivariate correlation | `ParallelCoordinates` |
| Tabular event data | `EventsViewer` |
