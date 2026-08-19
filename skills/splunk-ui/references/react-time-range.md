# @splunk/react-time-range — Reference

**npm**: `@splunk/react-time-range`  
**Current version**: 12.0.0  
**Category**: UI Components  
**Docs**: https://splunkui.splunk.com/Packages/react-time-range/

## Description

Splunk time range selection components (Time Range Picker).  
Provides a time picker compatible with Splunk conventions (epochs, relative ranges, presets).

## Installation

```bash
yarn add @splunk/react-time-range
```

## TimeRangePicker component

```jsx
import TimeRangePicker from '@splunk/react-time-range/TimeRangePicker';
import { useState } from 'react';

function MyTimeRangePicker() {
  const [value, setValue] = useState({
    earliest: '-1h',
    latest: 'now',
  });

  return (
    <TimeRangePicker
      value={value}
      onChange={(e, { value: newValue }) => setValue(newValue)}
    />
  );
}
```

## Value format

```js
// Relative range
{ earliest: '-1h',  latest: 'now' }
{ earliest: '-24h', latest: 'now' }
{ earliest: '-7d',  latest: 'now' }

// Absolute range (epoch in seconds)
{ earliest: '1704067200', latest: '1704153600' }

// Splunk named range
{ earliest: '@d',   latest: 'now' }   // Today
{ earliest: '@w',   latest: 'now' }   // This week
{ earliest: '@mon', latest: 'now' }   // This month
{ earliest: '@y',   latest: 'now' }   // This year
```

## Main props

| Prop | Type | Description |
|------|------|-------------|
| `value` | `{ earliest, latest }` | Current time range |
| `onChange` | function | Callback: `(event, { value })` |
| `defaultValue` | `{ earliest, latest }` | Initial value (uncontrolled mode) |
| `presets` | array | Custom presets |
| `disabled` | boolean | Disables the component |
| `inline` | boolean | Inline mode (no dropdown) |

## Default Splunk presets

The component includes the standard Splunk presets:
- Last 15 minutes / 1h / 4h / 24h / 7 days / 30 days
- Today / Yesterday / This week / This month / This year
- Custom range
- Real-time

## Custom presets

```jsx
const customPresets = [
  {
    label: 'Last hour',
    earliest: '-1h',
    latest: 'now',
  },
  {
    label: 'Morning shift (8am-12pm)',
    earliest: '@d+8h',
    latest: '@d+12h',
  },
];

<TimeRangePicker
  value={value}
  onChange={handleChange}
  presets={customPresets}
/>
```

## Integration with @splunk/search-job

```jsx
import TimeRangePicker from '@splunk/react-time-range/TimeRangePicker';
import SearchJob from '@splunk/search-job';
import { useState } from 'react';

function SearchWithTimeRange() {
  const [timeRange, setTimeRange] = useState({ earliest: '-1h', latest: 'now' });
  const [results, setResults] = useState(null);

  const runSearch = () => {
    const job = SearchJob.create({
      search: 'index=_internal | head 100',
      earliest_time: timeRange.earliest,
      latest_time: timeRange.latest,
    });

    job.getResults({ count: 100 }).subscribe(data => setResults(data));
  };

  return (
    <div>
      <TimeRangePicker
        value={timeRange}
        onChange={(e, { value }) => setTimeRange(value)}
      />
      <Button onClick={runSearch} label="Search" />
    </div>
  );
}
```
