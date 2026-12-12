# Execution reference

## Requirement → action → evidence → delivery

Build a case-specific checklist before generating. For each requirement store its source (file and key/element ID), planned action, measurable check, and output path. Include panel count/order/direction, per-stage object count and role, connections, asset assignments, protected labels/regions, style tokens, dimensions/formats and each output_contract field. Mark not-applicable checks explicitly rather than filling fictional values. Check axes, units, legends and scientific glyphs when present; do not add statistics, scales or sample sizes absent from inputs.

### Inventory and precedence

Inspect SVG XML *and* rendered originals. Node counts in XML alone do not equal biological object counts: one object can have many paths or many `<use>` instances. Record semantic object groups, stage order and edges separately, with stable IDs and source evidence. Distinguish decorative background from encoded colors. Keep raw originals unchanged outside output. `svg_guard.py inventory` captures dimensions, visible text content, IDs, references and presentation attributes, and a SHA256. Inspect CSS stylesheets, inheritance, transforms, clipping and `<use>` manually as these are not resolved by the helper.

Priority: explicit case requirements > supplied style/asset map/terms > confirmed series reference > inferred consistent defaults. If explicit rules conflict, resolve from task context or report ambiguity; do not silently discard either. A term table authorizes only the listed replacements, not translation of all labels. Preserve numbers, formulae, units, superscripts, Greek letters and scientific capitalization. Preserve experimental units and SD/SE/CI distinctions; there is no need to recalculate statistics for a pure illustration task.

### Shared specification (adapt to the case, no fixed palette)

Save canvas size/units; panel order, direction, spacing and margins; background; semantic role→color; object scale/aspect and canonical asset; stroke widths/caps/joins; arrow geometry; font family with installed fallback, weight and sizes; legend treatment and label placement. Distinguish fill for semantic categories from shading. Never apply one global fill replacement across scientifically distinct classes. Keep axis ranges/ticks untouched unless explicitly requested. Verify fonts are installed and render required glyphs; optional outlined text should retain accessible original labels and an editable text source.

Maintain a configuration version with origin and locked tokens, not just prose. Asset registry entries should include role, source path, SHA256, viewBox, canonical symbol ID, intended stages and any source crop/transform. Instance entries should identify panel, stage, semantic object ID, asset ID, count and placement. A reverse lookup should reveal which instances would be affected by an asset replacement.

### Image generation and editing

Read the provided tool documentation/resources; discover credentials only through approved runtime mechanisms and never log them. Submit the actual permitted reference assets. Prompt with: requested change; reference precedence; canonical role/asset assignments; panel orientation/order; exact per-stage counts and directed edges; locked scientific content; palette/stroke/type; output dimensions and transparent background only if appropriate. Request a clean reusable object layer when exact whole-panel generation would risk topology or text. Give the generated canonical object to subsequent calls as a reference rather than generating it independently for each panel. Retain model-returned artwork and actual invocation metadata in work/provenance, subject to contract.

Inspect each response. Model text and scientific geometry are not authoritative. Reconstruct labels and directed edges from original evidence as editable SVG. Use the model-produced artwork for appearance where appropriate, preserving required supplied objects. If the tool is unavailable, make one documented diagnostic attempt through the documented interface, complete permitted deterministic edits, and report the unmet image-model requirement; do not falsely mark success. Budget roughly 15% for inspection/specification, 50% generation/assembly, 25% verification/repair, 10% delivery. Batch independent object requests only if supported; avoid regenerating an entire series to repair one label. Stop retries on persistent tool failures or the runtime budget, retaining valid work and truthful status.

### SVG assembly and incremental replacement

Reuse canonical `<symbol>`/`<use>` or named `<g>` structures. Namespace IDs per imported asset, rewrite its href/url(#id) references, and preserve gradients, masks, defs and clip paths. Compute the placement transform from source viewBox into the target box with aspect ratio preserved. Do not copy a fragment and discard its dependencies. Keep text and edges separate from artwork. For cross-panel SVG files include their own required defs or embed safe local assets so output is portable; remove dangling absolute source paths. A flat raster can serve as a preview or localized artwork, not a substitute for required editable object structure.

For adding/replacing a panel, load the previous style and asset registry first. Identify the affected role/stage, update that canonical asset/version only when authorized, and propagate to all relevant instances. Recheck untouched panels too. Do not alter node count, stage order, dimensions or arrow direction as a side effect of matching style.

`svg_guard.py patch` applies an explicit ID→presentation-attributes plan. It does not infer the case or import assets. It refuses content/geometry attributes and missing/ambiguous IDs. For other edits write a case-specific script with assertions against the frozen inventory. Labels changed by an authorized term map require explicit before/after assertions. Do not overwrite originals.

### Validation and result contract

Structural: parse XML; unique IDs; correct canvas; all local hrefs/paint servers resolve; no missing external files. Semantic: compare the frozen per-stage object counts, edge directions, orientation, all exact labels/numbers/units and asset assignments. Record observed, expected and tolerance (zero for discrete counts and protected strings). Appearance: render all panels, make a contact sheet, inspect each at final size and compare shared roles, fills, fonts and stroke width. Check label overflow, crop, arrowheads, legend mapping, small glyphs and contrast. XML checks cannot substitute for this step. Include image dimensions/resolution and editable-source checks where required.

Use the real output_contract in its original representation. If it contains a JSON Schema, validate result.json against that exact schema with a schema validator. If it is prose or a custom structure, enumerate every specified field and type and implement those checks; do not treat it as a JSON Schema automatically. The auxiliary delivery checker takes paths via JSON Pointers explicitly derived from that contract. Reopen files and test paths from the runtime output directory. Run any provided official validator without modifying it. If no official validator exists, say so. Do not create a generic success-only result object.

For reproducibility run the deterministic assembly in a new work directory and compare semantic inventories and source hashes. Model calls may be nondeterministic: preserve and reuse accepted generated assets for this rerun. Distinguish tooling tests, complete synthetic pipeline tests, and actual model/harness comparisons. Never claim that a deterministic demo proves model behavior or formal-case performance.
