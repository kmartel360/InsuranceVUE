<script setup lang="ts">
import { ref } from "vue";
import AutoComplete from "primevue/autocomplete";
import Button from "primevue/button";
import Message from "primevue/message";
import { accountsApi, type AccountSearchResult } from "@/services/accountsApi";
import {
  builderError,
  coverageBuilderApi,
  type SourceContext,
} from "../services/coverageBuilderApi";

/** Loads one account's data so locked fields and member pickers can be tried in a preview. */
const context = defineModel<SourceContext | null>({ required: true });
const account = ref<AccountSearchResult | string | null>(null);
const suggestions = ref<AccountSearchResult[]>([]);
const loading = ref(false);
const error = ref("");
let request = 0;
const accountLabel = (item: AccountSearchResult) => `${item.name} · ${item.customer_code}`;
async function search(event: { query: string }) {
  try {
    suggestions.value = await accountsApi.search(event.query.trim(), 8);
  } catch {
    suggestions.value = [];
  }
}
async function choose(item: AccountSearchResult) {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    const loaded = await coverageBuilderApi.sourceContext(item.customer_code);
    if (current !== request) return;
    context.value = loaded;
  } catch (cause) {
    if (current !== request) return;
    context.value = null;
    error.value = builderError(cause);
  } finally {
    if (current === request) loading.value = false;
  }
}
function clear() {
  request++;
  account.value = null;
  suggestions.value = [];
  loading.value = false;
  error.value = "";
  context.value = null;
}
</script>
<template>
  <div class="test-account" role="group" aria-labelledby="test-account-label">
    <label id="test-account-label" for="test-account" class="builder-label">Test account</label>
    <div class="flex flex-wrap items-center gap-2">
      <AutoComplete
        v-model="account"
        input-id="test-account"
        :suggestions="suggestions"
        :option-label="accountLabel"
        :min-length="2"
        :delay="250"
        placeholder="Search accounts by name or code"
        class="test-account-search"
        input-class="w-full"
        @complete="search"
        @option-select="choose($event.value)"
        @clear="clear"
      >
        <template #option="{ option }">
          <span class="flex flex-col min-w-0">
            <span class="text-sm font-semibold text-surface-900 truncate">{{ option.name }}</span>
            <span class="text-xs text-surface-500 truncate">{{
              [option.customer_code, option.city, option.province].filter(Boolean).join(" · ")
            }}</span>
          </span>
        </template>
      </AutoComplete>
      <Button
        v-if="context || loading"
        label="Clear"
        icon="pi pi-times"
        size="small"
        severity="secondary"
        text
        @click="clear"
      />
    </div>
    <p class="text-sm text-surface-500 m-0 mt-1" aria-live="polite">
      <template v-if="loading">Loading account data…</template>
      <template v-else-if="context"
        >Locked fields and member pickers use
        {{ context.account.name || context.account.customer_code }}.</template
      >
      <template v-else>Load an account to fill locked fields and member pickers.</template>
    </p>
    <Message v-if="error" severity="error" size="small" class="mt-2">{{ error }}</Message>
  </div>
</template>
<style scoped>
.test-account {
  margin-bottom: 1rem;
  padding-bottom: 1rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.test-account-search {
  flex: 1 1 16rem;
  max-width: 28rem;
}
.builder-label {
  display: block;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.25rem;
}
</style>
