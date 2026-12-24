---
name: site-plan-review
category: workflows
description: Audit an existing subdivision or grading plan without changing it - data errors, land budget, plots, slopes, accessibility, drainage and sheet content, with a sourced table of slope limits. Use for reviewing or checking a plan, تدقيق مخطط, مراجعة مخطط, اشتراطات, معايير الميول.
tags: [workflow, review, audit, checklist, criteria, accessibility, slope]
mode: guide
---

# Site plan review

A guide to follow step by step, not code to run. **Read only:** change nothing in the drawing while reviewing. List the
fixes and let the user choose.

## 1. Verdicts

| Verdict | Use it when |
|---|---|
| Pass | it meets a limit whose source you can name |
| Fail | it breaks such a limit, or the data itself is wrong (open plot, duplicate number, overlap) |
| Check | it differs from guidance or from an example, two sources disagree, or an input is missing |
| No limit available | nobody has given a sourced number; name who owns it, such as the municipality or the code |

Never write Fail against a number you remember, or against an example from another plan. Every Pass and Fail names the
document, edition and clause.

## 2. Data first

An error here spoils every number after it.

1. `c3d_doc_summary` and `c3d_doc_audit`: units, coordinate system, references, duplicate and zero-length objects.
2. `c3d_subdivision_report` with the `block` outline: closed plots, areas, overlaps, gaps.
3. Plot numbers unique, each plot with a land use, plots not hidden inside blocks.
4. `c3d_surface_info` on each surface: lowest and highest level make sense for the site.

## 3. Subdivision

- The land budget adds up to the site area, and land for services and open space exists.
- Count, smallest, average and largest plot. List the plots under the minimum that the user or the municipality gave.
- Every plot reaches a street. Corner plots have a setback from both streets.
- Street names and widths are written, and they agree with the measured widths.
- Compare the written dimensions with the drawn ones.

## 4. Grading and drainage

In this order: safety, water, accessibility, edges, appearance.

- `c3d_grading_check` for each area with its own limits, and `c3d_grading_segments` along the accessible route.
- `c3d_hydrology_low_point` in each plot and plaza, `c3d_hydrology_flow_path` from high corners and from doors. No path
  may end at a building or stop where there is no inlet.
- Every sudden level difference has a name: kerb, wall, stairs or fence.
- The design meets the existing ground at the boundary.
- `c3d_surface_compare_points` against check points, when the user has them.

## 5. Slope and level limits

The first column of numbers is what the source says. They are **not** a local code: use the project's own code when
there is one, and confirm the edition before citing. Leave a margin for construction, for example design 1.5% where the
limit is 2%.

| Item | Limit | Source |
|---|---|---|
| Walking surface, along | up to 1:20 (5%); steeper is a ramp | ADA 2010, 403.3 |
| Walking surface, across | up to 1:48 (2.08%) | ADA 2010, 403.3 |
| Ramp slope | up to 1:12 (8.33%) | ADA 2010, 405.2 |
| Ramp rise in one run | up to 760 mm | ADA 2010, 405.6 |
| Ramp landing length | at least 1525 mm | ADA 2010, 405.7 |
| Ramp handrails | when the rise is over 150 mm | ADA 2010, 405.8 |
| Step in a walking surface | 6.4 mm vertical, up to 13 mm beveled 1:2, above that a ramp | ADA 2010, 303 |
| Accessible bay and aisle | up to 1:48 in every direction | ADA 2010, 502.4 |
| Soil beside a building | falls away at least 5% for 3 m | IBC 2024, 1804.4 |
| Hard surface within 3 m of a building | falls away at least 2% | IBC 2024, 1804.4 |
| Gutter along the street | 0.5% preferred, 0.3% least | FHWA HEC-22, 4th edition |
| Sidewalk across, Saudi Arabia | 1% to 2% | Ministry road design audit guide, 1441 H, 4-7 |
| Paving least slope for rain, Saudi Arabia | 0.30% | the same guide, 5-2-1 |
| Paved outdoor areas of houses, Saudi Arabia | 1% to 2% | Ministry residential building requirements, 1446 H, 1-1-5 |
| House ground floor above mid sidewalk, Saudi Arabia | 0.30 to 1.20 m | the same requirements, 5-1-5 |

Two of these pull against each other: at least 2% away from the building and at most 2.08% on an accessible route leave
almost no margin. Show it to the user and agree the answer, such as a channel drain at the door.

No sourced number is given here for Egypt, for minimum plot area and frontage, for street widths, for service land or
for rainfall intensity. Ask for them.

## 6. The sheet

North arrow, scale, legend, plot numbers and dimensions, area table, street names and widths, levels where the slope
changes, slope arrows with values, revision table, and which stage the levels belong to (finished or formation).

## 7. Report

One table: number, item, place (plot, point or station), measured, limit, source, verdict, suggested fix. Start with the
Fail rows. Then list what could not be judged and what is needed to judge it. Finish with what was not checked.

## Without the plugin

`civil_parcel_list`, `civil_surface_info` and `civil_surface_elevations` read parcels, surfaces and levels in older
Civil 3D releases, and the core tools read closed polylines and text. Work out slopes from two levels: difference /
distance x 100. Water paths and overlap checks are not available there; put them under "not checked".
