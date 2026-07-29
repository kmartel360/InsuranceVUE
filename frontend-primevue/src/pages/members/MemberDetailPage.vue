<template>
  <div>
    <PageLoadState v-if="loading || loadError" :loading="loading" :error="loadError" :on-retry="load" />

    <template v-else-if="member">
      <!-- Header -->
      <div class="flex items-center justify-between mb-6">
        <div class="flex items-center gap-3">
          <Button icon="pi pi-arrow-left" text rounded severity="secondary" @click="router.push('/members')" />
          <div>
            <div class="flex items-center gap-2">
              <h2 class="text-2xl font-bold text-surface-900 m-0">{{ displayName }}</h2>
              <Tag
                :value="member.member_type === 'entity' ? 'Entity' : member.member_type === 'insured' ? 'Insured' : 'Contact'"
                :severity="member.member_type === 'entity' ? 'warn' : member.member_type === 'insured' ? 'info' : 'secondary'"
              />
            </div>
            <p class="text-sm text-surface-500 m-0 mt-0.5">Global member profile — independent of any single account</p>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <!-- Profile -->
        <Card class="detail-card lg:col-span-2">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Profile</span>
          </template>
          <template #content>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div v-if="member.member_type !== 'entity'">
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Date of Birth</p>
                <p class="text-sm text-surface-900 m-0 mt-0.5">{{ member.dob ?? "—" }}</p>
              </div>
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Phones</p>
                <p v-if="!member.phones?.length" class="text-sm text-surface-300 m-0 mt-0.5">—</p>
                <p v-for="(p, i) in member.phones" :key="i" class="text-sm text-surface-900 m-0 mt-0.5">
                  <a :href="'tel:' + p.number" class="text-primary hover:underline">{{ p.number }}</a>
                  <span class="text-surface-400 ml-1 capitalize">({{ p.type }})</span>
                </p>
              </div>
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Emails</p>
                <p v-if="!member.emails?.length" class="text-sm text-surface-300 m-0 mt-0.5">—</p>
                <p v-for="(e, i) in member.emails" :key="i" class="text-sm text-surface-900 m-0 mt-0.5">
                  <a :href="'mailto:' + e.email" class="text-primary hover:underline">{{ e.email }}</a>
                  <span class="text-surface-400 ml-1 capitalize">({{ e.type }})</span>
                </p>
              </div>
              <div class="sm:col-span-2">
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Addresses</p>
                <p v-if="!member.addresses?.length" class="text-sm text-surface-300 m-0 mt-0.5">—</p>
                <p v-for="(a, i) in member.addresses" :key="i" class="text-sm text-surface-900 m-0 mt-0.5">
                  {{ [a.address1, a.address2, a.city, a.province, a.postal_code].filter(Boolean).join(", ") }}
                  <Tag v-if="a.is_primary" value="Primary" severity="info" class="text-xs! ml-1" />
                </p>
              </div>
              <div v-if="member.notes" class="sm:col-span-2">
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Notes</p>
                <p class="text-sm text-surface-700 m-0 mt-0.5 whitespace-pre-wrap">{{ member.notes }}</p>
              </div>
            </div>
          </template>
        </Card>

        <!-- Accounts -->
        <Card class="detail-card">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
              Accounts
              <span class="text-xs text-surface-400 font-normal ml-1">({{ member.accounts.length }})</span>
            </span>
          </template>
          <template #content>
            <div v-if="!member.accounts.length" class="text-sm text-surface-400 py-2">
              Not linked to any account.
            </div>
            <div v-else class="flex flex-col gap-2">
              <RouterLink
                v-for="a in member.accounts"
                :key="a.link_id"
                :to="`/clients/${a.customer_code}`"
                class="rounded-lg border border-surface-200 hover:border-surface-300 px-3 py-2 no-underline transition-colors"
                :class="a.end_date ? 'opacity-60' : ''"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="text-sm font-semibold text-surface-900 truncate">{{ a.name }}</span>
                  <Tag
                    :value="a.member_type === 'entity' ? 'Entity' : a.member_type === 'insured' ? 'Insured' : 'Contact'"
                    :severity="a.member_type === 'entity' ? 'warn' : a.member_type === 'insured' ? 'info' : 'secondary'"
                    class="text-xs!"
                  />
                </div>
                <p class="text-xs text-surface-400 m-0 mt-0.5">
                  {{ a.customer_type === "commercial" ? "Commercial" : "Personal" }}
                  <span v-if="a.is_primary" class="ml-1">· Primary</span>
                  <span v-if="a.end_date" class="ml-1 text-orange-500">· ended {{ a.end_date }}</span>
                  <span v-else-if="!a.active" class="ml-1 text-orange-500">· inactive account</span>
                </p>
              </RouterLink>
            </div>
          </template>
        </Card>
      </div>

      <!-- Policy roles -->
      <Card class="detail-card mt-4">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
            Policy Roles
            <span class="text-xs text-surface-400 font-normal ml-1">({{ member.policy_roles.length }})</span>
          </span>
        </template>
        <template #content>
          <div v-if="!member.policy_roles.length" class="text-sm text-surface-400 py-2">
            Not named as an insured or driver on any policy.
          </div>
          <DataTable v-else :value="member.policy_roles" size="small" striped-rows>
            <Column header="Policy #" style="width: 140px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <span class="text-sm font-semibold text-surface-900">{{ data.policy_number }}</span>
              </template>
            </Column>
            <Column header="Client" style="min-width: 160px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <RouterLink :to="`/clients/${data.customer_code}`" class="text-sm text-primary hover:underline">
                  {{ data.client_name ?? data.customer_code }}
                </RouterLink>
              </template>
            </Column>
            <Column header="Line of Business" style="min-width: 140px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <span class="text-sm text-surface-700">{{ data.line_of_business ?? "—" }}</span>
              </template>
            </Column>
            <Column header="Role" style="width: 120px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <Tag
                  :value="data.role_type === 'driver' ? 'Driver' : 'Insured'"
                  :severity="data.role_type === 'driver' ? 'secondary' : 'info'"
                  class="text-xs!"
                />
              </template>
            </Column>
            <Column header="Detail" style="width: 140px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <span class="text-sm text-surface-500 capitalize">{{ data.role.replace("_", " ") }}</span>
              </template>
            </Column>
            <Column header="Status" style="width: 100px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <Tag :value="data.is_active ? 'Active' : 'Inactive'" :severity="data.is_active ? 'success' : 'secondary'" class="text-xs!" />
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import Card from "primevue/card";
import Tag from "primevue/tag";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import { clientsApi, type MemberDetail, type MemberPolicyRole } from "@/services/clientsApi";

const route = useRoute();
const router = useRouter();

const member = ref<MemberDetail | null>(null);
const loading = ref(false);
const loadError = ref<string | null>(null);

const memberId = computed(() => Number(route.params.id));

const displayName = computed(() => {
  if (!member.value) return "";
  if (member.value.member_type === "entity") return member.value.company_name ?? "(entity)";
  const parts = [member.value.first_name, member.value.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
});

async function load() {
  loading.value = true;
  loadError.value = null;
  try {
    member.value = await clientsApi.getMemberDetail(memberId.value);
  } catch {
    loadError.value = "Could not load member profile.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>
