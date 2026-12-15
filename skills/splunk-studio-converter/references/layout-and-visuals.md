# Layout and visuals

Patterns below come from Studio definitions shipped with Splunk 10.4 apps, not from
documentation. When a version-specific detail matters, build the same thing once in
the Studio editor of the target instance and copy what it writes (Source view).

## Layout

| | Grid | Absolute |
|---|---|---|
| Width | `options.width`, **1200 when unset** | `options.width` (commonly 1440) and `height` |
| Placement | Items must tile: no overlap; each band of rows should span the full width | Free x/y, overlaps allowed |
| Resizing | Reflows with the browser | Fixed canvas, scales |
| Inputs | Global, or placed as grid cells | Global, or anywhere on the canvas |

Classic rows are grids, so the script defaults to grid and gives each panel of a row an
equal share (remainder to the last one). Panels stacked in a classic panel are stacked
in the same column; the shorter column's last item is stretched so the row stays
rectangular. Choose `--layout absolute` only when the user wants free placement,
background images or shapes.

Structure item positions are pixels: `{"x", "y", "w", "h"}`. Studio's own grids have
holes occasionally; the linter reports them as warnings. Overlaps are errors.

Tabs: `layout.tabs.items[].layoutId` must name a key of `layout.layoutDefinitions`.
Classic has no tabs; split a long dashboard into tabs only if the user asks.

## Visualization mapping

| Classic | Studio | Watch for |
|---|---|---|
| `<chart>` column (default), bar, line, area, pie, scatter, bubble | `splunk.<type>` | Options below |
| markerGauge / fillerGauge | `splunk.markergauge` / `splunk.fillergauge` | Ranges need `context` |
| radialGauge | `splunk.singlevalueradial` | Different look; tell the user |
| `<single>` | `splunk.singlevalue` | Sparkline and colours, below |
| `<table>` | `splunk.table` | `<format>` needs `columnFormat` |
| `<event>` | `splunk.events` | |
| `<map>` | `splunk.map` with `layers` | Centre, zoom and layer fields must be reset |
| `<html>` | `splunk.markdown` | Scripts, styles, forms and iframes are dropped |
| `<viz type="app.name">` | none | Legacy custom viz: rebuild as a Studio custom visualization |

Chart options converted: axis titles (`xAxisTitleText`, `yAxisTitleText`), title
visibility, `legendDisplay` (`none` → `off`), `stackMode`, `dataValuesDisplay`,
`nullValueDisplay`, `yAxisScale: log`, `overlayFields`, `seriesColors` (array of
`#RRGGBB`) and `seriesColorsByField` (object). Other `charting.*` options are listed in
the report; most are cosmetic (label rotation, tick intervals, axis min/max). Set the
ones the user cares about in the editor and copy the resulting option names.

## Single value

A sparkline and trend arrow need a time series and the field name:

```json
"options": {
  "sparklineValues": "> primary | seriesByName('count')",
  "majorValue": "> sparklineValues | lastPoint()",
  "trendValue": "> sparklineValues | delta(-2)"
}
```

The script writes this when the classic `<single>` has `<option name="field">`. Without
it, a `timechart` single value shows a bare number: name the field yourself.

Colour by thresholds uses a range list in `context` and a `rangeValue` expression.
Ranges are listed from highest to lowest; `from` is inclusive, `to` exclusive:

```json
"options": {"majorColor": "> majorValue | rangeValue(cols)"},
"context": {"cols": [
  {"from": 100, "value": "#D41F1F"},
  {"from": 10, "to": 100, "value": "#F8BE34"},
  {"to": 10, "value": "#118832"}
]}
```

`colorMode="block"` in classic means `backgroundColor` instead of `majorColor`;
colouring by trend uses `trendColor` with `> trendValue | rangeValue(...)`.
Single values must receive a number: `tostring()` in the SPL breaks both colouring and
formatting. Use `unit`, `unitPosition`, `numberPrecision` instead.

## Tables

Per-column formatting lives in `options.columnFormat.<field>`, each property a value or
an expression over the table:

```json
"options": {"columnFormat": {
  "status": {"rowBackgroundColors": "> table | seriesByName(\"status\") | matchValue(statusColors)"},
  "bytes":  {"rowBackgroundColors": "> table | seriesByName(\"bytes\") | rangeValue(byteRanges)"}
}},
"context": {
  "statusColors": [{"match": "failed", "value": "#D41F1F"}, {"match": "ok", "value": "#118832"}],
  "byteRanges": [{"from": 1000000, "value": "#F8BE34"}, {"to": 1000000, "value": "#FFFFFF"}]
}
```

Classic `<format type="color">` with `<colorPalette type="map">` → `matchValue`;
`type="list"` with `<scale type="threshold">` → `rangeValue`; `type="minMidMax"` has
no exact equivalent (use ranges). `<format type="number">` → set `unit` and precision on
the column in the editor. Row numbers → `showRowNumbers: true`; `overlay` →
`dataOverlayMode` (`heatmap`, `highlow`). `count` keeps the page size.

## Time ranges

- A classic time input **without** a token is the global picker: searches with no
  `<earliest>` follow it. The script names its token `global_time` and sets
  `defaults.dataSources["ds.search"].options.queryParameters` to
  `$global_time.earliest$`/`$global_time.latest$`, which applies to every `ds.search`
  without its own `queryParameters`.
- `ds.chain` data sources inherit time from their base; `queryParameters` on a chain do
  nothing.
- A classic search with no time range and no global picker is reported: set an explicit
  window rather than trusting a default.
- `defaultValue` of a time input is a string `"-24h@h,now"`, not an object.

## Theme

`theme="dark"` on the classic root becomes `theme="dark"` on the Studio wrapper. Hard-coded
colours chosen for one theme (white text, black backgrounds in `<html>` panels) may become
unreadable in the other; check markdown panels and explicit series colours in both.
