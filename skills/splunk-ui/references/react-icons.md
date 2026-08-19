# @splunk/react-icons — Reference

**npm**: `@splunk/react-icons`  
**Current version**: 5.10.0  
**Category**: Design System  
**Docs**: https://splunkui.splunk.com/Packages/react-icons/

## Description

Collection of Splunk icons as React SVG components.  
Implements the icons of the Splunk Design Language.

## Installation

```bash
yarn add @splunk/react-icons
```

## Usage

```jsx
// Individual import (recommended — tree-shaking)
import Search from '@splunk/react-icons/Search';
import Bell from '@splunk/react-icons/Bell';
import Settings from '@splunk/react-icons/Settings';

function MyToolbar() {
  return (
    <div>
      <Search size={1.5} />
      <Bell />
      <Settings size={2} />
    </div>
  );
}
```

## Common props

| Prop | Type | Default | Description |
|------|------|--------|-------------|
| `size` | number | `1` | Size in `em` (relative to font-size) |
| `style` | object | — | Inline styles |
| `className` | string | — | CSS class |
| `aria-label` | string | — | Accessibility — describe the icon |
| `hideDefaultTooltip` | boolean | `false` | Hides the default tooltip |

## Available icons (selection)

### Navigation & Actions
```jsx
import Search from '@splunk/react-icons/Search';
import Bell from '@splunk/react-icons/Bell';
import Gear from '@splunk/react-icons/Gear';           // Settings
import Pencil from '@splunk/react-icons/Pencil';       // Edit
import Trash from '@splunk/react-icons/Trash';         // Delete
import Plus from '@splunk/react-icons/Plus';           // Add
import Minus from '@splunk/react-icons/Minus';         // Remove
import Check from '@splunk/react-icons/Check';         // Validate
import Times from '@splunk/react-icons/Times';         // Close/Cancel
import ChevronRight from '@splunk/react-icons/ChevronRight';
import ChevronDown from '@splunk/react-icons/ChevronDown';
import ArrowLeft from '@splunk/react-icons/ArrowLeft';
import ArrowRight from '@splunk/react-icons/ArrowRight';
import Home from '@splunk/react-icons/Home';
import ExternalLink from '@splunk/react-icons/ExternalLink';
```

### Status & Feedback
```jsx
import InfoCircle from '@splunk/react-icons/InfoCircle';
import ExclamationCircle from '@splunk/react-icons/ExclamationCircle'; // Warning
import ExclamationTriangle from '@splunk/react-icons/ExclamationTriangle';
import CheckCircle from '@splunk/react-icons/CheckCircle';  // Success
import TimesCircle from '@splunk/react-icons/TimesCircle';  // Error
import QuestionCircle from '@splunk/react-icons/QuestionCircle';
```

### Data & Files
```jsx
import Table from '@splunk/react-icons/Table';
import Chart from '@splunk/react-icons/Chart';
import BarChart from '@splunk/react-icons/BarChart';
import FileText from '@splunk/react-icons/FileText';
import Folder from '@splunk/react-icons/Folder';
import Download from '@splunk/react-icons/Download';
import Upload from '@splunk/react-icons/Upload';
import Filter from '@splunk/react-icons/Filter';
import Sort from '@splunk/react-icons/Sort';
import Refresh from '@splunk/react-icons/Refresh';
```

### Users & Security
```jsx
import User from '@splunk/react-icons/User';
import Users from '@splunk/react-icons/Users';
import Lock from '@splunk/react-icons/Lock';
import Unlock from '@splunk/react-icons/Unlock';
import Key from '@splunk/react-icons/Key';
import Shield from '@splunk/react-icons/Shield';
```

### Interface
```jsx
import Eye from '@splunk/react-icons/Eye';
import EyeSlash from '@splunk/react-icons/EyeSlash';
import Menu from '@splunk/react-icons/Menu';           // Hamburger
import MoreHorizontal from '@splunk/react-icons/MoreHorizontal'; // ...
import MoreVertical from '@splunk/react-icons/MoreVertical';     // ⋮
import Copy from '@splunk/react-icons/Copy';
import Clipboard from '@splunk/react-icons/Clipboard';
import Expand from '@splunk/react-icons/Expand';
import Compress from '@splunk/react-icons/Compress';
import Sun from '@splunk/react-icons/Sun';             // Light mode
import Moon from '@splunk/react-icons/Moon';           // Dark mode
```

## Usage inside a Button

```jsx
import Button from '@splunk/react-ui/Button';
import Search from '@splunk/react-icons/Search';
import Plus from '@splunk/react-icons/Plus';

// Icon before the label
<Button icon={<Search />} label="Search" />

// Icon only (icon-only button)
<Button icon={<Plus />} aria-label="Add" />

// Button with the icon on the right
<Button label="Options" icon={<ChevronDown />} iconPosition="right" />
```

## Recommended sizes

| Context | Size |
|----------|------|
| Inline within text | `1` (default) |
| Button / toolbar | `1.5` |
| Header / feature | `2` |
| Large decorative icon | `3` |

## Discovering available icons

All icons are listed at: https://splunkui.splunk.com/Packages/react-icons/

Or from the installed package:
```bash
ls node_modules/@splunk/react-icons/
```
