# @splunk/react-ui — Reference

**npm**: `@splunk/react-ui`  
**Current version**: 5.9.1  
**Category**: Design System / UI Components  
**Docs**: https://splunkui.splunk.com/Packages/react-ui/

## Description

Core React component library implementing the Splunk Design Language.  
Independent of the Splunk environment — usable in any React app.

## Installation

```bash
yarn add @splunk/react-ui @splunk/themes styled-components react react-dom
```

## Import pattern

```jsx
// Individual import (recommended — tree-shaking)
import Button from '@splunk/react-ui/Button';
import Table from '@splunk/react-ui/Table';

// Named import (alternative)
import { Button, Table } from '@splunk/react-ui';
```

## Available components

### Actions & Navigation
| Component | Import | Usage |
|-----------|--------|-------|
| `Button` | `@splunk/react-ui/Button` | Primary button, variants: default, primary, destructive, pill |
| `ButtonGroup` | `@splunk/react-ui/ButtonGroup` | Group of buttons |
| `Link` | `@splunk/react-ui/Link` | Styled hyperlink |
| `Menu` | `@splunk/react-ui/Menu` | Dropdown menu with items |
| `Paginator` | `@splunk/react-ui/Paginator` | Page navigation |
| `TabLayout` | `@splunk/react-ui/TabLayout` | Navigation tabs |
| `Breadcrumb` | `@splunk/react-ui/Breadcrumb` | Breadcrumb trail |

### Inputs & Forms
| Component | Import | Usage |
|-----------|--------|-------|
| `Text` | `@splunk/react-ui/Text` | Single-line text field |
| `TextArea` | `@splunk/react-ui/TextArea` | Multi-line text area |
| `Number` | `@splunk/react-ui/Number` | Numeric field |
| `Select` | `@splunk/react-ui/Select` | Dropdown list |
| `Multiselect` | `@splunk/react-ui/Multiselect` | Multiple selection |
| `ComboBox` | `@splunk/react-ui/ComboBox` | Text input with autocomplete |
| `RadioBar` | `@splunk/react-ui/RadioBar` | Radio buttons as a bar |
| `RadioList` | `@splunk/react-ui/RadioList` | List of radio buttons |
| `Checkbox` | `@splunk/react-ui/Checkbox` | Checkbox |
| `CheckboxGroup` | `@splunk/react-ui/CheckboxGroup` | Group of checkboxes |
| `Switch` | `@splunk/react-ui/Switch` | On/off toggle |
| `Slider` | `@splunk/react-ui/Slider` | Value slider |
| `File` | `@splunk/react-ui/File` | File picker |
| `Date` | `@splunk/react-ui/Date` | Date picker |
| `ControlGroup` | `@splunk/react-ui/ControlGroup` | Wrapper for label + input + help |

### Layout
| Component | Import | Usage |
|-----------|--------|-------|
| `ColumnLayout` | `@splunk/react-ui/ColumnLayout` | Flexible column grid |
| `Heading` | `@splunk/react-ui/Heading` | Styled h1–h6 headings |
| `P` | `@splunk/react-ui/Paragraph` | Text paragraph |
| `Divider` | `@splunk/react-ui/Divider` | Horizontal separator |
| `Spacer` | `@splunk/react-ui/Spacer` | Vertical spacing |

### Containers & Overlays
| Component | Import | Usage |
|-----------|--------|-------|
| `Card` | `@splunk/react-ui/Card` | Card with shadow |
| `Panel` | `@splunk/react-ui/Panel` | Panel with optional header |
| `Accordion` | `@splunk/react-ui/Accordion` | Collapsible sections |
| `Modal` | `@splunk/react-ui/Modal` | Modal window |
| `Drawer` | `@splunk/react-ui/Drawer` | Sliding side panel |
| `Popover` | `@splunk/react-ui/Popover` | Anchored contextual bubble |
| `Tooltip` | `@splunk/react-ui/Tooltip` | Hover tooltip |
| `Layer` | `@splunk/react-ui/Layer` | z-index layer management |

### Data Display
| Component | Import | Usage |
|-----------|--------|-------|
| `Table` | `@splunk/react-ui/Table` | Data table with sorting and selection |
| `List` | `@splunk/react-ui/List` | List of items |
| `Code` | `@splunk/react-ui/Code` | Monospace code block |
| `Definition` | `@splunk/react-ui/Definition` | Term + definition |
| `Badge` | `@splunk/react-ui/Badge` | Status/count badge |
| `Chip` | `@splunk/react-ui/Chip` | Clickable chip/tag |

### Feedback & Status
| Component | Import | Usage |
|-----------|--------|-------|
| `Message` | `@splunk/react-ui/Message` | info/warning/error/success banner |
| `WaitSpinner` | `@splunk/react-ui/WaitSpinner` | Loading spinner |
| `ProgressBar` | `@splunk/react-ui/ProgressBar` | Progress bar |
| `StepBar` | `@splunk/react-ui/StepBar` | Step indicator (wizard) |

### Misc
| Component | Import | Usage |
|-----------|--------|-------|
| `Image` | `@splunk/react-ui/Image` | Responsive image |
| `StatusBadge` | `@splunk/react-ui/StatusBadge` | Colored status badge |
| `UserInfo` | `@splunk/react-ui/UserInfo` | User info display |

## Key examples

### Table with sorting and selection
```jsx
import Table from '@splunk/react-ui/Table';

function MyTable({ data }) {
  return (
    <Table stripeRows>
      <Table.Head>
        <Table.HeadCell>Name</Table.HeadCell>
        <Table.HeadCell>Status</Table.HeadCell>
      </Table.Head>
      <Table.Body>
        {data.map(row => (
          <Table.Row key={row.id}>
            <Table.Cell>{row.name}</Table.Cell>
            <Table.Cell>{row.status}</Table.Cell>
          </Table.Row>
        ))}
      </Table.Body>
    </Table>
  );
}
```

### ColumnLayout — responsive grid
```jsx
import ColumnLayout from '@splunk/react-ui/ColumnLayout';

<ColumnLayout>
  <ColumnLayout.Row>
    <ColumnLayout.Column span={4}>Column 1/3</ColumnLayout.Column>
    <ColumnLayout.Column span={4}>Column 2/3</ColumnLayout.Column>
    <ColumnLayout.Column span={4}>Column 3/3</ColumnLayout.Column>
  </ColumnLayout.Row>
</ColumnLayout>
```
> 12-column grid. `span` ranges from 1 to 12.

### Controlled Select
```jsx
import Select from '@splunk/react-ui/Select';
import { useState } from 'react';

function MySelect() {
  const [value, setValue] = useState('option1');
  return (
    <Select value={value} onChange={(e, { value: v }) => setValue(v)}>
      <Select.Option label="Option 1" value="option1" />
      <Select.Option label="Option 2" value="option2" />
    </Select>
  );
}
```

### Modal
```jsx
import Modal from '@splunk/react-ui/Modal';
import Button from '@splunk/react-ui/Button';

<Modal open={isOpen} onRequestClose={() => setIsOpen(false)}>
  <Modal.Header title="Modal title" />
  <Modal.Body>Content here</Modal.Body>
  <Modal.Footer>
    <Button appearance="secondary" onClick={() => setIsOpen(false)}>Cancel</Button>
    <Button appearance="primary" onClick={handleConfirm}>Confirm</Button>
  </Modal.Footer>
</Modal>
```

## Things to watch out for

- **Do not** use `className` to override styles — it breaks when specificity changes
- Use the `style` prop for layout/margins/positioning
- The `inline` prop switches between `inline-block` and `block`
- No fonts are bundled — declare `@font-face` for "Proxima Nova" / "Inconsolata"
- LLM-optimized documentation ships inside the package: `node_modules/@splunk/react-ui/docs-llm/`
