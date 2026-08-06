<template>
  <Dialog
    v-model:visible="visible"
    :header="title"
    :style="{ width: 'min(96vw, 560px)' }"
    modal
    @hide="onHide"
  >
    <div class="space-y-3">
      <div class="flex gap-2">
        <InputText
          v-model="query"
          class="flex-1"
          placeholder="Search by name, phone or email..."
          autofocus
          @keyup.enter="runSearch"
        />
        <Button icon="pi pi-search" :loading="loading" @click="runSearch" />
      </div>

      <div v-if="results.length" class="space-y-1 max-h-72 overflow-y-auto pr-1">
        <div
          v-for="m in results"
          :key="m.id"
          class="flex items-center justify-between rounded-lg border border-surface-200 hover:border-surface-300 px-3 py-2.5 cursor-pointer transition-colors"
          @click="emit('select', m)"
        >
          <div class="min-w-0">
            <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ displayName(m) }}</p>
            <p class="text-xs text-surface-400 m-0 mt-0.5 truncate">
              <template v-if="m.accounts.length">
                <span v-for="(a, i) in m.accounts" :key="a.customer_code">
                  {{ a.name }}<span v-if="!a.active" class="text-orange-500"> (inactive)</span
                  >{{ i < m.accounts.length - 1 ? ", " : "" }}
                </span>
              </template>
              <span v-else class="italic">not linked to any account</span>
            </p>
          </div>
          <div class="flex items-center gap-2 ml-3 shrink-0">
            <Tag
              :value="
                m.member_type === 'entity'
                  ? 'Entity'
                  : m.member_type === 'insured'
                    ? 'Insured'
                    : 'Contact'
              "
              :severity="
                m.member_type === 'entity'
                  ? 'warn'
                  : m.member_type === 'insured'
                    ? 'info'
                    : 'secondary'
              "
              class="text-xs!"
            />
            <i class="pi pi-chevron-right text-surface-300 text-xs" />
          </div>
        </div>
      </div>
      <p
        v-else-if="searchDone && !results.length"
        class="text-sm text-surface-400 m-0 text-center py-3"
      >
        No members found.
      </p>

      <div v-if="allowCreate" class="pt-2 border-t border-surface-100">
        <Button
          v-if="!showCreate"
          label="Can't find them? Create a new member"
          icon="pi pi-user-plus"
          text
          size="small"
          severity="secondary"
          @click="showCreate = true"
        />
        <div v-else class="space-y-2">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
            New Member
          </p>
          <div class="grid grid-cols-2 gap-2">
            <InputText
              v-model="createDraft.first_name"
              placeholder="First name"
              class="w-full"
              size="small"
            />
            <InputText
              v-model="createDraft.last_name"
              placeholder="Last name"
              class="w-full"
              size="small"
            />
          </div>
          <DatePicker
            v-model="createDraft.dob"
            dateFormat="yy-mm-dd"
            placeholder="Date of birth (optional)"
            class="w-full"
            showButtonBar
          />
          <div class="flex justify-end gap-2">
            <Button
              label="Cancel"
              text
              size="small"
              severity="secondary"
              @click="showCreate = false"
            />
            <Button
              label="Continue"
              icon="pi pi-arrow-right"
              size="small"
              :disabled="!createDraft.first_name.trim()"
              @click="confirmCreate"
            />
          </div>
        </div>
      </div>
    </div>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import DatePicker from "primevue/datepicker";
import Button from "primevue/button";
import Tag from "primevue/tag";
import { clientsApi, type MemberSearchResult } from "@/services/clientsApi";

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title?: string;
    /** Only match members with an active link of this type on at least one account. */
    typeFilter?: "insured" | "contact" | "entity";
    /** Hide "create new" — pure search/browse contexts (e.g. the Members page). */
    allowCreate?: boolean;
    /** Member ids to hide from results (e.g. already linked to the current account). */
    excludeMemberIds?: number[];
  }>(),
  {
    title: "Find Member",
    allowCreate: true,
    excludeMemberIds: () => [],
  },
);

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  /** User picked an existing global member. */
  (e: "select", member: MemberSearchResult): void;
  /** User wants to create a brand-new member, seeded with this basic identity data. */
  (e: "create-new", seed: { first_name: string; last_name: string; dob: string | null }): void;
}>();

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
    if (v) reset();
  },
);
watch(visible, (v) => emit("update:modelValue", v));

const query = ref("");
const loading = ref(false);
const searchDone = ref(false);
const results = ref<MemberSearchResult[]>([]);
const showCreate = ref(false);
const createDraft = ref({ first_name: "", last_name: "", dob: null as Date | null });

function reset() {
  query.value = "";
  loading.value = false;
  searchDone.value = false;
  results.value = [];
  showCreate.value = false;
  createDraft.value = { first_name: "", last_name: "", dob: null };
}

function displayName(m: MemberSearchResult): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  const parts = [m.first_name, m.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
}

async function runSearch() {
  if (query.value.trim().length < 2) return;
  loading.value = true;
  searchDone.value = false;
  try {
    const excluded = new Set(props.excludeMemberIds ?? []);
    const raw = await clientsApi.searchMembers({
      q: query.value.trim(),
      ...(props.typeFilter ? { type: props.typeFilter } : {}),
      limit: 20,
    });
    results.value = raw.filter((m) => !excluded.has(m.id));
  } catch {
    results.value = [];
  } finally {
    loading.value = false;
    searchDone.value = true;
  }
}

function confirmCreate() {
  emit("create-new", {
    first_name: createDraft.value.first_name.trim(),
    last_name: createDraft.value.last_name.trim(),
    dob: createDraft.value.dob ? createDraft.value.dob.toISOString().slice(0, 10) : null,
  });
}

function onHide() {
  emit("update:modelValue", false);
}
</script>
