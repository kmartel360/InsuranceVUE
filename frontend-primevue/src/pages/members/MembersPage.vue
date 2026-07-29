<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Members</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Search people and entities across all accounts — a member's profile is global and
          independent of any single client file.
        </p>
      </div>
    </div>

    <!-- Search bar -->
    <Card class="mb-4">
      <template #content>
        <div class="flex gap-3 flex-wrap items-end">
          <div class="flex-1 min-w-64">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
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
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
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
          <p class="m-0 text-sm">Type above to search members by name, phone or email</p>
        </div>

        <template v-else>
          <DataTable :value="results" :loading="loading" size="small" striped-rows>
            <template #empty>No members found for "{{ search }}"</template>
            <template #loading>Searching…</template>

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
                  :value="data.member_type === 'entity' ? 'Entity' : data.member_type === 'insured' ? 'Insured' : 'Contact'"
                  :severity="data.member_type === 'entity' ? 'warn' : data.member_type === 'insured' ? 'info' : 'secondary'"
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
                    :to="`/clients/${a.customer_code}`"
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

            <Column header="" style="width: 60px" body-class="text-right">
              <template #body="{ data }: { data: MemberSearchResult }">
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

          <p v-if="!loading && results.length > 0" class="text-xs text-surface-400 mt-3 text-right m-0">
            {{ results.length }} result{{ results.length !== 1 ? "s" : "" }}
            <span v-if="results.length === 50"> (limit reached — refine your search)</span>
          </p>
        </template>
      </template>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { ref } from "vue";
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
import { clientsApi, type MemberSearchResult } from "@/services/clientsApi";

const router = useRouter();

const search = ref("");
const typeFilter = ref<"insured" | "contact" | "entity" | null>(null);
const results = ref<MemberSearchResult[]>([]);
const loading = ref(false);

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
  try {
    results.value = await clientsApi.searchMembers({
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
</script>
