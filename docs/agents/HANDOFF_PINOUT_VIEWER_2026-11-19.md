# Pinout viewer handoff

Feature #20 is on `feat/interactive-pinout-viewer`, stacked on PR #24.
Open **Components**, select myRIO-1900 or MXP-MD2, then choose **View pinout**.
The searchable diagram and table synchronize selections. The proposed MD2
allocation tab checks analog ownership, channel capacity, MXP reservation,
and the J7 reference voltage range.

The NI reference covers physical MXP A/B and MSP C pin identifiers from
[NI document 376047C](https://download.ni.com/support/manuals/376047c.pdf),
figures 3 and 4. MD2 data comes from the project's reviewed electrical
reference and represents logical functions and connector names. Installed
revisions remain unknown. A different or unmatched revision hides mappings.

Full pytest passed with 358 passed and 5 Windows symlink privilege skips.
The first run had one intermittent recent-session ordering failure. That
case passed in isolation and in the full rerun. Ruff, compileall, and
the diff check passed.

Next phase is #21, local CAD import and interactive assembly viewing.
Physical board validation and authorized wiring remain separate.
