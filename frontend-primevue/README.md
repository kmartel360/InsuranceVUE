# Vue 3 + TypeScript + Vite

This template should help get you started developing with Vue 3 and TypeScript in Vite. The template uses Vue 3 `<script setup>` SFCs, check out the [script setup docs](https://v3.vuejs.org/api/sfc-script-setup.html#sfc-script-setup) to learn more.

Learn more about the recommended Project Setup and IDE Support in the [Vue Docs TypeScript Guide](https://vuejs.org/guide/typescript/overview.html#project-setup).

## Component builder layouts

The Component Editor and the step builder's Edit Component dialog offer
**Layout: Standard / Compact** for schema-driven forms. The choice is saved as
`field_schema.layout` (`"standard"` or `"compact"`); an omitted setting keeps the
existing Standard layout. No database migration or coverage-data change is needed.

Compact uses inline labels, small controls and bordered groups with separated
rows, following the rewrite Auto/Home forms. Consecutive ungrouped fields share
a panel; named groups retain their order, labels and configured colors. Panels
use two columns when the form container is at least 52rem wide, and stack below
that width (including narrow live previews). Standard field widths/offsets remain
saved but do not position individual compact rows. Helper text, required markers,
conditional visibility, dependent options, defaults and calculations still apply.

The live preview and runtime use the same `DynamicForm` renderer. Changing a
library component affects every application/coverage screen using that component.
It does not restyle hardcoded fields beside it, table/repeater components, property
location containers or Vueform schemas.
