# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The texts every client loads are shorter again: naming the Blender tools had put the search tool 5 tokens over its
  limit of 650.
- A new demo film (2:31): the 3D part is longer, with a drone view of the whole site down to its streets, and one villa with its levels.

## [0.0.6] - 2026-12-26

### Changed

- **The project is now called Urban Cad_Civil3D MCP** (it was autocad-civil3d-mcp). The repository is
  `nasr95/Urban-Cad_Civil3D-MCP`; GitHub sends the old address on to it. The package, the command and the Claude Code
  plugin are `urban-cad-civil3d-mcp`, and the marketplace is `urban-cad-civil3d`. The commands `autocad-mcp` and
  `autocad-civil3d-mcp` still start the server. Installs pinned to an earlier version keep their old names.

### Added

- 17 `blender_*` tools that work in the Blender the user has open, through a small add-on (`blender-addon-0.0.6.zip`,
  or `urban-cad-civil3d-mcp blender-addon`): status, `blender_plan_import`, scene list, object information, a picture of
  the viewport or the camera, add, move and delete objects, materials (also by drawing layer), sun and sky, camera,
  import, export, render, save, undo and Python code.
- `blender_plan_import` puts the open plan in the current scene at its levels. Run again, it renews only the plan's
  collection and keeps the materials given to its buildings.
- The add-on listens on 127.0.0.1 only, with a new token at every start. Python code is refused until the user allows it
  in Blender, and again after a restart.
- The settings `BLENDER_TOOLS=off` and `BLENDER_LINK_PORT`.

The Blender part follows the design of MCP for Blender 2.3.4 by Siddharth Ahuja, the last release under the MIT licence.
Nothing of its later GPL releases is used, and its asset services, generators and usage data are left out.

### Fixed

- Buildings in a Blender scene had shaded edges; their walls are flat now.

### Not in 0.0.6

- The Blender add-on was tried on Blender 5.3 only.
- The items listed under "Not in 0.0.5" and below.

## [0.0.5] - 2026-12-26

### Added

- `drawing_export_blender`: the open plan as a 3D scene in Blender, in metres and on the drawing's own coordinates.
  Closed outlines and hatches become buildings, roads, paving, plots, green areas and water; blocks and circles become
  trees. The ground takes its levels from a Civil 3D surface or from spot levels. Heights are given by layer. The answer
  names the layers it guessed, the heights it assumed and what it left out. `.blend` starts the installed Blender in
  the background (`BLENDER_PATH`, `BLENDER_TIMEOUT_S`), with an optional preview picture; `.json` needs no Blender.
- The capability `blender` in `system_capabilities`, and the error kind `blender_failed`.

### Fixed

- The weekly workflow that tests against the newest libraries had a repeated key since 0.0.4 and did not start.

### Not in 0.0.5

- The Blender scene is a massing model: no facades, no kerbs and no materials of a finished render.
- The items listed under "Not in 0.0.3" and below.

## [0.0.4] - 2026-12-26

### Security

- The libraries pinned in `uv.lock` are up to date: Dependabot reported 82 alerts on the old ones (Pillow, Authlib,
  certifi, PyJWT, mcp, dnspython and others). The lock is what CI and the Glama image install. A new `uvx` install
  takes the newest versions the ranges allow, so it did not use the old ones. One medium alert on Pillow has no fixed
  version yet.
- The GitHub workflows only get read access to the repository.

### Changed

- The pattern that reads an ISO 286 fit code is written without an overlapping range (CodeQL). It accepts the same codes.

### Not in 0.0.4

- The items listed under "Not in 0.0.3" and below.

## [0.0.3] - 2026-12-26

### Added

- `cad_batch` runs Civil 3D steps. The `civil_*` tools run in it like any other step and roll back with the rest when a
  step fails: tried on Civil 3D 2026 (points added to a surface, an alignment and a profile, all undone and read back)
  and on 2027 (a new surface and a survey point).
- The plugin's tools (`c3d_*`, `aca_*`, `acad_*`) run in it too. Reading ones run in any batch. Editing ones need
  `on_error="stop"` or `"continue"`, as a batch cannot promise to roll the plugin back; without it nothing runs and the
  answer says so. The tools that run code stay outside.
- `SECURITY.md`: how to report a problem, and what the tool can reach.

### Changed

- The texts of `cad_batch`, `call_tool` and `search_tools` explain their parameters: how one step feeds the next, where
  the target's parameters go, how to word a search.

### Fixed

- `layer_delete` in a running AutoCAD names the missing layer. It answered with a raw COM error.

### Tested

- All 18 `civil_*` tools on Civil 3D 2026.

### Not in 0.0.3

- Plugin steps in a batch were tested against a simulated plugin, not inside Civil 3D. Undoing them from a batch is not
  offered.
- The items listed under "Not in 0.0.1" and "Not in 0.0" below.

## [0.0.2] - 2026-12-26

### Changed

- The six tools an assistant sees first (`search_tools`, `describe_tool`, `call_tool`, `cad_batch`, `drawing_info`,
  `entity_list`) now say when to use each one, when another fits better, what it returns and how it fails. Every
  parameter has a description. The list costs about 660 more tokens per session (1,688 instead of 1,026).
- The server introduces itself as "AutoCAD & Civil 3D MCP" with its own version. It showed the name of the original
  project and the version number of a library. `system_about` lists the projects it is built on.

### Added

- `glama.json`, so the Glama listing names its maintainer.

### Fixed

- A call made with no drawing open answers with the kind `no_document` and says to open or create one. It read as a
  failed operation, with the advice to check the drawing.
- `layer_delete` on a DXF file refuses a layer that does not exist. It answered `ok` with nothing deleted.
- The description of `operation_id` said a restart forgets it. It has been kept on disk since AutoCAD MCP Pro 1.8.0.
- The description of `analysis_entity_stats` claimed that no other server has it. The claim is removed.

### Not in 0.0.2

- The items listed under "Not in 0.0.1" and "Not in 0.0" below.

## [0.0.1] - 2026-12-25

### Added

- The `site-grading` skill has a table of level marks in English and Arabic (EG, CL, HP, LP, BC, TC, PL, FGL, FFL),
  the order in which they are derived from the street to the floor, and the check of the longitudinal slope along each
  street axis.

### Fixed

- A surface, profile, alignment or point made by a `civil_*` tool now shows at once. Civil 3D did not
  repaint its view after a change made over COM, so the result stayed hidden until the next command.
- `civil_profile_create` and `civil_profile_info` take the end station that `civil_alignment_list` reports. It is
  rounded, and a station a fraction of a millimetre past the end was refused.

### Not in 0.0.1

- The items listed under "Not in 0.0" below.
- `entity_delete_many` still refuses Civil 3D objects such as surfaces: its check reads a DXF copy, which leaves them out.

## [0.0.0] - 2026-12-24

Alpha 0.0, the first release of autocad-civil3d-mcp. One server and one plugin
made from three open-source projects: AutoCAD MCP Pro 1.9.0, Civil 3D MCP 1.5.0
and Nodal.AcadMcp 0.3.3. Their own history is in [docs/upstream](docs/upstream/README.md);
this project does not continue their version numbers.

### Added

- Three skills for site work, served by `c3d_skills_search` and `c3d_skills_read`
  and shipped in the Claude Code plugin: `land-subdivision`, `site-grading` and
  `site-plan-review`. The last one has a table of slope limits with their sources.
- `docs/upstream/`: the changelogs, plans and documents of the original projects, apart
  from this project's own history.
- A copyright line in `LICENSE` and a list in `NOTICE` for what this project added.
- 438 plugin tools beside the 260 core tools: `c3d_*` (Civil 3D), `acad_*` and
  `aca_*` (AutoCAD and AutoCAD Architecture), found by the same `search_tools`
  in English and Arabic.
- Tool packs `civil3d`, `civil3d_cad`, `acad_plugin` and `aca`, and the setting
  `PLUGIN_TOOLS=auto|on|off` (`auto`: on Windows only).
- One plugin for Civil 3D 2026 and 2027. The Nodal tools run behind its token,
  drawing lock, edit permission and audit log.
- `CAD_VERSION`: the year of the AutoCAD to attach to, from 2013 to 2027.
- 18 `civil_*` tools for Civil 3D 2013 to 2027 over its COM interface, without the
  plugin: surfaces, cut and fill, alignments, profiles, COGO points and parcels
  (pack `civil3d_com`).
- Scripts that build the plugin with the compiler inside AutoCAD, pack the
  autoloader bundle, and install or remove it.

### Changed

- `search_tools` understands common Arabic drafting and civil words for every tool, not only the plugin's.
- `CIVIL3D_MCP_READ_ONLY=1` makes the whole server read-only.
- The package is installed from GitHub; it is not on PyPI.
- With `PLUGIN_TOOLS=auto` the plugin tools are listed only when AutoCAD 2026 or later is installed.

### Fixed

- `hatch_set_gradient` works in every AutoCAD release; it asked for the colour object of 2025 and 2026 only.
- Before AutoCAD 2018, saving a DWG or a template uses the 2013 format instead of failing.

### Not in 0.0

- `run_csharp`, `run_lisp` and `send_command` of Nodal.AcadMcp.
- Nodal's own ribbon, status window and HTTP bridge.
- A plugin build for Civil 3D 2025 or earlier.
