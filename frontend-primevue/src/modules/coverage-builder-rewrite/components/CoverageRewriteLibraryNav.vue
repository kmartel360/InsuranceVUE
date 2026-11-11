<script setup lang="ts">
const items = [
  { name: "coverage-builder-rewrite", label: "Components" },
  { name: "coverage-builder-rewrite-pages", label: "Pages" },
  { name: "coverage-builder-rewrite-forms", label: "Forms" },
];
</script>
<template>
  <nav
    aria-label="Coverage Builder Rewrite libraries"
    class="flex gap-1 border-b border-surface-200"
  >
    <RouterLink
      v-for="item in items"
      :key="item.name"
      v-slot="{ href, navigate, isExactActive }"
      :to="{ name: item.name }"
      custom
    >
      <a
        :href="href"
        class="library-tab"
        :class="{ 'library-tab--active': isExactActive }"
        :aria-current="isExactActive ? 'page' : undefined"
        @click="navigate"
        >{{ item.label }}</a
      >
    </RouterLink>
  </nav>
</template>
<style scoped>
.library-tab {
  margin-bottom: -1px;
  padding: 0.5rem 0.9rem;
  border-bottom: 2px solid transparent;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  text-decoration: none;
}
.library-tab:hover {
  color: var(--p-text-color);
}
.library-tab:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
  border-radius: 0.25rem;
}
.library-tab--active {
  border-bottom-color: var(--p-primary-color);
  color: var(--p-text-color);
}
</style>
