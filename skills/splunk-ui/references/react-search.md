# @splunk/react-search — Reference

**npm**: `@splunk/react-search`  
**Current version**: 7.0.1  
**Category**: UI Components  
**Docs**: https://splunkui.splunk.com/Packages/react-search/

## Description

React Splunk search bar component and related utilities.  
Provides the SPL query input with autocompletion and syntax highlighting.

## Installation

```bash
yarn add @splunk/react-search
```

## Search component

```jsx
import Search from '@splunk/react-search';

function MySearchBar() {
  const [query, setQuery] = useState('index=_internal | head 100');

  return (
    <Search
      value={query}
      onChange={(e, { value }) => setQuery(value)}
      onSearch={(e, { value }) => {
        console.log('Search:', value);
        // Run the search
      }}
    />
  );
}
```

## Main props

| Prop | Type | Description |
|------|------|-------------|
| `value` | string | Current search value (controlled) |
| `onChange` | function | Change callback: `(event, { value })` |
| `onSearch` | function | Submit callback: `(event, { value })` |
| `placeholder` | string | Bar placeholder |
| `disabled` | boolean | Disables input |
| `autoFocus` | boolean | Automatic focus |

## Integration with @splunk/search-job

```jsx
import Search from '@splunk/react-search';
import SearchJob from '@splunk/search-job';
import { useState } from 'react';

function SearchWithResults() {
  const [results, setResults] = useState(null);

  const handleSearch = async (e, { value }) => {
    const job = SearchJob.create({
      search: value,
      earliest_time: '-1h',
      latest_time: 'now',
    });

    job.getResults({ count: 100 }).subscribe(data => {
      setResults(data);
    });
  };

  return (
    <>
      <Search
        onSearch={handleSearch}
        placeholder="Enter an SPL query..."
      />
      {results && <ResultsDisplay results={results} />}
    </>
  );
}
```

## Supporting components

The package also exports utility components for building search interfaces:

```js
import { SearchBar, SearchInput, SearchButton } from '@splunk/react-search';
```
