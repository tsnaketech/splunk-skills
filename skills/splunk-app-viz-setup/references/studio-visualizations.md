# Dashboard Studio custom visualizations

Based on `@splunk/dashboard-studio-extension` 1.0.x and the `@splunk/create`
dashboard-studio-extension templates. The package is young: check the installed
version's typings (`node_modules/@splunk/dashboard-studio-extension/types`) before
relying on anything not shown here.

## Project layout

```
my-viz-project/
├── package/app/app.conf          # identity used by `yarn package` (build = <@- buildNumber @>)
├── visualizations/
│   └── gauge_plus/               # lowercase, digits, underscores
│       ├── config.json           # what Studio shows: name, options, editor, size
│       └── src/visualization.js  # entry: name must match the build's --entry
├── dist/gauge_plus/visualization.js   # output of yarn build / build:prod
└── build.mjs, package.mjs
```

The build has one `--entry` for the whole project (`visualization.js` in the
javascript template, `.jsx`/`.ts`/`.tsx` in the others). A viz whose entry has another
name is skipped with a warning and never reaches `dist/`.

In a dashboard the viz type is `<app id>.<viz directory>`, e.g. `my_app.gauge_plus`.

## The runtime

The viz runs in a **sandboxed iframe**. Consequences:

- No access to the dashboard's DOM, to `splunkjs`, to Splunk Web's session, or to
  `/splunkd/__raw/...`. All data comes through the extension API.
- Bundle everything (fonts, images, libraries); external CDNs may be blocked by the
  instance's content security policy. The build inlines CSS `url()` assets and warns
  above 100 KB each.
- Do not use `innerHTML` with result values: results are data typed by users and logs.
  Use `textContent` or an escaping helper, as the template does.

## VisualizationAPI

```js
import { VisualizationAPI } from '@splunk/dashboard-studio-extension';

VisualizationAPI.addDataSourcesListener(({ dataSources, loading }) => {
    const data = dataSources?.primary?.data;   // { fields: [{name}], columns: [[...], ...] }
    render(data, loading);
}, { invokeImmediately: true });

VisualizationAPI.addOptionsListener((options) => { state.options = options; render(); },
                                    { invokeImmediately: true });
VisualizationAPI.addThemeListener((theme) => { /* 'light' | 'dark' */ }, { invokeImmediately: true });
VisualizationAPI.addDimensionsListener(({ width, height }) => { /* resize */ },
                                       { invokeImmediately: true });
VisualizationAPI.addModeListener((mode) => { /* 'view' | 'edit' */ }, { invokeImmediately: true });
VisualizationAPI.addTokensListener((tokens) => { /* read-only view of dashboard tokens */ });
VisualizationAPI.setError('Needs a numeric "value" field');   // shows Studio's error state
VisualizationAPI.clearError();
```

Each `add…Listener` returns an unsubscribe function. React templates expose the same
through hooks; only `useVisualizationExtension` needs the
`VisualizationExtensionProvider` wrapper.

**Data is columnar and every value is a string**, including numbers and `_time`.
Convert explicitly (`Number(v)`, `Date.parse`), and treat `''` and `null` as missing.
Field names come from the SPL: document the contract ("expects `value` and
`threshold`") in `config.json`'s description and call `setError` when it is not met
instead of rendering nothing.

`setOptions` exists for persisting option changes made inside the viz, and works only
in edit mode.

### Drilldown

To let dashboard authors attach interactions (set token, link to search, ...):

```js
VisualizationAPI.addDrilldownListener({
    node: barElement,
    action: 'click',
    payloadCallback: (event) => ({ name: 'host', value: barElement.dataset.host }),
});
// or explicitly:
VisualizationAPI.triggerDrilldown({ action: 'click', payload: { name, value, row }, originalEvent: e });
```

and in `config.json`: `"showDrilldown": true`, `"hasEventHandlers": true`, and in
`canSetTokens` the token keys the payload offers (so the editor lists them). Without
`hasEventHandlers` the Interactions panel stays empty.

## config.json

```json
{
  "showTitleAndDescription": true,
  "includeInToolbar": true,
  "includeInVizSwitcher": true,
  "showDrilldown": false,
  "canSetTokens": [],
  "hasEventHandlers": false,
  "config": {
    "name": "Gauge plus",
    "description": "Needs fields value and max",
    "category": "Custom",
    "icon": null,
    "dataContract": {"requiredDataSources": ["primary"], "optionalDataSources": []},
    "size": {"initialWidth": 400, "initialHeight": 300},
    "optionsSchema": {
      "color": {"type": "string", "default": "#5A4FCF"},
      "mode":  {"type": "string", "default": "arc"}
    },
    "editorConfig": [
      {"label": "Display", "layout": [[
        {"label": "Color", "option": "color", "editor": "editor.color"},
        {"label": "Mode", "option": "mode", "editor": "editor.select",
         "editorProps": {"values": [{"label": "Arc", "value": "arc"}, {"label": "Bar", "value": "bar"}]}}
      ]]}
    ]
  }
}
```

Every option an editor sets must exist in `optionsSchema` with a default; the viz
receives defaults merged with what the author set. Take the exact editor names
available on your version from the typings or from a built-in viz's editor; `check_app.py`
flags `editor.select` without `editorProps.values`, which renders an empty list.

## Packaging and visibility

| Symptom | Cause |
|---|---|
| Not in the viz picker at all | Missing `[viz]` in `default/visualizations.conf`, or `framework_type` not `studio_visualization`, or app disabled |
| Only in dashboards of the same app | `[visualizations/<viz>] export = system` missing from `metadata/default.meta` |
| In the picker, "failed to load" | `appserver/static/visualizations/<viz>/visualization.js` missing or an old build; clear the browser cache (static files are cached per app build number — bump `[install] build`) |
| Setup page / views missing after install | Packaged with `yarn package`: it stages only the vizs |
| Options panel empty | `editorConfig` empty, or option names not in `optionsSchema` |

`package_app.py` handles the first three and the build number. After installing a new
version, Splunk Web may need `/_bump` (or a restart) before browsers fetch the new JS.

## Testing

`yarn preview` runs Storybook with mock data and both themes: test empty data,
a single row, 10 000 rows, missing fields, non-numeric strings, and very long labels
before installing anything. Then on a dev instance, add the viz to a Studio dashboard
with a real search and switch theme, resize, and toggle view/edit.
