<script setup lang="ts">
import { useId } from "vue";

withDefaults(defineProps<{ title?: string; tone?: "blue" | "neutral"; collapsible?: boolean }>(), {
  tone: "blue",
});
const id = useId();
</script>

<template>
  <component
    :is="collapsible ? 'details' : 'section'"
    :open="collapsible ? true : undefined"
    :aria-labelledby="title ? id : undefined"
    class="commercial-coverage-group"
    :class="`tone-${tone}`"
  >
    <summary v-if="title && collapsible" class="group-title group-toggle">
      <h3 :id="id" class="m-0 text-sm font-semibold">{{ title }}</h3>
      <i class="pi pi-chevron-down toggle-icon" aria-hidden="true"></i>
    </summary>
    <h3 v-else-if="title" :id="id" class="group-title m-0 text-sm font-semibold">{{ title }}</h3>
    <slot />
  </component>
</template>

<style scoped>
.commercial-coverage-group {
  --control-height: calc(
    var(--p-form-field-sm-font-size) * 1.5 + var(--p-form-field-sm-padding-y) * 2 + 2px
  );
  --row-pad-x: 0.85rem;
  --row-pad-y: 0.5rem;
  --band-pad-y: calc(var(--row-pad-y) + (var(--control-height) - 1.25rem) / 2);
  --group-line: color-mix(in srgb, var(--p-blue-500) 30%, var(--p-content-background));
  --group-head-text: color-mix(in srgb, var(--p-blue-500) 50%, var(--p-text-hover-color));
  --group-heading: color-mix(in srgb, var(--p-blue-500) 13%, var(--p-content-background));
  min-width: 0;
  border: 1px solid var(--group-line);
  border-radius: 0.5rem;
  background: color-mix(in srgb, var(--p-blue-500) 6%, var(--p-content-background));
  overflow-wrap: anywhere;
}
.tone-neutral {
  --group-line: var(--p-content-border-color);
  --group-head-text: var(--p-text-color);
  --group-heading: var(--p-content-hover-background);
  background: var(--p-content-background);
}
.group-title {
  padding: var(--band-pad-y) var(--row-pad-x);
  line-height: 1.25rem;
  color: var(--group-head-text);
  background: var(--group-heading);
  border-bottom: 1px solid var(--group-line);
  border-radius: 0.5rem 0.5rem 0 0;
}
.group-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  cursor: pointer;
  list-style: none;
}
.group-toggle::-webkit-details-marker {
  display: none;
}
.group-toggle:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
details:not([open]) > .group-toggle {
  border-bottom: 0;
  border-radius: 0.5rem;
}
details:not([open]) > .group-toggle .toggle-icon {
  transform: rotate(-90deg);
}
</style>
