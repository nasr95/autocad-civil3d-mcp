---
name: site-grading
category: workflows
description: Grade a site in Civil 3D - existing ground, street levels, plot FGL and FFL, slopes, ramps and stairs, drainage check, and cut and fill balance. Use for grading, levels, تسوية, مناسيب, ميول, الحفر والردم, تصريف مياه الأمطار.
tags: [workflow, grading, levels, slope, drainage, earthwork, ramp]
mode: guide
---

# Site grading

A guide to follow step by step, not code to run. Work from the street to the plot: streets fix the kerb levels, the
kerb fixes the plot, the plot fixes the building.

## 1. Agree the inputs first

Ask once, in one message, for whatever is missing:

| Input | Why |
|---|---|
| Survey: points, contours or an existing surface | the ground everything starts from |
| Levels that cannot change: existing roads, buildings, manholes, neighbours | the grading must meet them |
| Slope limits for streets, paving, lawns and ramps | from the project's code |
| Plot level rule: height above the kerb, floor above ground | FGL and FFL |
| Where storm water may leave the site | every slope leads there |
| Compaction or shrink factor | without it cut and fill is only geometric |

Limits come from the user or the project's code. If the user has none, offer these as **starting values to confirm**,
never as the code: paved areas 1% to 5%, street cross fall 2%, accessible route up to 5%, ramp up to 1:12 with
landings.

Sort every level into three lists before designing: **fixed** (existing roads, manholes, neighbours' ground), **controlling**
(what you decide and others follow: FFL, entrances, inlets) and **flexible** (lawns and banks, which absorb the
differences). Change flexible levels first and fixed ones never.

### Level marks

Use one mark for one meaning on every sheet, and put this table in the legend.

| Mark | Meaning | بالعربي |
|---|---|---|
| EG (or NGL) | Existing ground, read from the survey surface | منسوب الأرض الطبيعية |
| CL | Road centreline, read from the design profile | محور الطريق |
| HP, LP | High and low point of a street profile; every LP needs a storm inlet | نقطة عليا، نقطة دنيا |
| BC, TC | Bottom and top of curb | أسفل البردورة، أعلى البردورة |
| PL | Property line, at the back of the sidewalk | حد الملكية |
| FGL | Finished ground level | منسوب الأرض النهائية |
| FFL | Finished floor level, the ±0.00 of the building | منسوب تشطيب الدور الأرضي |

Slopes have names too: **longitudinal** along the axis (الميل الطولي), **cross slope** across the carriageway
(الميل العرضي). An arrow always points down the slope.

Derive the levels in this order, never from the building back to the street:

1. CL from the street profile.
2. BC = CL - cross slope x half the carriageway.
3. TC = BC + curb height.
4. PL = TC + sidewalk slope x sidewalk width.
5. FGL at the building = the highest PL in front of the plot + yard slope x distance to the building.
6. FFL = FGL + the floor height above ground, then round it and check the step at every entrance.

## 2. Concept before levels

Put this on one sheet and get the user's yes. A precise model of a wrong concept is still wrong.

1. Start from the outlet: the lowest fixed point that may take the water. Every area must reach it by falling.
2. Mark the high points, the low points and the drainage areas, with a flow arrow in each. If an arrow stops before the
   outlet, there is a pond.
3. Draw the accessible route first, from the street to every main entrance. If it does not fit, the plan itself has to
   change.
4. Write a level budget between the two fixed ends: which part is taken by slopes, by stairs and ramp, by walls. Put a
   large difference into one strip instead of tilting the whole site.
5. Write first levels at about ten points only: corners, doors, top and bottom of stairs, main inlets.

## 3. Existing ground

1. Build the surface from the survey: `c3d_surface_create`, `c3d_surface_add_points`, `c3d_surface_add_breaklines`
   along kerbs, walls and channels, then an outer boundary with `c3d_surface_add_boundary`.
2. Check it before using it: `c3d_surface_info` for the lowest and highest level. A level of 0 among levels near 600 is
   a survey error; ask, do not delete it silently. A wrong point only a few metres off does not show in the lowest and
   highest level: look for small closed contours around one point.
3. `c3d_grading_check` on the existing ground shows where it is steep or flat.

## 4. Streets and kerbs

1. Make the ground profile along each street with `c3d_profile_from_surface`, then the design profile with
   `c3d_profile_create_layout`. Meet the fixed levels at both ends.
2. Give the kerb lines their levels: `c3d_grading_set_slope` on a 3D polyline or feature line, with a start level and a
   slope or an end level.
3. Check them with `c3d_grading_segments` against the smallest and largest slope.

Read the longitudinal slope **along each axis**, not the slope of the surface under it. A mass grading surface can fall
well toward the outlet while a street that follows the contours lies almost level. Make the profile keep the least
slope between one high point and the next low point.

At a junction all streets must agree on one level. Fix the main street first and bring the side street to it.

The line that matters to the plot is the **back of the sidewalk**, not the street centreline. Work it out across the
section: down with the cross fall to the kerb, up the kerb, up with the sidewalk's fall toward the street.

Two levels at one place (kerb, wall, plots at different levels) need two lines a small distance apart, for example
0.02 m. Feature lines that cross in the same site share one level at the crossing, and the last one edited wins: keep
separate groups in separate sites (`c3d_site_create`).

## 5. Plot levels

1. `c3d_grading_plot_levels` with the plots and `front_lines`. Its defaults (0.15 above the highest kerb, floor 0.30
   above that) are only defaults: pass the user's own rule.
   Use the highest point of the sidewalk in front of the plot, never its average: street water enters at the high corner.
   Check that the height above the kerb is enough for the fall along the whole path: house to the side high point, then
   side high point to the sidewalk.
2. Give the back yard its own way out: raise it so that it drains past the side of the house, or put an inlet in its
   corner. It must not drain into the neighbour.
3. Check the driveway piece by piece. A gentle average can hide one steep piece at the start.
4. Compare neighbours. A large step between two plots needs a retaining wall or a change of level; list every one.
5. `c3d_grading_pad_volume` gives the level where cut balances fill for each plot. Use it to choose between levels that
   already drain to the street, not instead of draining.

**A building with doors on two levels:** fix the door on the fixed street first, take off the floor height to get the
lower door, and that sets the level of the plaza in front of it. When the architect changes the floor height, the whole
chain moves; say so before editing.

## 6. Plazas, ramps, walls and green areas

- **Plaza:** one plane that falls away from the doors, so the line of doors stays level. Catch the water before the
  sidewalk or the stairs. Give benches and planters their levels from the surface.
- **Stairs and ramp:** `c3d_grading_ramp` and `c3d_grading_stairs` give lengths, landings and risers. Choose a height
  that divides evenly by the riser. A ramp that runs back and forth needs an odd number of runs to come out on the far
  side. Stop the water above the first step. In the surface, a flight is a line at its top and one at its bottom, not
  every step.
- **Walls:** top of wall (TW) is the soil behind plus a small upstand; bottom of wall (BW) is the finished ground you
  see, not the footing. List station, TW, BW and height. Soil held between two walls needs its own drain. Structure and
  soil stability belong to the structural and geotechnical engineers.
- **Parking:** let it fall to a line in the aisle, not under the cars, with a high point at the entrance between street
  water and parking water. In accessible bays check the **combined** slope: root of (long slope² + cross slope²). 2% and
  1% together are 2.24%.
- **Green areas:** design them as part of the drainage. Keep the soil below the paving edge. Where a path crosses a
  swale, raise the path and pass a culvert under it.

## 7. Design surface

Make one surface per area (street, plots, plaza, garden, parking), so a change stays in its place. Kerbs, pad edges and
ramp edges are breaklines, spot levels are points, then the outer boundary; use a hide boundary for each building. Then
make the full surface, for example FG-ALL, and paste the parts into it with `c3d_surface_edit` (`op: paste`). The last
one pasted covers the ones before it. The existing ground stays as it was. At the site edge the design must meet the
existing ground or a wall.

## 8. Storm water check

An arrow and an inlet do not prove that the drainage works.

1. `c3d_hydrology_catchment_area` for the area of each inlet, then `c3d_hydrology_rational` with the rainfall intensity
   and runoff coefficients from the user or the authority. Never supply an intensity yourself.
2. Compare the total with the allowed discharge. The extra must be stored: (inflow - outflow) x duration. One duration
   is only a first estimate; the drainage engineer tests several.
3. Ask what happens when each inlet is blocked. The water must leave by a street, below every floor level. Draw that
   path on the sheet.

## 9. Checks that must pass

| Check | Tool | Pass when |
|---|---|---|
| Slopes | `c3d_grading_check` per area, with that area's limits | no worst place outside the limits, or each one explained |
| Ponding | `c3d_hydrology_low_point` inside each plot and plaza | the lowest point is on the edge or at an inlet |
| Path of water | `c3d_hydrology_flow_path` from the high corners | it ends at a street or inlet, never at a building |
| Accessible route | `c3d_grading_segments` along it | within the ramp and walkway limits |
| Earthwork | `c3d_surface_volume` with `base` = existing, `comparison` = design | cut, fill and net reported with the factors used |

Look for problems in this order: safety, water, accessibility, meeting the edges, then appearance. Water that reaches
a door comes before a slope that is a little over.

If one fails, change the level that causes it, rebuild and run **all** the checks again: raising a plot to drain it also
changes the volume.

## 10. Earthwork

- Give cut and fill separately. A net of zero can hide thousands of cubic metres moved inside the site.
- Volumes to the finished level only compare options. For cost, build the formation surface: finished level minus the
  layers under each area, with thicknesses from the user. The answer can change from importing soil to a surplus.
- To adjust the balance, start with the largest area: area x height change is the volume you gain.

## 11. Annotate and report

Label with `c3d_grading_label_levels`. Write a level wherever the slope changes: corners, doors, top and bottom of
stairs, landings, high points, inlets, wall ends. Write the slope beside each arrow, and explain FFL, FGL, TW and BW in
the legend. Report the levels table (plot, kerb, FGL, FFL), slopes against limits, low
points, cut, fill and net, then the assumed values. Say plainly that volumes exclude topsoil, pavement layers and
foundations unless they were modelled.

## Without the plugin (Civil 3D 2013 to 2025)

`civil_surface_create`, `civil_surface_add_data`, `civil_surface_elevations`, `civil_profile_from_surface`,
`civil_profile_create` and `civil_volume_surface_create` cover the surfaces, profiles and volumes. Work out slopes from
levels read at two points: difference in level / distance x 100. For streets: `civil_alignment_from_polyline` for each
axis, `civil_profile_from_surface` for its ground line, `civil_profile_create` for the design line, then
`civil_profile_info` with the PVI stations gives the levels to work out every longitudinal slope. The plot level, pad and water path tools are not
available there; say so instead of guessing.
