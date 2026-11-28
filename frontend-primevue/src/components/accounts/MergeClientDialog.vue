<template>
  <Dialog
    :visible="visible"
    header="Merge Client"
    :style="{ width: 'min(96vw, 560px)' }"
    modal
    :closable="!merging"
    :close-on-escape="!merging"
    @update:visible="$emit('update:visible', $event)"
    @hide="reset"
  >
    <!-- Step 1: Select source client -->
    <div v-if="step === 'search'" class="space-y-4">
      <div
        class="rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-4 py-3 dark:border-amber-800/70 dark:border-l-amber-400 dark:bg-amber-950/35"
      >
        <p class="m-0 text-sm font-semibold text-amber-800 dark:text-amber-300">
          <i class="pi pi-exclamation-triangle mr-1.5" />Destructive operation
        </p>
        <p class="m-0 mt-0.5 text-xs text-amber-700 dark:text-amber-200/90">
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
      <div
        class="rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-4 py-3 dark:border-amber-800/70 dark:border-l-amber-400 dark:bg-amber-950/35"
      >
        <p class="m-0 text-sm font-semibold text-amber-800 dark:text-amber-300">
          <i class="pi pi-exclamation-triangle mr-1.5" />Confirm merge
        </p>
        <p class="m-0 mt-0.5 text-xs text-amber-700 dark:text-amber-200/90">
          <strong>{{ preview!.other_name }}</strong> ({{ preview!.other_customer_code }}) will be
          <strong>permanently deleted</strong> after its records are moved.
        </p>
      </div>

      <div class="grid grid-cols-2 gap-3">
        <div class="rounded-[2px] border border-surface-200 p-3">
          <p class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-400">
            Keep (target)
          </p>
          <p class="m-0 mt-0.5 text-sm font-semibold text-surface-900">
            {{ preview!.target_name }}
          </p>
          <p class="m-0 text-xs text-surface-500">{{ preview!.target_customer_code }}</p>
        </div>
        <div
          class="rounded-[2px] border border-red-200 bg-red-50 p-3 dark:border-red-800/70 dark:bg-red-950/35"
        >
          <p class="m-0 text-xs font-semibold uppercase tracking-wider text-red-600 dark:text-red-300">
            Delete (source)
          </p>
          <p class="m-0 mt-0.5 text-sm font-semibold text-surface-900">{{ preview!.other_name }}</p>
          <p class="m-0 text-xs text-surface-500">{{ preview!.other_customer_code }}</p>
        </div>
      </div>

      <div class="rounded-[2px] border border-surface-200 divide-y divide-surface-100">
        <div
          v-for="record in preview!.records.filter((item) => item.count > 0)"
          :key="record.kind"
          class="flex items-center justify-between gap-3 px-4 py-2.5"
        >
          <span class="text-sm text-surface-700">{{ recordLabel(record.kind) }}</span>
          <span class="text-sm font-semibold text-surface-900">{{ record.count }}</span>
        </div>
        <div class="flex items-center justify-between gap-3 px-4 py-2.5">
          <span class="text-sm text-surface-700">Member links (including history)</span>
          <span class="text-sm font-semibold text-surface-900">{{
            preview!.member_links_count
          }}</span>
        </div>
        <div class="flex items-center justify-between gap-3 px-4 py-2.5">
          <span class="text-sm text-surface-700">Google Contact links</span>
          <span class="text-sm font-semibold text-surface-900">{{
            preview!.google_links_count
          }}</span>
        </div>
      </div>

      <p class="text-sm text-surface-700 m-0">
        The target's Account fields and primary selections stay unchanged. Policy branch and
        writing-agent assignments stay unchanged. Documents keep their existing file locations.
      </p>
      <Message
        v-if="preview!.member_links_ended_ids.length || preview!.member_links_demoted_ids.length"
        severity="warn"
        :closable="false"
      >
        {{ preview!.member_links_ended_ids.length }} overlapping member link(s) will be retained as
        ended history. {{ preview!.member_links_demoted_ids.length }} incoming primary link(s) will
        become non-primary to keep the target's selections.
      </Message>
      <p v-if="preview!.google_links_coalesced_ids.length" class="text-sm text-surface-700 m-0">
        {{ preview!.google_links_coalesced_ids.length }} duplicate Google Contact link(s) will be
        combined; their original metadata will be recorded in the audit.
      </p>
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
          :disabled="merging"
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
import Message from "primevue/message";
import { accountsApi, type AccountMergePreview } from "@/services/accountsApi";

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

const step = ref<"search" | "preview">("search");
const sourceSearch = ref<Suggestion | string>("");
const selectedSourceCode = ref("");
const suggestions = ref<Suggestion[]>([]);
const searching = ref(false);
const searchError = ref("");
const previewing = ref(false);
const preview = ref<AccountMergePreview | null>(null);
const mergeError = ref("");
const merging = ref(false);

function recordLabel(kind: string): string {
  const labels: Record<string, string> = {
    activities: "Activities",
    documents: "Documents",
    referrals_given: "Referrals given",
    referrals_converted: "Converted referrals",
    document_generation_logs: "Document generation records",
    rewrite_quotes: "Policy rewrite quotes",
    google_matches: "Google Account matches",
    google_candidates: "Google Account match candidates",
  };
  return labels[kind] ?? kind;
}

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
    const data = await accountsApi.list({ search: q, per_page: 10 });
    suggestions.value = data.clients
      .filter((c) => c.customer_code !== props.targetCode)
      .map((c) => ({ label: `${c.name} (${c.customer_code})`, value: c.customer_code }));
  } catch {
    suggestions.value = [];
    searchError.value = "Could not search Accounts. Please try again.";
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
    preview.value = await accountsApi.mergePreview(props.targetCode, selectedSourceCode.value);
    step.value = "preview";
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    searchError.value = e.response?.data?.error ?? "Failed to load preview.";
  } finally {
    previewing.value = false;
  }
}

async function executeMerge() {
  if (!selectedSourceCode.value || !preview.value || merging.value) return;
  merging.value = true;
  mergeError.value = "";
  try {
    await accountsApi.merge(
      props.targetCode,
      selectedSourceCode.value,
      preview.value.preview_token,
      preview.value.target_version,
      preview.value.source_version,
    );
    emit("update:visible", false);
    emit("merged");
  } catch (err) {
    const e = err as { response?: { data?: { message?: string; error?: string } } };
    mergeError.value =
      e.response?.data?.message ?? e.response?.data?.error ?? "Merge failed. Please try again.";
  } finally {
    merging.value = false;
  }
}
</script>
