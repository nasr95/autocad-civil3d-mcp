---
name: land-subdivision
category: workflows
description: Subdivide land into streets, blocks and plots in Civil 3D or AutoCAD - inputs to agree first, block split by count, frontage or area, corner returns, setbacks, area checks, dimensions and tables. Use for plot layouts, تقسيم الأراضي, مخطط قطع سكنية, ارتدادات.
tags: [workflow, subdivision, plots, parcels, setbacks, streets, land]
mode: guide
---

# Land subdivision

A guide to follow step by step, not code to run. The `c3d_*` tools need Civil 3D 2026 or 2027 with the plugin.

## 1. Agree the inputs first

Read the open drawing (`c3d_doc_info`), then ask once, in one message, for whatever is missing:

| Input | Why |
|---|---|
| Site outline (closed polyline) and drawing units | everything is measured from it |
| Street widths and which streets exist already | they decide the blocks |
| Plot rule: count, frontage width **or** target area | only one of them can lead |
| Minimum plot area and minimum frontage | to report the plots that fail |
| Setbacks: front, side, rear | building envelopes |
| Kerb return radius | junction corners |
| Land kept for parks, mosque, school, services | taken out before plots are counted |

These values come from the user or the local regulation, with the document, edition and page when there is one. Use the
newest edition, and keep apart what is **mandatory**, what is **guidance** and what is only an **example** from another
plan. When two sources disagree, show both and let the user choose. Never fill a value from memory. If the user says "use anything
for now", write each assumed value in the report as an assumption.

## 2. Lay out streets and blocks

1. Check the site outline: closed, no self-crossing, area as the user expects, metric coordinates and not degrees.
2. Draw street centrelines, then the street edges by offsetting half the width to each side.
3. Close one polyline per block, on its own layer. Two back-to-back rows need twice the plot depth.
4. Round the junction corners with `c3d_road_kerb_return` (two straight kerb lines and a radius).
5. For fire trucks and buses, draw the path and check it with `c3d_road_turn_check`. It is a simple check of radius and
   swept width, not a swept-path study.

Look at the levels before fixing the streets: a street that runs straight up a steep hill, or a low corner with no way
out for the water, is cheaper to change now. Aim for blocks whose streets can carry the water away.

Show the block areas and the street share of the land. Get the user's yes before splitting.

## 3. Split the blocks

Preview the first block with `c3d_doc_preview`, then run `c3d_subdivision_split` on each block:

- `block` and a `front_point` near the street side.
- One of `count`, `width` or `area`.
- `rows: 2` for back-to-back plots, with `depth` when the front row has a fixed depth.
- `remainder`: `distribute` spreads the leftover over all plots, `last` gives it to the last plot, `separate` keeps it
  as its own piece.
- `start_number` continues the numbering from the block before.

## 4. Check before drawing anything else

`c3d_subdivision_report` with the `block` outline. Do not go on until all of these hold:

- No overlaps, and no uncovered gap inside the block.
- The plot areas add up to the block area.
- Every plot meets the minimum area and frontage. List the ones that do not, by number and shortfall.
- Every plot has a street front.
- Plot numbers are unique and every plot has a land use.
- No plot is far out of line: more than three times the middle area is often a block that was not split, and a depth of
  more than three times the width deserves a second look. These two are warnings, not violations.

When something fails, undo your own change with `c3d_doc_undo`, change the rule and split again. Do not stretch single
plots by hand to hide a failure.

## 5. Setbacks and annotation

1. `c3d_subdivision_setbacks` with `front_lines` (the kerb or street lines), `front`, `side` and `rear`. Corner plots
   have two fronts: check them one by one. An empty or very narrow envelope means the plot cannot be built as it is.
2. `c3d_subdivision_dimensions` writes each side length once.
3. `c3d_subdivision_tables` draws the area and corner coordinate tables, in Arabic (`lang: ar`) or English.
4. `c3d_stakeout_export` writes the corners for the surveyor when asked.

## 6. Report

Give a table: site area, streets, open space and services, net plot area, each with its percentage. The parts must add
up to the site area. Percentages from other approved plans are examples to compare with, not limits. Then the number of
plots with the smallest, average and largest area. Then list failing plots and assumed values. Say that the layout is a
draft until the authority approves it.

## Without the plugin (older releases)

The split, setback and table tools are not available. Say so. With the core tools you can still compute the corners of
straight rectangular blocks, draw closed plots in one `entity_batch_create`, and read each area back from the drawing.

Next step for levels: the `site-grading` skill. To audit a plan that already exists: the `site-plan-review` skill.
