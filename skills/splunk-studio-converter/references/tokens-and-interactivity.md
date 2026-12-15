# Tokens and interactivity: finishing what the script reports as manual

The script converts the patterns that have one obvious Studio form. This file covers
the rest: how to resolve each `manual` entry by hand, and when to stop and tell the
user that a behaviour cannot be kept.

## Token namespaces

| You see | It is | Produced by |
|---|---|---|
| `$tok$` | A plain token | An input (`options.token`), `defaults.tokens.default`, a `drilldown.setToken` |
| `$tok.earliest$` / `$tok.latest$` | Halves of a time-range input | `input.timerange` with token `tok` |
| `$<ds name>:result.<field>$` | First result row of a data source | `options.enableSmartSources: true` on that data source |
| `$<ds name>:job.<prop>$` | Job metadata (`sid`, `resultCount`, `done`, `status`) | Same |
| `$eval:<name>$` | Value of an expression | `expressions.eval.<key>` with `"name": "<name>"` |
| `$condition:<name>$` | Boolean of a condition | `expressions.conditions.<key>` with `"name": "<name>"` |
| `$row.<field>.value$`, `$value$`, `$name$` | Click payload | Only inside an event handler |

Two keys that look interchangeable and are not:

- Smart Source tokens use the data source's **`name`**, not its `ds_...` key. A data
  source used this way should have a simple name (letters, digits, space, `-_.`).
- `showConditions` / `hideConditions` list the conditions' **object keys**; `$condition:x$`
  uses their **`name`**. The script always makes key and name identical; keep it so.

Token filters survive conversion unchanged: `|s` (quote), `|u` (URL-encode), `|h`
(HTML-escape), `|n` (no encoding).

## Drilldown

Converted automatically: `<set>` (from `$row.f$`, `$click.value2$`, `$click.name2$`,
literals; `$click.value$`/`$click.name$` on single, event and map) and one `<link>` →
`linkToSearch` / `linkToReport` / `linkToDashboard` / `customUrl`.

By hand:

- **`$click.value$` on a table or chart.** In classic it is the first column of the
  clicked row, not the clicked cell. Find that column in the table's SPL and use
  `{"token": "x", "key": "row.<first column>.value"}`.
- **`<unset>`.** `drilldown.unsetTokens` exists in Studio with
  `"options": {"tokenNames": ["a", "b"]}`. Add it next to the `setToken` handler;
  handlers in `eventHandlers` run in order.
- **`<condition field="f">`** (different action per clicked column). A handler can be
  restricted with `"options": {"fields": ["f"], ...}` on `drilldown.setToken` (check it in
  the editor on the target version); emit one
  handler per field. `<condition>` without `field` is the catch-all: no `fields`.
- **`<condition match="...">` / value-based routing.** No handler-level `if`. Compute
  the target in SPL (an extra column holding the URL or the token value) and set the
  token from `row.<that column>.value`.
- **`<eval>` in a drilldown.** Classic evaluates it once, on click. A Studio
  `expressions.eval` is recomputed whenever a token it reads changes. Set the raw value
  with `setToken`, then derive with an expression:
  `"eval": {"sel_label": {"name": "sel_label", "value": "$uppercase($sel$)"}}` and use
  `$eval:sel_label$`. Expressions use Studio's expression language (JSONata-like):
  `=` not `==`, `&` concatenates strings, `cond ? a : b`, functions prefixed with `$`.
  When the SPL `eval` cannot be expressed that way (`relative_time` with snap, `md5`,
  `searchmatch`), move the computation into the search and read it back with a Smart
  Source token.

Default classic drilldown: tables, charts and maps opened the search when clicked. The
script adds `drilldown.linkToSearch` (`type: auto`) to keep that; remove it if the user
never relied on it.

External `customUrl` targets can trigger a "redirecting to an external site" warning
unless the domain is trusted (`web-features.conf`, `[feature:dashboards_csp]`,
`dashboards_trusted_domain.<name> = <domain>`). That is a platform change for an
administrator, not something to add to the dashboard.

## Input `<change>` handlers

Typical intent and its Studio form:

| Classic `<change>` does | Studio |
|---|---|
| Sets a token another input's search needs | Nothing: use the token directly, mark the dependent input `isCascadingInput: true` |
| Shows panel A for value x, panel B for value y | Conditions `view_is_x: "$view$ = 'x'"`, `view_is_y`, used in `showConditions` |
| Sets `label` from the selected choice's label | Make the input's value carry what the SPL needs; labels are not exposed as tokens |
| `<unset>` other tokens on change | No equivalent; restructure so stale tokens are harmless (conditions on the current input) |
| Computes with `<eval>` | `expressions.eval` reading `$input$`, as for drilldown `<eval>` |

`<condition match="$value$ == &quot;x&quot;">` becomes `$tok$ = 'x'` (decode the XML
entities, replace `$value$` with the input's own token).

## Search handlers

The script converts `<done>`/`<progress>` that only copy `$result.f$`, `$job.sid$`,
`$job.resultCount$`, `$job.isDone$`, `$job.dispatchState$`. For the rest:

- **`<done><condition match="'job.resultCount' == 0">`** (show a "no data" panel):
  Studio has `"hideWhenNoData": true` on a visualization; for "show X when Y is empty",
  a condition such as `"$my search:job.resultCount$ = 0"`.
- **`<done><eval>`**: an `expressions.eval` reading `$<ds name>:result.f$`, guarded so it
  does not compute before the job finishes: `$name:job.done$ ? <expr> : ''`.
- **`$job.doneProgress$`** is 0–1 in classic; the Smart Source `job.percentComplete`
  is 0–100.
- **`<error>`, `<fail>`, `<cancelled>`, `<preview>`, `<finalized>`**: no equivalent.
  Say so; do not invent one.

## Visibility

`depends="$a$,$b$"` (all set) → `isSet($a$) and isSet($b$)` in `showConditions`;
`rejects` (any set) → `or` in `hideConditions`. Studio panels hide by condition, but
there is no row container: the condition is copied to every panel of the row.
`depends` on an **input** is not convertible; global inputs are always shown.

Empty-string choices (`<choice value="">All</choice>`) are dropped by Studio. Replace
the value with a sentinel (`*` when the SPL is `field=$tok$`, otherwise `none`), set it
as `defaultValue`, and replace `isSet($tok$)` with `$tok$ != 'none'`.
