# Local CAD explorer handoff

Feature #21 is on `feat/interactive-cad-explorer`, stacked on PR #25.
Select a component and choose **View 3D model** to import an authorized
local STL, triangulated OBJ, or STEP file. STEP requires the optional
`cad` extra when running from source.

Left-drag orbits, right-drag pans, and the wheel zooms. The component tree
selects, highlights, and hides imported parts. Click a rendered part to select
it and use **Open selected component details** to return to its catalog page.
Files use original model coordinates. There is no validated assembly placement
or authoritative dimension metadata in the current catalog.

The authorized Studica 62534 candidate STEP file imported and rendered
11,208 triangles on Windows with the optional Open Cascade backend installed.
The file was kept outside the repository. STL and OBJ fixtures cover
loading without that backend, and GUI tests cover selection, hide, orbit,
pan, reset, and rejection of malformed imports.

Full pytest returned 362 passed and 5 Windows symlink privilege skips.
Ruff, compileall, and the diff check passed. Next is the integrated
Windows build and outside-checkout testing.
