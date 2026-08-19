# Hooks & Custom UI Extensions — UCC Framework

## Two approaches: Standard vs Context

| | Standard | Context |
|---|---|---|
| Technology | Vanilla JS / React via ReactDOM | React + webpack + `@splunk/react-ui` |
| Setup | None — drop a JS file into `custom/` | `ucc-gen init-ui-project` required |
| Use case | One-off customizations | Complex UI, shared components |
| Files | `appserver/static/js/build/custom/*.js` | Full webpack project |

> ⚠️ Custom files must live in the **`custom/`** subfolder:
> `package/appserver/static/js/build/custom/MyFile.js`
> The `src` name in globalConfig is the filename **without the extension** and **without the path**.

---

## Custom Hook (Standard)

Adds custom behavior to forms: advanced validation, API calls, conditional
show/hide of fields.

### In globalConfig (service or tab):
```json
"services": [{
  "name": "my_input",
  "hook": {
    "src": "MyHook",
    "type": "external"
  },
  "entity": [ ... ]
}]
```

### package/appserver/static/js/build/custom/MyHook.js :
```javascript
export default class MyHook {
  /**
   * @param {object} globalConfig  — the full globalConfig content
   * @param {string} serviceName   — name of the current service
   * @param {object} model         — the form's Backbone model
   * @param {object} util          — UCC utilities
   */
  constructor(globalConfig, serviceName, model, util) {
    this.globalConfig = globalConfig;
    this.serviceName = serviceName;
    this.model = model;
    this.util = util;
  }

  /** Called when the form is displayed */
  onCreate() {
    const env = this.model.get("environment");
    if (env === "prod") {
      this.model.set("api_url", "https://api.prod.example.com");
    }
  }

  /** Called before saving — returning false cancels the save */
  onSave() {
    const apiUrl = this.model.get("api_url");
    if (!apiUrl.startsWith("https://")) {
      this.util.displayError("The API URL must use HTTPS.");
      return false;
    }
    return true;
  }

  /** Called whenever a field value changes */
  onChange(field, value, dataDict) {
    if (field === "auth_type") {
      this.util.setFieldVisibility("api_token", value === "token");
      this.util.setFieldVisibility("username", value === "basic");
      this.util.setFieldVisibility("password", value === "basic");
    }
  }

  onSaveSuccess() {}
  onSaveError() {}
  onEditLoad() {}
}
```

---

## Custom Control (custom UI field — Standard)

Replaces a standard field with a custom JS component.

### In globalConfig:
```json
{
  "field": "color_picker",
  "label": "Color",
  "type": "custom",
  "options": {
    "src": "ColorPicker",
    "type": "external"
  }
}
```

### package/appserver/static/js/build/custom/ColorPicker.js :

**Vanilla JS approach:**
```javascript
export default class ColorPicker {
  /**
   * @param {object} globalConfig
   * @param {element} el      — DOM element to render the component into
   * @param {object} data     — form data
   * @param {function} setValue — notifies UCC of a change: setValue(field, value)
   * @param {boolean} displayText — true = read-only mode
   */
  constructor(globalConfig, el, data, setValue, displayText) {
    this.el = el;
    this.setValue = setValue;
    this.currentValue = data.color_picker || "#000000";
  }

  render() {
    this.el.innerHTML = `<input type="color" value="${this.currentValue}" id="cp_input" />`;
    this.el.querySelector("#cp_input").addEventListener("change", (e) => {
      this.setValue("color_picker", e.target.value);
    });
    return this;
  }

  validationError() {
    return false;  // false = no error, string = error message
  }
}
```

**React approach via ReactDOM (React is available globally in UCC):**
```javascript
export default class MyReactControl {
  constructor(globalConfig, el, data, setValue, displayText) {
    this.el = el;
    this.setValue = setValue;
    this.value = data.my_field || "";
  }

  render() {
    ReactDOM.render(
      React.createElement("input", {
        type: "text",
        value: this.value,
        onChange: (e) => this.setValue("my_field", e.target.value),
      }),
      this.el
    );
    return this;
  }
}
```

> ⚠️ Custom files are **not processed by Webpack** — no `import` of npm dependencies.
> To use `@splunk/react-ui`, switch to the **Context** approach.

---

## Custom Tab (Standard)

Renders a fully custom tab in the Configuration page.
This is the least constrained component — no form/table structure imposed.

### In globalConfig:
```json
"configuration": {
  "title": "Configuration",
  "tabs": [
    {
      "name": "account",
      "title": "Account",
      "entity": [ ... ]
    },
    {
      "name": "status_tab",
      "title": "Status",
      "customTab": {
        "src": "StatusTab",
        "type": "external"
      }
    },
    { "type": "proxyTab" },
    { "type": "loggingTab" }
  ]
}
```

### package/appserver/static/js/build/custom/StatusTab.js :
```javascript
export default class StatusTab {
  /**
   * @param {object} tab — the tab object from globalConfig (name, title, etc.)
   * @param {element} el — the tab's DOM element
   */
  constructor(tab, el) {
    this.tab = tab;
    this.el = el;
  }

  render() {
    // Example: Splunk REST call from the UI
    fetch("/en-US/splunkd/__raw/services/server/info?output_mode=json")
      .then(r => r.json())
      .then(data => {
        const version = data.entry[0].content.version;
        this.el.innerHTML = `
          <div style="margin-top: 20px; padding: 16px;">
            <h2>${this.tab.title}</h2>
            <p>Splunk version: <strong>${version}</strong></p>
          </div>
        `;
      });
    return this;
  }
}
```

> 💡 A Custom Tab is ideal for showing a connection status, an onboarding wizard,
> or any UI that doesn't fit UCC's form/table model.

---

## Custom Row (expansion row in the table)

Displays additional details underneath each row of the inputs table.

### In globalConfig:
```json
"inputs": {
  "table": {
    "customRow": {
      "src": "InputDetailRow",
      "type": "external"
    },
    "header": [ ... ],
    "actions": ["edit", "delete", "clone", "enable"]
  }
}
```

### package/appserver/static/js/build/custom/InputDetailRow.js :
```javascript
export default class InputDetailRow {
  constructor(options, el) {
    this.options = options;  // row data (stanza)
    this.el = el;
  }

  render() {
    const { api_url, interval } = this.options.model.entry.content.toJSON();
    this.el.innerHTML = `
      <td colspan="99" style="padding: 8px 16px; background: #f5f5f5;">
        <strong>Endpoint:</strong> ${api_url} &nbsp;|&nbsp;
        <strong>Interval:</strong> ${interval}s
      </td>
    `;
    return this;
  }
}
```

---

## Custom Cell (custom table cell)

Replaces the rendering of a specific cell in the table.

### In globalConfig:
```json
"table": {
  "header": [
    { "label": "Name", "field": "name" },
    {
      "label": "Status",
      "field": "disabled",
      "customCell": {
        "src": "StatusCell",
        "type": "external"
      }
    }
  ]
}
```

### package/appserver/static/js/build/custom/StatusCell.js :
```javascript
export default class StatusCell {
  constructor(options, el) {
    this.options = options;
    this.el = el;
  }

  render() {
    const isDisabled = this.options.model.entry.content.get("disabled");
    const color = isDisabled ? "#e74c3c" : "#27ae60";
    const label = isDisabled ? "Disabled" : "Enabled";
    this.el.innerHTML = `<span style="color:${color}; font-weight:bold;">● ${label}</span>`;
    return this;
  }
}
```

---

## Context approach (advanced Custom UI)

For complex customizations that need `@splunk/react-ui`, webpack, and React context
sharing between components.

```bash
# Initialize the context UI project
ucc-gen init-ui-project --path package/

# Test the UI project (hot reload)
ucc-gen test-ui-project --path package/
```

Compiled components are copied automatically into
`appserver/static/js/build/custom/` by `ucc-gen build`.

The same component types (Hook, Control, Tab, Row, Cell) are available in Context
mode, with access to `@splunk/react-ui` and React context sharing.

---

## Location summary

```
package/
└── appserver/
    └── static/
        └── js/
            └── build/
                └── custom/               ← ALL custom JS files go here
                    ├── MyHook.js         ← Custom Hook
                    ├── ColorPicker.js    ← Custom Control
                    ├── StatusTab.js      ← Custom Tab
                    ├── InputDetailRow.js ← Custom Row
                    └── StatusCell.js     ← Custom Cell
```

---

## Checklist Custom UI

- [ ] Files in `package/appserver/static/js/build/custom/` (the `custom/` subfolder is mandatory)
- [ ] `"type": "external"` for every `src` → ESM syntax
- [ ] `src` = exact filename without `.js` and without a path
- [ ] `export default class ...` in every file
- [ ] No npm `import` — custom files are not processed by Webpack
- [ ] For `@splunk/react-ui` → use the **Context** approach
- [ ] Check the browser console for module loading errors
