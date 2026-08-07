<template>
  <Dialog
    :visible="visible"
    header="Merge Client"
    :style="{ width: '520px' }"
    modal
    @update:visible="$emit('update:visible', $event)"
    @hide="reset"
  >
    <!-- Step 1: Select source client -->
    <div v-if="step === 'search'" class="space-y-4">
      <div class="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3">
        <p class="text-sm font-semibold text-amber-800 m-0">
          <i class="pi pi-exclamation-triangle mr-1.5" />Destructive operation
        </p>
        <p class="text-xs text-amber-700 m-0 mt-0.5">
          The selected client will be <strong>permanently deleted</strong> after all its records are
          moved to <strong>{{ targetName }}</strong
          >.
        </p>
      </div>

      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Client to merge into <span class="text-surface-900">{{ targetName }}</span>
          <span class="text-red-500 ml-0.5">*</span>
        </label>
        <AutoComplete
          v-model="sourceSearch"
          :suggestions="suggestions"
          option-label="label"
          placeholder="Search by name or code…"
          :loading="searching"
          force-selection
          class="w-full"
          @complete="searchClients"
          @option-select="onClientSelect"
        />
        <p v-if="searchError" class="text-xs text-red-500 m-0 mt-1">{{ searchError }}</p>
      </div>
    </div>

    <!-- Step 2: Dry-run preview -->
    <div v-else-if="step === 'preview'" class="space-y-4">
      <div class="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3">
        <p class="text-sm font-semibold text-amber-800 m-0">
          <i class="pi pi-exclamation-triangle mr-1.5" />Confirm merge
        </p>
        <p class="text-xs text-amber-700 m-0 mt-0.5">
          <strong>{{ preview!.other_name }}</strong> ({{ preview!.other_customer_code }}) will be
          <strong>permanently deleted</strong> after its records are moved.
        </p>
      </div>

      <div class="grid grid-cols-2 gap-3">
        <div class="rounded-lg border border-surface-200 p-3">
          <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
            Keep (target)
          </p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5">
            {{ preview!.target_name }}
          </p>
          <p class="text-xs text-surface-500 m-0">{{ preview!.target_customer_code }}</p>
        </div>
        <div class="rounded-lg border border-red-200 bg-red-50 p-3">
          <p class="text-xs font-semibold text-red-400 uppercase tracking-wider m-0">
            Delete (source)
          </p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5">{{ preview!.other_name }}</p>
          <p class="text-xs text-surface-500 m-0">{{ preview!.other_customer_code }}</p>
        </div>
      </div>

      <div class="rounded-lg border border-surface-200 divide-y divide-surface-100">
        <div class="flex items-center justify-between px-4 py-2.5">
          <span class="text-sm text-surface-700">Policies to move</span>
          <span class="text-sm font-semibold text-surface-900">{{ preview!.policies_count }}</span>
        </div>
        <div class="flex items-center justify-between px-4 py-2.5">
          <span class="text-sm text-surface-700">Policy events to move</span>
          <span class="text-sm font-semibold text-surface-900">{{ preview!.events_count }}</span>
        </div>
        <div class="flex items-center justify-between px-4 py-2.5">
          <span class="text-sm text-surface-700">Activities to move</span>
          <span class="text-sm font-semibold text-surface-900">{{
            preview!.activities_count
          }}</span>
        </div>
      </div>

      <p v-if="mergeError" class="text-xs text-red-500 m-0">{{ mergeError }}</p>
    </div>

    <template #footer>
      <div v-if="step === 'search'" class="flex justify-end gap-2">
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          @click="$emit('update:visible', false)"
        />
        <Button
          label="Preview Merge"
          icon="pi pi-eye"
          size="small"
          :disabled="!selectedSourceCode"
          :loading="previewing"
          @click="loadPreview"
        />
      </div>
      <div v-else-if="step === 'preview'" class="flex justify-between gap-2">
        <Button
          label="Back"
          severity="secondary"
          size="small"
          icon="pi pi-arrow-left"
          @click="step = 'search'"
        />
        <Button
          label="Confirm Merge"
          icon="pi pi-check"
          severity="danger"
          size="small"
          :loading="merging"
          @click="executeMerge"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref } from "vue";
import AutoComplete from "primevue/autocomplete";
import { api } from "@/services/api";

const props = defineProps<{
  visible: boolean;
  targetCode: string;
  targetName: string;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  merged: [];
}>();

interface Suggestion {
  label: string;
  value: string;
}

interface MergePreview {
  target_customer_code: string;
  target_name: string;
  other_customer_code: string;
  other_name: string;
  policies_count: number;
  events_count: number;
  activities_count: number;
}

const step = ref<"search" | "preview">("search");
const sourceSearch = ref<Suggestion | string>("");
const selectedSourceCode = ref("");
const suggestions = ref<Suggestion[]>([]);
const searching = ref(false);
const searchError = ref("");
const previewing = ref(false);
const preview = ref<MergePreview | null>(null);
const mergeError = ref("");
const merging = ref(false);

function reset() {
  step.value = "search";
  sourceSearch.value = "";
  selectedSourceCode.value = "";
  suggestions.value = [];
  searchError.value = "";
  preview.value = null;
  mergeError.value = "";
}

async function searchClients(event: { query: string }) {
  const q = event.query.trim();
  if (q.length < 2) {
    suggestions.value = [];
    return;
  }
  searching.value = true;
  try {
    const { data } = await api.get("/accounts", { params: { search: q, per_page: 10 } });
    const clients = data.clients ?? data.data ?? [];
    suggestions.value = (clients as Array<{ customer_code: string; name: string }>)
      .filter((c) => c.customer_code !== props.targetCode)
      .map((c) => ({ label: `${c.name} (${c.customer_code})`, value: c.customer_code }));
  } catch {
    suggestions.value = [];
  } finally {
    searching.value = false;
  }
}

function onClientSelect(event: { value: Suggestion }) {
  selectedSourceCode.value = event.value.value;
  searchError.value = "";
}

async function loadPreview() {
  if (!selectedSourceCode.value) {
    searchError.value = "Please select a client.";
    return;
  }
  previewing.value = true;
  searchError.value = "";
  try {
    const { data } = await api.post(
      `/accounts/${props.targetCode}/merge/${selectedSourceCode.value}`,
      { dry_run: true },
    );
    preview.value = data.preview as MergePreview;
    step.value = "preview";
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    searchError.value = e.response?.data?.error ?? "Failed to load preview.";
  } finally {
    previewing.value = false;
  }
}

async function executeMerge() {
  if (!selectedSourceCode.value) return;
  merging.value = true;
  mergeError.value = "";
  try {
    await api.post(`/accounts/${props.targetCode}/merge/${selectedSourceCode.value}`);
    emit("update:visible", false);
    emit("merged");
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    mergeError.value = e.response?.data?.error ?? "Merge failed. Please try again.";
  } finally {
    merging.value = false;
  }
}
</script>
