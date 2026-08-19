# @splunk/ui-utils — Reference

**npm**: `@splunk/ui-utils`  
**Current version**: 1.13.0  
**Category**: Utilities  
**Docs**: https://splunkui.splunk.com/Packages/ui-utils/

## Description

Library of common UI utilities shared across the `@splunk/*` packages.  
Helper functions for React components, events and prop handling.

## Installation

```bash
yarn add @splunk/ui-utils
```

## Available modules

### keycode — Keyboard event handling

```js
import { keycode } from '@splunk/ui-utils/keyboard';

function handleKeyDown(e) {
  if (keycode(e) === 'enter') {
    // Action on Enter
  }
  if (keycode(e) === 'escape') {
    // Close
  }
  if (keycode(e) === 'space') {
    // Space action
  }
}
```

Common keycodes: `'enter'`, `'escape'`, `'space'`, `'tab'`,
`'up'`, `'down'`, `'left'`, `'right'`, `'home'`, `'end'`, `'delete'`, `'backspace'`

### getDataAttributes — Filtering data-* props

```js
import { getDataAttributes } from '@splunk/ui-utils/dataAttributes';

function MyComponent({ onClick, label, ...rest }) {
  const dataAttrs = getDataAttributes(rest);
  // Extracts only the data-* props to forward to the DOM
  return <div {...dataAttrs} onClick={onClick}>{label}</div>;
}
```

### toPercent — Percentage utility

```js
import { toPercent } from '@splunk/ui-utils/math';

toPercent(0.75);   // → '75%'
toPercent(1);      // → '100%'
toPercent(0.333);  // → '33.3%'
```

### generateId — Unique IDs for accessibility

```js
import { generateId } from '@splunk/ui-utils/id';

const id = generateId('my-component');
// → 'my-component-a1b2c3'
// Useful for aria-labelledby / htmlFor associations
```

### omit & pick — Object filtering

```js
import { omit, pick } from '@splunk/ui-utils/object';

const props = { onClick: fn, label: 'test', 'data-test': 'value', className: 'x' };

omit(props, ['className', 'data-test']);
// → { onClick: fn, label: 'test' }

pick(props, ['onClick', 'label']);
// → { onClick: fn, label: 'test' }
```

### isString, isNumber, isFunction — Type guards

```js
import { isString, isNumber, isFunction } from '@splunk/ui-utils/typeCheck';

isString('hello');    // → true
isNumber(42);         // → true
isFunction(() => {}); // → true
```

## Typical usage in a Splunk UI component

```jsx
import { keycode } from '@splunk/ui-utils/keyboard';
import { generateId } from '@splunk/ui-utils/id';
import { useMemo } from 'react';

function AccessibleInput({ label, onChange }) {
  const inputId = useMemo(() => generateId('input'), []);

  const handleKeyDown = (e) => {
    if (keycode(e) === 'escape') {
      // Reset
    }
  };

  return (
    <div>
      <label htmlFor={inputId}>{label}</label>
      <input
        id={inputId}
        onChange={onChange}
        onKeyDown={handleKeyDown}
      />
    </div>
  );
}
```
