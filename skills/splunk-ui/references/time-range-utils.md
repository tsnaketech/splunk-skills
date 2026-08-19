# @splunk/time-range-utils — Reference

**npm**: `@splunk/time-range-utils`  
**Current version**: 3.0.1  
**Category**: UI Components  
**Docs**: https://splunkui.splunk.com/Packages/time-range-utils/

## Description

Utilities for retrieving, evaluating and manipulating Splunk time ranges.  
Conversion functions between Splunk formats (relative, epoch, ISO) and range validation.

## Installation

```bash
yarn add @splunk/time-range-utils
```

## Main functions

### epoch → ISO conversion

```js
import { epochToISO } from '@splunk/time-range-utils';

const iso = epochToISO(1704067200);
// → '2024-01-01T00:00:00.000Z'
```

### ISO → epoch conversion

```js
import { isoToEpoch } from '@splunk/time-range-utils';

const epoch = isoToEpoch('2024-01-01T00:00:00.000Z');
// → 1704067200
```

### Evaluating a relative range

```js
import { evaluateTimeRange } from '@splunk/time-range-utils';

const { earliest, latest } = evaluateTimeRange({
  earliest: '-1h',
  latest: 'now',
});
// → { earliest: 1704063600, latest: 1704067200 }  (epoch)
```

### Validating a range

```js
import { isValidTimeRange } from '@splunk/time-range-utils';

isValidTimeRange({ earliest: '-1h', latest: 'now' }); // → true
isValidTimeRange({ earliest: 'invalid', latest: 'now' }); // → false
```

### Human-readable range format

```js
import { formatTimeRange } from '@splunk/time-range-utils';

formatTimeRange({ earliest: '-1h', latest: 'now' });
// → 'Last hour'

formatTimeRange({ earliest: '-24h', latest: 'now' });
// → 'Last 24 hours'
```

### Parsing a Splunk time expression

```js
import { parseTimeExpression } from '@splunk/time-range-utils';

// Supported expressions
parseTimeExpression('-1h');     // → { amount: 1, unit: 'h', snap: null, offset: null }
parseTimeExpression('@d');      // → snap to day
parseTimeExpression('@w0');     // → snap to week, Monday
parseTimeExpression('+2h@h');   // → +2h, snap to hour
```

## Splunk time units

| Unit | Description |
|-------|-------------|
| `s` | Seconds |
| `m` | Minutes |
| `h` | Hours |
| `d` | Days |
| `w` | Weeks (`w0`=Monday, `w1`=Tuesday…) |
| `mon` | Months |
| `q` | Quarters |
| `y` | Years |

## Common Splunk expressions

| Expression | Meaning |
|-----------|---------------|
| `now` | Now |
| `-1h` | One hour ago |
| `-24h@h` | 24 hours ago, snapped to the hour |
| `@d` | Start of the current day |
| `@d-1d` | Start of yesterday |
| `@w` | Start of the current week |
| `@mon` | Start of the current month |
| `@y` | Start of the current year |
| `1704067200` | Epoch (absolute timestamp) |
