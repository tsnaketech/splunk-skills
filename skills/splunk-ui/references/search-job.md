# @splunk/search-job — Reference

**npm**: `@splunk/search-job`  
**Current version**: 3.1.0  
**Category**: Utilities  
**Docs**: https://splunkui.splunk.com/Packages/search-job/

## Description

Class for creating and managing Splunk Enterprise search jobs from React.  
Simplifies the search lifecycle (creation, polling, results, cancellation).

## Installation

```bash
yarn add @splunk/search-job
```

## Creating a search job

```js
import SearchJob from '@splunk/search-job';

const job = SearchJob.create({
  search: 'index=_internal | timechart count',
  earliest_time: '-1h',
  latest_time: 'now',
});
```

## Retrieving results

### Via Observable (recommended)

```js
import SearchJob from '@splunk/search-job';
import { useEffect, useState } from 'react';

function useSearchResults(query) {
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const job = SearchJob.create({
      search: query,
      earliest_time: '-24h',
      latest_time: 'now',
    });

    const subscription = job.getResults({ count: 100 }).subscribe({
      next: (data) => setResults(data),
      error: (err) => setError(err),
    });

    return () => {
      subscription.unsubscribe();
      job.cancel();
    };
  }, [query]);

  return { results, error };
}
```

### Via Promise

```js
const job = SearchJob.create({
  search: 'index=main | head 100',
  earliest_time: '-1h',
  latest_time: 'now',
});

// Wait for the job to finish
await job.done();

// Retrieve all results
const results = await job.getResults({ count: 1000 }).toPromise();
console.log(results.fields, results.columns);
```

## Result format

```js
{
  fields: [
    { name: '_time' },
    { name: 'count' },
    { name: 'host' },
  ],
  columns: [
    // Values per field (parallel to fields)
    ['2024-01-01T00:00:00', '2024-01-01T01:00:00'],
    ['42', '87'],
    ['splunk-server', 'splunk-server'],
  ],
}
```

## Creation parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `search` | string | SPL query |
| `earliest_time` | string | Start of the range (e.g. `-1h`, `2024-01-01`) |
| `latest_time` | string | End of the range (e.g. `now`) |
| `app` | string | Splunk app context |
| `owner` | string | Job owner (default: current user) |
| `preview` | boolean | Real-time preliminary results |
| `rf` | string[] | Required fields to extract |

## getResults parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `count` | number | Max number of results (default: 100, max: 10000) |
| `offset` | number | Offset for pagination |
| `output_mode` | string | `"json_cols"` (default) or `"json_rows"` |

## Job status handling

```js
const job = SearchJob.create({ search: '...' });

// Watch the status
job.status$.subscribe(status => {
  console.log(status.isDone, status.dispatchState);
  // dispatchState: 'QUEUED' | 'PARSING' | 'RUNNING' | 'DONE' | 'FAILED'
});

// Cancel the job
job.cancel();
```

## Full example — React component with a search

```jsx
import SearchJob from '@splunk/search-job';
import Table from '@splunk/react-ui/Table';
import WaitSpinner from '@splunk/react-ui/WaitSpinner';
import Message from '@splunk/react-ui/Message';
import { useState, useEffect } from 'react';

function SearchResults({ query }) {
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    setError(null);

    const job = SearchJob.create({
      search: query,
      earliest_time: '-1h',
      latest_time: 'now',
    });

    const sub = job.getResults({ count: 100 }).subscribe({
      next: (data) => {
        setResults(data);
        setLoading(false);
      },
      error: (err) => {
        setError(err.message);
        setLoading(false);
      },
    });

    return () => {
      sub.unsubscribe();
      job.cancel();
    };
  }, [query]);

  if (loading) return <WaitSpinner size="large" />;
  if (error) return <Message type="error">{error}</Message>;
  if (!results) return null;

  const { fields, columns } = results;

  return (
    <Table>
      <Table.Head>
        {fields.map(f => (
          <Table.HeadCell key={f.name}>{f.name}</Table.HeadCell>
        ))}
      </Table.Head>
      <Table.Body>
        {columns[0]?.map((_, rowIdx) => (
          <Table.Row key={rowIdx}>
            {fields.map((_, colIdx) => (
              <Table.Cell key={colIdx}>{columns[colIdx][rowIdx]}</Table.Cell>
            ))}
          </Table.Row>
        ))}
      </Table.Body>
    </Table>
  );
}
```
