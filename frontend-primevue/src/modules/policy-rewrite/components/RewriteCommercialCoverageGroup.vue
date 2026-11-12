<script setup lang="ts">
import { useId } from "vue";

withDefaults(defineProps<{ title?: string; tone?: "blue" | "neutral" }>(), { tone: "blue" });
const id = useId();
</script>

<template>
  <section
    :aria-labelledby="title ? id : undefined"
    class="commercial-coverage-group"
    :class="`tone-${tone}`"
  >
    <h3 v-if="title" :id="id" class="group-title m-0 text-sm font-semibold">{{ title }}</h3>
    <slot />
  </section>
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
</style>
