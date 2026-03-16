<script setup lang="ts">
import { ref, onMounted } from 'vue'
import axios from 'axios'

interface DateRange {
  from: string
  to: string
}

interface PersonalCommercialStats {
  policy_count: number
  total_premium: number
  total_commission: number
}

interface Summary {
  total_policies: number
  total_premium: number
  total_commission: number
  company_count: number
  personal: PersonalCommercialStats
  commercial: PersonalCommercialStats
}

interface LineOfBusinessBreakdown {
  name: string
  count: number
  premium: number
}

interface Company {
  id: number | null
  name: string
  policy_count: number
  total_premium: number
  total_commission: number
  lines_of_business: LineOfBusinessBreakdown[]
}

interface BookOfBusinessData {
  date_range: DateRange
  agent: { id: number | null; name: string | null }
  summary: Summary
  companies: Company[]
}

const loading = ref<boolean>(false)
const activeOnly = ref<boolean>(true)
const includeUnassigned = ref<boolean>(true)

const data = ref<BookOfBusinessData>({
  date_range: { from: '', to: '' },
  agent: { id: null, name: null },
  summary: {
    total_policies: 0,
    total_premium: 0,
    total_commission: 0,
    company_count: 0,
    personal: { policy_count: 0, total_premium: 0, total_commission: 0 },
    commercial: { policy_count: 0, total_premium: 0, total_commission: 0 }
  },
  companies: [],
})

const loadData = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await axios.get('/api/analytics/book-of-business', {
      params: {
        active_only: activeOnly.value,
        include_unassigned: includeUnassigned.value,
      },
    })
    data.value = response.data
  } catch (error: any) {
    console.error('Error loading book of business:', error)
  } finally {
    loading.value = false
  }
}

const formatCurrency = (value: number): string => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(value)
}

const formatPercent = (part: number, total: number): string => {
  if (!total) return '0%'
  return ((part / total) * 100).toFixed(1) + '%'
}

onMounted(() => {
  loadData()
})
</script>

<template>
  <div>
    <!-- Header -->
    <div class="d-flex justify-space-between align-center mb-6">
      <div>
        <h1 class="text-headline-large font-weight-bold mb-2">
          Book of Business
        </h1>
        <p class="text-body-large text-medium-emphasis">
          12-month rolling window &bull; {{ data.agent.name ? data.agent.name + '\'s policies' : 'My policies' }} by insurance company
        </p>
      </div>

      <VBtn
        :loading="loading"
        prepend-icon="lucide:refresh-cw"
        @click="loadData"
      >
        Refresh
      </VBtn>
    </div>

    <!-- Filters -->
    <VCard class="mb-6">
      <VCardText>
        <VRow>
          <VCol cols="12" md="6">
            <VSwitch
              v-model="activeOnly"
              label="Non-Expired Only"
              color="primary"
              hint="Cancelled policies always excluded"
              persistent-hint
              @update:model-value="loadData"
            />
          </VCol>
          <VCol cols="12" md="6">
            <VSwitch
              v-model="includeUnassigned"
              label="Include Unassigned"
              color="primary"
              @update:model-value="loadData"
            />
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Summary Cards -->
    <VRow class="mb-6">
      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:building" size="24" color="primary" />
              <span class="text-body-small text-medium-emphasis">Companies</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ data.summary.company_count }}
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:files" size="24" color="info" />
              <span class="text-body-small text-medium-emphasis">Policies</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ data.summary.total_policies }}
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:circle-dollar-sign" size="24" color="success" />
              <span class="text-body-small text-medium-emphasis">Total Premium</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(data.summary.total_premium) }}
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:percent" size="24" color="warning" />
              <span class="text-body-small text-medium-emphasis">My Commission</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(data.summary.total_commission) }}
            </div>
            <div class="text-body-small text-medium-emphasis mt-1">Actual earned (agent share)</div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Personal vs Commercial Breakdown -->
    <VRow class="mb-6">
      <VCol cols="12" md="6">
        <VCard color="primary" variant="tonal">
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-4">
              <div>
                <div class="d-flex align-center mb-2">
                  <VIcon icon="lucide:user" size="28" color="primary" class="me-2" />
                  <span class="text-headline-small font-weight-bold">Personal Lines</span>
                </div>
                <div class="text-body-small text-medium-emphasis">
                  Individual insurance policies
                </div>
              </div>
            </div>

            <VRow density="compact">
              <VCol cols="4">
                <div class="text-body-small text-medium-emphasis mb-1">Policies</div>
                <div class="text-headline-small font-weight-bold">
                  {{ data.summary.personal.policy_count }}
                </div>
                <div class="text-body-small">
                  {{ formatPercent(data.summary.personal.policy_count, data.summary.total_policies) }}
                </div>
              </VCol>
              <VCol cols="4">
                <div class="text-body-small text-medium-emphasis mb-1">Premium</div>
                <div class="text-label-large font-weight-bold">
                  {{ formatCurrency(data.summary.personal.total_premium) }}
                </div>
                <div class="text-body-small">
                  {{ formatPercent(data.summary.personal.total_premium, data.summary.total_premium) }}
                </div>
              </VCol>
              <VCol cols="4">
                <div class="text-body-small text-medium-emphasis mb-1">Commission</div>
                <div class="text-label-large font-weight-bold">
                  {{ formatCurrency(data.summary.personal.total_commission) }}
                </div>
                <div class="text-body-small">
                  {{ formatPercent(data.summary.personal.total_commission, data.summary.total_commission) }}
                </div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" md="6">
        <VCard color="success" variant="tonal">
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-4">
              <div>
                <div class="d-flex align-center mb-2">
                  <VIcon icon="lucide:building-2" size="28" color="success" class="me-2" />
                  <span class="text-headline-small font-weight-bold">Commercial Lines</span>
                </div>
                <div class="text-body-small text-medium-emphasis">
                  Business insurance policies
                </div>
              </div>
            </div>

            <VRow density="compact">
              <VCol cols="4">
                <div class="text-body-small text-medium-emphasis mb-1">Policies</div>
                <div class="text-headline-small font-weight-bold">
                  {{ data.summary.commercial.policy_count }}
                </div>
                <div class="text-body-small">
                  {{ formatPercent(data.summary.commercial.policy_count, data.summary.total_policies) }}
                </div>
              </VCol>
              <VCol cols="4">
                <div class="text-body-small text-medium-emphasis mb-1">Premium</div>
                <div class="text-label-large font-weight-bold">
                  {{ formatCurrency(data.summary.commercial.total_premium) }}
                </div>
                <div class="text-body-small">
                  {{ formatPercent(data.summary.commercial.total_premium, data.summary.total_premium) }}
                </div>
              </VCol>
              <VCol cols="4">
                <div class="text-body-small text-medium-emphasis mb-1">Commission</div>
                <div class="text-label-large font-weight-bold">
                  {{ formatCurrency(data.summary.commercial.total_commission) }}
                </div>
                <div class="text-body-small">
                  {{ formatPercent(data.summary.commercial.total_commission, data.summary.total_commission) }}
                </div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Companies Table -->
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:building" class="me-2" />
        Insurance Companies
      </VCardTitle>

      <VCardText>
        <VProgressLinear v-if="loading" indeterminate color="primary" class="mb-4" />

        <div v-if="!loading && data.companies.length === 0" class="text-center py-8">
          <VIcon icon="lucide:inbox" size="64" color="grey" class="mb-4" />
          <p class="text-body-large text-medium-emphasis">
            No policies found in the last 12 months
          </p>
        </div>

        <div v-else>
          <VExpansionPanels variant="accordion">
            <VExpansionPanel
              v-for="company in data.companies"
              :key="company.id || 'unassigned'"
            >
              <VExpansionPanelTitle>
                <div class="d-flex align-center justify-space-between" style="width: 100%;">
                  <div class="d-flex align-center">
                    <VIcon
                      :icon="company.id ? 'lucide:building' : 'lucide:circle-help'"
                      class="me-3"
                      :color="company.id ? 'primary' : 'grey'"
                    />
                    <div>
                      <div class="text-body-large font-weight-medium">
                        {{ company.name }}
                      </div>
                      <div class="text-body-small text-medium-emphasis">
                        {{ company.policy_count }} {{ company.policy_count === 1 ? 'policy' : 'policies' }}
                      </div>
                    </div>
                  </div>

                  <div class="d-flex gap-6 me-4">
                    <div class="text-end">
                      <div class="text-body-small text-medium-emphasis">Premium</div>
                      <div class="text-label-large font-weight-bold">
                        {{ formatCurrency(company.total_premium) }}
                      </div>
                      <div class="text-body-small text-success">
                        {{ formatPercent(company.total_premium, data.summary.total_premium) }}
                      </div>
                    </div>

                    <div class="text-end">
                      <div class="text-body-small text-medium-emphasis">Commission</div>
                      <div class="text-label-large font-weight-bold">
                        {{ formatCurrency(company.total_commission) }}
                      </div>
                      <div class="text-body-small text-warning">
                        {{ formatPercent(company.total_commission, data.summary.total_commission) }}
                      </div>
                    </div>
                  </div>
                </div>
              </VExpansionPanelTitle>

              <VExpansionPanelText>
                <div v-if="company.lines_of_business.length === 0" class="text-center py-4 text-medium-emphasis">
                  No line of business breakdown available
                </div>

                <VTable v-else density="compact">
                  <thead>
                    <tr>
                      <th>Line of Business</th>
                      <th class="text-end">Policies</th>
                      <th class="text-end">Premium</th>
                      <th class="text-end">% of Company</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="lob in company.lines_of_business" :key="lob.name">
                      <td>{{ lob.name }}</td>
                      <td class="text-end">{{ lob.count }}</td>
                      <td class="text-end">{{ formatCurrency(lob.premium) }}</td>
                      <td class="text-end">
                        <VChip size="small" color="primary" variant="tonal">
                          {{ formatPercent(lob.premium, company.total_premium) }}
                        </VChip>
                      </td>
                    </tr>
                  </tbody>
                </VTable>
              </VExpansionPanelText>
            </VExpansionPanel>
          </VExpansionPanels>
        </div>
      </VCardText>
    </VCard>
  </div>
</template>

<style scoped>
.gap-6 {
  gap: 1.5rem;
}
</style>
