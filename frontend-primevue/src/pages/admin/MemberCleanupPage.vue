<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Member Cleanup &amp; Merge</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Search global member profiles across all accounts to edit details, merge duplicates, or
          delete orphaned records.
        </p>
      </div>
      <div
        class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-200 shrink-0"
      >
        <i class="pi pi-lock text-amber-600 text-xs" />
        <span class="text-xs font-semibold text-amber-700 uppercase tracking-wider"
          >Admin Only</span
        >
      </div>
    </div>

    <!-- Search bar -->
    <Card>
      <template #content>
        <div class="flex gap-3 flex-wrap items-end">
          <div class="flex-1 min-w-64">
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Search</label
            >
            <IconField>
              <InputIcon class="pi pi-search" />
              <InputText
                v-model="search"
                placeholder="Search by name, phone or email…"
                class="w-full"
                @update:model-value="onSearch"
              />
            </IconField>
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Type</label
            >
            <Select
              v-model="typeFilter"
              :options="typeOptions"
              option-label="label"
              option-value="value"
              placeholder="All types"
              show-clear
              class="w-44"
              @change="onSearch"
            />
          </div>
        </div>
      </template>
    </Card>

    <!-- Results -->
    <Card>
      <template #content>
        <div v-if="!search.trim()" class="py-14 text-center text-surface-400">
          <i class="pi pi-id-card text-5xl mb-4 block opacity-40" />
          <p class="m-0 text-sm">
            Type above to search members by name, phone or email. Select any two results to merge
            duplicates.
          </p>
        </div>

        <template v-else>
          <div v-if="selected.length > 0" class="flex items-center justify-between mb-3 px-1">
            <p class="text-sm text-surface-600 m-0">
              {{ selected.length }} member{{ selected.length !== 1 ? "s" : "" }} selected
              <span v-if="selected.length === 1" class="text-surface-400">
                — select one more to merge</span
              >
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
                  class="pi pi-google text-blue-500 text-xs ml-1.5"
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
                    class="text-xs px-1.5 py-0.5 rounded bg-surface-100 text-surface-700 hover:bg-surface-200 no-underline"
                    :class="{ 'opacity-60': !a.active }"
                    @click.stop
                  >
                    {{ a.name }}<span v-if="!a.active"> (inactive)</span>
                  </RouterLink>
                </div>
                <span v-else class="text-surface-300 text-sm">not linked to any account</span>
              </template>
            </Column>

            <Column header="Phone" style="width: 150px">
              <template #body="{ data }: { data: MemberSearchResult }">
                <span class="text-sm text-surface-700">{{ data.phones?.[0]?.number ?? "—" }}</span>
              </template>
            </Column>

            <Column header="" style="width: 130px" body-class="text-right">
              <template #body="{ data }: { data: MemberSearchResult }">
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  severity="secondary"
                  size="small"
                  v-tooltip="'Edit member'"
                  @click.stop="openEditDialog(data)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  severity="danger"
                  size="small"
                  v-tooltip="'Delete member'"
                  @click.stop="confirmDeleteMember(data)"
                />
                <Button
                  icon="pi pi-arrow-right"
                  text
                  rounded
                  severity="secondary"
                  size="small"
                  v-tooltip="'View profile'"
                  @click="router.push(`/members/${data.id}`)"
                />
              </template>
            </Column>
          </DataTable>

          <p
            v-if="!loading && results.length > 0"
            class="text-xs text-surface-400 mt-3 text-right m-0"
          >
            {{ results.length }} result{{ results.length !== 1 ? "s" : "" }}
            <span v-if="results.length === 50"> (limit reached — refine your search)</span>
          </p>
        </template>
      </template>
    </Card>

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
import Card from "primevue/card";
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
