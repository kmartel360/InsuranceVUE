<template>
  <div class="p-6">
    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-24">
      <i class="pi pi-spin pi-spinner text-4xl text-surface-400" />
    </div>

    <!-- Not found -->
    <div v-else-if="!company" class="text-center py-24 text-sm text-surface-400">
      Insurance company not found.
    </div>

    <template v-else>
      <!-- Header -->
      <div class="flex items-center gap-3 mb-6">
        <Button icon="pi pi-arrow-left" text rounded @click="router.push('/insurance-companies')" />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">{{ company.name }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ [company.city, company.province].filter(Boolean).join(', ') || 'No location set' }}
          </p>
        </div>
      </div>

      <!-- Detail cards -->
      <Tabs v-model:value="activeTab">
        <TabList>
          <Tab value="details">Details</Tab>
          <Tab value="short-rate">Short Rate Tables</Tab>
        </TabList>

        <TabPanels>
          <!-- ── Details tab ── -->
          <TabPanel value="details">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 max-w-3xl mt-4">

        <!-- Address card -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Address</span>
          </template>
          <template #content>
            <template v-if="company.address1 || company.city">
              <p class="text-sm text-surface-700 m-0">{{ company.address1 || '—' }}</p>
              <p v-if="company.address2" class="text-sm text-surface-700 m-0">{{ company.address2 }}</p>
              <p class="text-sm text-surface-700 m-0 mt-1">
                {{ [company.city, company.province, company.postal_code].filter(Boolean).join(', ') }}
              </p>
            </template>
            <p v-else class="text-sm text-surface-300 m-0">No address on file</p>
          </template>
        </Card>

        <!-- Phones card -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Phone Numbers</span>
          </template>
          <template #content>
            <template v-if="company.phones && company.phones.length > 0">
              <div v-for="(ph, i) in company.phones" :key="i" class="flex items-center gap-3 mb-2 last:mb-0">
                <span class="text-xs text-surface-400 capitalize w-16 shrink-0">{{ ph.type }}</span>
                <span class="text-sm text-surface-700">{{ ph.number }}</span>
              </div>
            </template>
            <template v-else-if="company.phone">
              <span class="text-sm text-surface-700">{{ company.phone }}</span>
            </template>
            <p v-else class="text-sm text-surface-300 m-0">No phones on file</p>
          </template>
        </Card>

        <!-- Emails card -->
        <Card class="md:col-span-2">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Email Addresses</span>
          </template>
          <template #content>
            <template v-if="company.emails && company.emails.length > 0">
              <div v-for="(em, i) in company.emails" :key="i" class="flex items-center gap-3 mb-2 last:mb-0">
                <span class="text-xs text-surface-400 capitalize w-16 shrink-0">{{ em.type }}</span>
                <span class="text-sm text-surface-700">{{ em.email }}</span>
              </div>
            </template>
            <p v-else class="text-sm text-surface-300 m-0">No emails on file</p>
          </template>
        </Card>

            </div>
          </TabPanel>

          <!-- ── Short Rate Tables tab ── -->
          <TabPanel value="short-rate">
            <div class="mt-4">
              <ShortRateTablesPanel
                :insuranceCompanyId="company.id"
                :lobOptions="lobOptions"
              />
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Card from 'primevue/card'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import { insuranceCompaniesApi, type InsuranceCompany } from '@/services/insuranceCompaniesApi'
import { api } from '@/services/api'
import ShortRateTablesPanel from '@/components/insurance/ShortRateTablesPanel.vue'

const router = useRouter()
const route = useRoute()
const toast = useToast()

const company = ref<InsuranceCompany | null>(null)
const loading = ref(false)
const activeTab = ref('details')
const lobOptions = ref<{ label: string; value: number }[]>([])

onMounted(async () => {
  const id = Number(route.params.id)
  if (!id) return

  loading.value = true
  try {
    const [comp, lobsRes] = await Promise.all([
      insuranceCompaniesApi.get(id),
      api.get('/line-of-business', { params: { per_page: 200 } }).catch(() => null),
    ])
    company.value = comp
    if (lobsRes?.data) {
      const lobArr = Array.isArray(lobsRes.data) ? lobsRes.data : (lobsRes.data?.data ?? [])
      lobOptions.value = lobArr.map((l: any) => ({ label: l.name, value: l.id }))
    }
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load company details', life: 4000 })
  } finally {
    loading.value = false
  }
})
</script>
