# Deprecated packages — Reference

These packages are marked **Deprecated** on splunkui.splunk.com.  
Do not use them in new projects.

---

## @splunk/react-sparkline *(Deprecated)*

**npm**: `@splunk/react-sparkline`  
**Version**: 0.6.3  
**Status**: ⛔ Deprecated

### Description
React sparkline chart library for Splunk.

### Migration
Use `@splunk/visualizations/Line` or `@splunk/visualizations/Area` with
reduced dimensions to reproduce the sparkline effect.

```jsx
// ❌ Old usage (deprecated)
import Sparkline from '@splunk/react-sparkline';
<Sparkline data={data} />

// ✅ Recommended alternative
import Line from '@splunk/visualizations/Line';
<Line
  width={120}
  height={30}
  dataSources={{ primary: dataSource }}
  options={{ legendDisplay: 'off', xAxisVisibility: 'hide', yAxisVisibility: 'hide' }}
/>
```

---

## @splunk/react-toast-notifications *(Deprecated)*

**npm**: `@splunk/react-toast-notifications`  
**Version**: 0.13.0  
**Status**: ⛔ Deprecated

### Description
Toast notification components for Splunk React apps.

### Migration
Use the `Message` component from `@splunk/react-ui` for inline messages,
or build a notification system with `@splunk/react-ui/Layer` and
`@splunk/react-ui/Message`.

```jsx
// ❌ Old usage (deprecated)
import ToastNotifications from '@splunk/react-toast-notifications';

// ✅ Recommended alternative — inline Message
import Message from '@splunk/react-ui/Message';
<Message type="success" onRequestRemove={handleClose}>
  Operation succeeded
</Message>

// ✅ Recommended alternative — global toast with Layer
import Layer from '@splunk/react-ui/Layer';
import Message from '@splunk/react-ui/Message';

function ToastContainer({ toasts, onRemove }) {
  return (
    <Layer level="toast">
      {toasts.map(toast => (
        <Message
          key={toast.id}
          type={toast.type}
          onRequestRemove={() => onRemove(toast.id)}
        >
          {toast.message}
        </Message>
      ))}
    </Layer>
  );
}
```

---

## General rule for deprecated packages

1. **Do not install** these packages in new projects
2. **Migrate** existing projects to the alternatives listed above
3. **Update** dependencies as soon as possible — deprecated packages
   no longer receive security fixes

## Checking for deprecations

```bash
# Check whether deprecated packages are in use
npm ls @splunk/react-sparkline @splunk/react-toast-notifications
```
