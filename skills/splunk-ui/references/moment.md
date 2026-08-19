# @splunk/moment — Reference

**npm**: `@splunk/moment`  
**Current version**: 0.7.0  
**Category**: Utilities  
**Docs**: https://splunkui.splunk.com/Packages/moment/

## Description

Extended Moment.js plugins for handling timezones and date formatting in the
Splunk Enterprise context (supports Splunk timezones and millisecond-precision
formatting).

## Installation

```bash
yarn add @splunk/moment moment
```

## Basic usage

```js
import splunkMoment from '@splunk/moment';

// Create a moment with a Splunk timezone
const m = splunkMoment(1704067200000); // epoch in ms

// Format with a timezone
m.tz('America/Los_Angeles').format('YYYY-MM-DD HH:mm:ss');
// → '2023-12-31 16:00:00'

// Format in UTC
m.utc().format('YYYY-MM-DD HH:mm:ss');
// → '2024-01-01 00:00:00'
```

## Splunk timezones

```js
import splunkMoment from '@splunk/moment';

// Timezones supported by Splunk (IANA identifiers)
const timezones = [
  'UTC',
  'America/New_York',
  'America/Los_Angeles',
  'America/Chicago',
  'Europe/London',
  'Europe/Paris',
  'Asia/Tokyo',
  // ... all IANA zones
];

// Use the Splunk user's timezone
import { getConfig } from '@splunk/splunk-utils/config';
const userTZ = getConfig('SERVER_ZONEINFO') || 'UTC';

const formatted = splunkMoment(epochMs).tz(userTZ).format('YYYY-MM-DD HH:mm:ss.SSS');
```

## Millisecond-precision formatting

```js
import splunkMoment from '@splunk/moment';

// Splunk often uses timestamps with milliseconds
const m = splunkMoment('2024-01-01T12:00:00.123Z');

m.format('HH:mm:ss.SSS'); // → '12:00:00.123'
m.format('YYYY/MM/DD');   // → '2024/01/01'
```

## Splunk epoch ↔ moment conversion

```js
import splunkMoment from '@splunk/moment';

// Splunk epoch (seconds) → moment
const epoch = 1704067200;  // seconds
const m = splunkMoment(epoch * 1000);  // moment expects ms

// moment → Splunk epoch (seconds)
const backToEpoch = m.unix();  // → 1704067200
```

## Relative durations

```js
import splunkMoment from '@splunk/moment';

const now = splunkMoment();
const past = splunkMoment().subtract(2, 'hours');

// Relative duration ("2 hours ago" style)
past.from(now);       // → '2 hours ago'
past.fromNow();       // → '2 hours ago'

// Exact duration
const diff = now.diff(past, 'minutes'); // → 120
```

## Common Splunk formats

| Format | Moment pattern | Example |
|--------|---------------|---------|
| Full timestamp | `YYYY-MM-DD HH:mm:ss` | `2024-01-01 12:00:00` |
| With ms | `YYYY-MM-DD HH:mm:ss.SSS` | `2024-01-01 12:00:00.123` |
| Date only | `YYYY-MM-DD` | `2024-01-01` |
| Time only | `HH:mm:ss` | `12:00:00` |
| ISO 8601 | `YYYY-MM-DDTHH:mm:ss.SSSZ` | `2024-01-01T12:00:00.000Z` |
| Splunk _time | `YYYY-MM-DDTHH:mm:ss.SSS+0000` | `2024-01-01T12:00:00.000+0000` |
