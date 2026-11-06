<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Clients</h2>
      <Button
        icon="pi pi-plus"
        label="New Client"
        size="small"
        @click="showNewClientDialog = true"
      />
    </div>

    <TestAccountCleanupPanel v-if="isAdmin" />

    <!-- Search bar -->
    <Card class="mb-4">
      <template #content>
        <IconField>
          <InputIcon class="pi pi-search" />
          <InputText
            v-model="search"
            placeholder="Search by name, phone, email, customer code or policy number…"
            class="w-full"
            @update:model-value="onSearch"
          />
        </IconField>
      </template>
    </Card>

    <!-- Results -->
    <Card>
      <template #content>
        <!-- Empty state: nothing typed yet -->
        <div v-if="!search.trim()" class="py-14 text-center text-surface-400">
          <i class="pi pi-search text-5xl mb-4 block opacity-40" />
          <p class="m-0 text-sm">
            Type above to search clients by name, phone, email, code or policy number
          </p>
        </div>

        <!-- Results table -->
        <template v-else>
          <DataTable :value="clients" :loading="loading" size="small" striped-rows>
            <template #empty>No clients found for "{{ search }}"</template>
            <template #loading>Searching…</template>

            <Column field="customer_code" header="Code" style="width: 110px" />
            <Column field="name" header="Name" />
            <Column field="phone" header="Phone" style="width: 150px">
              <template #body="{ data }">{{ data.phone ?? "—" }}</template>
            </Column>
            <Column header="Location" style="width: 180px">
              <template #body="{ data }">
                {{ [data.city, data.province].filter(Boolean).join(", ") || "—" }}
              </template>
            </Column>
            <Column header="Matched Policy" style="width: 140px">
              <template #body="{ data }">
                <span v-if="data.matching_policy" class="text-sm font-semibold text-primary">
                  {{ data.matching_policy }}
                </span>
                <span v-else class="text-surface-300">—</span>
              </template>
            </Column>
            <Column header="" style="width: 60px" body-class="text-right">
              <template #body="{ data }">
                <Button
                  icon="pi pi-arrow-right"
                  text
                  rounded
                  severity="secondary"
                  size="small"
                  v-tooltip="'View client'"
                  @click="router.push(`/accounts/${data.customer_code}`)"
                />
              </template>
            </Column>
          </DataTable>

          <p
            v-if="!loading && clients.length > 0"
            class="text-xs text-surface-400 mt-3 text-right m-0"
          >
            {{ clients.length }} result{{ clients.length !== 1 ? "s" : "" }}
            <span v-if="clients.length === 50"> (limit reached — refine your search)</span>
          </p>
        </template>
      </template>
    </Card>

    <!-- New Client dialog -->
    <ClientFormDialog v-model="showNewClientDialog" :initial-data="null" @saved="onClientCreated" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { useDebounceFn } from "@vueuse/core";
import { api } from "@/services/api";
import Button from "primevue/button";
import ClientFormDialog from "@/components/accounts/ClientFormDialog.vue";
import { type Client } from "@/services/clientsApi";
import TestAccountCleanupPanel from "@/components/accounts/TestAccountCleanupPanel.vue";
import { useAuthStore } from "@/stores/auth";

interface SearchResult {
  customer_code: string;
  name: string;
  phone: string | null;
  city: string | null;
  province: string | null;
  matching_policy: string | null;
}

const router = useRouter();
const authStore = useAuthStore();
const isAdmin = computed(
  () =>
    authStore.isAdmin ||
    (authStore.user?.roles ?? []).some((role) => role.name.toLowerCase() === "admin"),
);

const clients = ref<SearchResult[]>([]);
const loading = ref(false);
const search = ref("");

async function doSearch() {
  const q = search.value.trim();
  if (!q) {
    clients.value = [];
    return;
  }
  loading.value = true;
  try {
    const { data } = await api.get<SearchResult[]>("/clients/search", {
      params: { q, limit: 50 },
    });
    clients.value = data;
  } catch {
    clients.value = [];
  } finally {
    loading.value = false;
  }
}

const onSearch = useDebounceFn(doSearch, 300);

const showNewClientDialog = ref(false);

function onClientCreated(newClient: Client) {
  router.push(`/accounts/${newClient.customer_code}`);
}
</script>
