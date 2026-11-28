<template>
  <div class="space-y-4">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Member Cleanup &amp; Merge
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Search global member profiles across all accounts to edit details, merge duplicates, or
          delete orphaned records.
        </p>
      </div>
      <div
        class="inline-flex shrink-0 items-center gap-1.5 rounded-[2px] border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wider text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300"
      >
        <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
        <span>Admin Only</span>
      </div>
    </header>

    <!-- Search bar -->
    <section class="im-panel flex flex-wrap items-end gap-3 px-4 py-3">
      <div class="min-w-0 sm:min-w-64 flex-1">
        <label
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >Search</label
        >
        <IconField>
          <InputIcon class="pi pi-search" />
          <InputText
            v-model="search"
            placeholder="Search by name, phone or email…"
            size="small"
            class="w-full"
            @update:model-value="onSearch"
          />
        </IconField>
      </div>
      <div>
        <label
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >Type</label
        >
        <Select
          v-model="typeFilter"
          :options="typeOptions"
          option-label="label"
          option-value="value"
          placeholder="All types"
          size="small"
          show-clear
          class="w-44"
          @change="onSearch"
        />
      </div>
    </section>

    <!-- Results -->
    <section class="im-panel overflow-hidden">
      <div v-if="!search.trim()" class="py-14 text-center text-surface-400">
        <i class="pi pi-id-card mb-3 block text-4xl opacity-40" />
        <p class="m-0 text-sm">
          Type above to search members by name, phone or email. Select any two results to merge
          duplicates.
        </p>
      </div>

      <template v-else>
        <div class="im-panel-header">
          <p class="m-0 text-xs text-surface-500">
            <span class="font-semibold tabular-nums text-surface-900">{{ results.length }}</span>
            result{{ results.length !== 1 ? "s" : "" }}
            <span v-if="results.length === 50" class="text-surface-400">
              (limit reached — refine your search)
            </span>
            <span v-if="selected.length > 0" class="tabular-nums text-surface-600">
              · {{ selected.length }} selected<span v-if="selected.length === 1"
                >, select one more to merge</span
              >
            </span>
          </p>
          <Button
            label="Merge Selected"
            icon="pi pi-code-merge"
            size="small"
            :disabled="selected.length !== 2"
            @click="mergeDialogVisible = true"
          />
        </div>

        <DataTable
          v-model:selection="selected"
          :value="results"
          :loading="loading"
          size="small"
          striped-rows
          data-key="id"
          selection-mode="multiple"
        >
          <template #empty>No members found for "{{ search }}"</template>
          <template #loading>Searching…</template>

          <Column selection-mode="multiple" style="width: 44px" />

          <Column header="Name" style="min-width: 200px">
            <template #body="{ data }: { data: MemberSearchResult }">
              <span class="text-sm font-semibold text-surface-900">{{ displayName(data) }}</span>
              <i
                v-if="data.google_contact_id"
                class="pi pi-google ml-1.5 text-xs text-emerald-600"
                v-tooltip.top="'Linked to Google Contact'"
              />
            </template>
          </Column>

          <Column header="Type" style="width: 110px">
            <template #body="{ data }: { data: MemberSearchResult }">
              <Tag
                :value="
                  data.member_type === 'entity'
                    ? 'Entity'
                    : data.member_type === 'insured'
                      ? 'Insured'
                      : 'Contact'
                "
                :severity="
                  data.member_type === 'entity'
                    ? 'warn'
                    : data.member_type === 'insured'
                      ? 'info'
                      : 'secondary'
                "
                class="text-xs!"
              />
            </template>
          </Column>

          <Column header="Accounts" style="min-width: 240px">
            <template #body="{ data }: { data: MemberSearchResult }">
              <div v-if="data.accounts.length" class="flex flex-wrap gap-1">
                <RouterLink
                  v-for="a in data.accounts"
                  :key="a.customer_code"
                  :to="`/accounts/${a.customer_code}`"
                  class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-xs text-surface-700 no-underline transition-colors hover:bg-surface-100"
                  :class="{ 'opacity-60': !a.active }"
                  @click.stop
                >
                  {{ a.name }}<span v-if="!a.active"> (inactive)</span>
                </RouterLink>
              </div>
              <span v-else class="text-sm text-surface-300">not linked to any account</span>
            </template>
          </Column>

          <Column header="Phone" style="width: 150px">
            <template #body="{ data }: { data: MemberSearchResult }">
              <span class="text-sm tabular-nums text-surface-700">{{
                data.phones?.[0]?.number ?? "—"
              }}</span>
            </template>
          </Column>

          <Column header="" style="width: 130px" body-class="text-right">
            <template #body="{ data }: { data: MemberSearchResult }">
              <Button
                icon="pi pi-pencil"
                text
                severity="secondary"
                size="small"
                aria-label="Edit member"
                v-tooltip="'Edit member'"
                @click.stop="openEditDialog(data)"
              />
              <Button
                icon="pi pi-trash"
                text
                severity="danger"
                size="small"
                aria-label="Delete member"
                v-tooltip="'Delete member'"
                @click.stop="confirmDeleteMember(data)"
              />
              <Button
                icon="pi pi-arrow-right"
                text
                severity="secondary"
                size="small"
                aria-label="View member profile"
                v-tooltip="'View profile'"
                @click="router.push(`/members/${data.id}`)"
              />
            </template>
          </Column>
        </DataTable>
      </template>
    </section>

    <MergeMemberDialog
      v-if="selected.length === 2"
      v-model:visible="mergeDialogVisible"
      :member-a="selected[0]"
      :member-b="selected[1]"
      @merged="onMerged"
    />

    <MemberProfileEditDialog
      v-model:visible="editDialogVisible"
      :member="editingMember"
      @saved="onMemberEdited"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useDebounceFn } from "@vueuse/core";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Button from "primevue/button";
import Tag from "primevue/tag";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import MergeMemberDialog from "@/components/members/MergeMemberDialog.vue";
import MemberProfileEditDialog from "@/components/members/MemberProfileEditDialog.vue";
import { membersApi, type AccountMember, type MemberSearchResult } from "@/services/membersApi";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const search = ref("");
const typeFilter = ref<"insured" | "contact" | "entity" | null>(null);
const results = ref<MemberSearchResult[]>([]);
const loading = ref(false);
const selected = ref<MemberSearchResult[]>([]);
const mergeDialogVisible = ref(false);
const editDialogVisible = ref(false);
const editingMember = ref<MemberSearchResult | null>(null);

watch(selected, (val) => {
  if (val.length > 2) {
    selected.value = val.slice(-2);
  }
});

const typeOptions = [
  { label: "Insured", value: "insured" },
  { label: "Contact", value: "contact" },
  { label: "Entity", value: "entity" },
];

function displayName(m: MemberSearchResult): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  const parts = [m.first_name, m.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
}

async function doSearch() {
  const q = search.value.trim();
  if (q.length < 2) {
    results.value = [];
    return;
  }
  loading.value = true;
  selected.value = [];
  try {
    results.value = await membersApi.search({
      q,
      ...(typeFilter.value ? { type: typeFilter.value } : {}),
      limit: 50,
    });
  } catch {
    results.value = [];
    toast.add({
      severity: "error",
      summary: "Search failed",
      detail: "Could not search members. Please try again.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

const onSearch = useDebounceFn(doSearch, 300);

async function onMerged() {
  selected.value = [];
  await doSearch();
}

function openEditDialog(m: MemberSearchResult) {
  editingMember.value = m;
  editDialogVisible.value = true;
}

function onMemberEdited(updated: AccountMember) {
  const idx = results.value.findIndex((r) => r.id === updated.id);
  if (idx !== -1) Object.assign(results.value[idx]!, updated);
}

function confirmDeleteMember(m: MemberSearchResult) {
  const accountCount = m.accounts.length;
  confirm.require({
    header: "Delete Member",
    message:
      `Permanently delete "${displayName(m)}"? This cannot be undone.` +
      (accountCount
        ? ` This will also remove ${accountCount} active account link${accountCount !== 1 ? "s" : ""} and any policy roles.`
        : ""),
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    acceptProps: { severity: "danger" },
    rejectLabel: "Cancel",
    rejectProps: { severity: "secondary", text: true },
    accept: () => deleteMember(m),
  });
}

async function deleteMember(m: MemberSearchResult) {
  try {
    await membersApi.delete(m.id, m.version);
    results.value = results.value.filter((r) => r.id !== m.id);
    selected.value = selected.value.filter((r) => r.id !== m.id);
    toast.add({ severity: "success", summary: "Member deleted", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Failed to delete member", life: 4000 });
  }
}
</script>
