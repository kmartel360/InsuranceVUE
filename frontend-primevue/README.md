# Vue 3 + TypeScript + Vite

This template should help get you started developing with Vue 3 and TypeScript in Vite. The template uses Vue 3 `<script setup>` SFCs, check out the [script setup docs](https://v3.vuejs.org/api/sfc-script-setup.html#sfc-script-setup) to learn more.

Learn more about the recommended Project Setup and IDE Support in the [Vue Docs TypeScript Guide](https://vuejs.org/guide/typescript/overview.html#project-setup).

## Component builder layouts

The Component Editor's live preview has **Desktop / Mobile** controls. Desktop
uses a 1100px canvas (the default); Mobile uses 390px. Scroll within the preview
to inspect a canvas wider than the panel. Switching devices preserves preview
values and does not change the saved component. Schema-driven Standard fields
also use the selected device's column widths, independent of the editor window.

Checkbox fields (including checkbox-group option labels) offer **Label position:
Default / Left / Right** in both component editors. The per-field setting is
`checkboxLabelPosition`. Default preserves the existing style: standalone
checkbox labels are left in Compact and right in Standard; checkbox-group
options remain right. Explicit Left/Right applies in preview and runtime without
changing saved values or label associations.

The Component Editor and the step builder's Edit Component dialog offer
**Layout: Standard / Compact** for schema-driven forms. The choice is saved as
`field_schema.layout` (`"standard"` or `"compact"`); an omitted setting keeps the
existing Standard layout. No database migration or coverage-data change is needed.

Compact uses inline labels, small controls and bordered groups with separated
rows, following the rewrite Auto/Home forms. Consecutive ungrouped fields share
a panel; named groups retain their order, labels and configured colors. Panels
use two columns when the form container is at least 52rem wide, and stack below
that width (including narrow live previews).

Compact also offers **Columns: Auto / One / Two**, saved as
`field_schema.compactColumns`. Auto preserves the original automatic layout
unless group placements are configured; One keeps every panel full width;
Two uses independent left/right stacks on wide containers. Each named group's
`placement` can be `auto`, `left`, `right` or `full`. Auto places the next panel
in the column with fewer panels. Full-width groups separate column sections.
On narrow screens each section stacks left first, then right, followed by its
full-width group. Within each column, group/field order is retained. One-column
mode follows the original field order unless a group order is saved, and retains
placement settings for later.
Ungrouped fields are never split arbitrarily; assign fields to named groups to
control their placement. Both component editors preserve these settings, and
the main editor previews them live.

Placement selectors use **Column 1 / Column 2** (stored as `left` / `right` for
compatibility). Multiple groups can use either column. Up/down buttons beside
each group save a numeric group `order`; within each column panels follow that
order. Full-width groups remain section boundaries, so moving a group past one
moves it into the neighboring section. Ordering also applies in One-column mode;
Standard layout and field/storage order are unchanged. Existing components
without saved group order continue to follow their field order.

Standard field widths/offsets remain
saved but do not position individual compact rows. Helper text, required markers,
conditional visibility, dependent options, defaults and calculations still apply.

The live preview and runtime use the same `DynamicForm` renderer. Changing a
library component affects every application/coverage screen using that component.
It does not restyle hardcoded fields beside it, table/repeater components, property
location containers or Vueform schemas.
