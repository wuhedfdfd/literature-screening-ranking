# Minimal synthetic example (not a formal case)

Create `demo.svg` containing:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="320" height="120" viewBox="0 0 320 120">
  <g id="object"><circle cx="60" cy="60" r="20" fill="#3388aa"/></g>
  <text id="label" x="100" y="65">Sample A</text>
</svg>
```

Create `plan.json`: `{"object":{"stroke":"#334455","stroke-width":"2"},"label":{"font-family":"sans-serif","font-size":"16"}}`.

```sh
python /skills/weekly-skill/scripts/svg_guard.py inventory demo.svg --out before.json
python /skills/weekly-skill/scripts/svg_guard.py patch demo.svg plan.json unified.svg
python /skills/weekly-skill/scripts/svg_guard.py inventory unified.svg --out after.json
```

Render with an installed SVG renderer and open it; verify unchanged Sample A text, circle count and canvas, and inspect the stroke/font. Repeating the same patch on the same original gives identical inventories. Empty plans, malformed XML/JSON, missing IDs and geometry edits fail with exit code 2. CSS stylesheets and inherited values require additional inspection; this script does not implement a CSS cascade.

A synthetic result might be `{"case_id":"demo","figure":"unified.svg"}`. Only for this example:

```sh
python /skills/weekly-skill/scripts/check_delivery.py result.json --case-id demo --path-pointer /figure
```

This does not specify the formal result schema. At runtime derive every output key and file reference from the actual case output_contract. See workflow.md for the required model/artwork stage and scientific checks: this tiny helper demonstration does not exercise an image model.
