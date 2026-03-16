<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import usersExtendedApi, { type CommissionSummary } from '@/services/usersExtendedApi'
import type { User } from '@/types'

const router = useRouter()

// State
const loading = ref(false)
const selectedPeriod = ref('')
const selectedUserId = ref<number | undefined>(undefined)
const users = ref<User[]>([])
const summary = ref<CommissionSummary | null>(null)

// Current period (default to current month)
const currentDate = new Date()
const currentYear = currentDate.getFullYear()
const currentMonth = String(currentDate.getMonth() + 1).padStart(2, '0')
const defaultPeriod = `${currentYear}-${currentMonth}`

// Period options (last 12 months + current year)
const periodOptions = computed(() => {
  const options: Array<{ value: string; title: string }> = []
  
  // Add current year option
  options.push({
    value: String(currentYear),
    title: `Full Year ${currentYear}`,
  })
  
  // Add last 12 months
  for (let i = 0; i < 12; i++) {
    const date = new Date(currentYear, currentDate.getMonth() - i, 1)
    const year = date.getFullYear()
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const value = `${year}-${month}`
    const title = date.toLocaleString('default', { month: 'long', year: 'numeric' })
    options.push({ value, title })
  }
  
  return options
})

// Computed
const displaySummary = computed(() => {
  if (!summary.value) return null
  return summary.value.summary
})

const ytdSummary = computed(() => {
  if (!summary.value) return null
  return summary.value.ytd_summary
})

const targets = computed(() => {
  if (!summary.value) return null
  return summary.value.targets
})

// Methods
const fetchSummary = async () => {
  if (!selectedUserId.value) return

  loading.value = true
  try {
    const params = selectedPeriod.value ? { period: selectedPeriod.value } : {}
    const response = await usersExtendedApi.getCommissionSummary(selectedUserId.value, params)
    summary.value = response || null
  } catch (error: any) {
    console.error('Error fetching commission summary:', error)
    summary.value = null
  } finally {
    loading.value = false
  }
}

const handleUserChange = () => {
  if (selectedUserId.value) {
    fetchSummary()
  } else {
    summary.value = null
  }
}

const handlePeriodChange = () => {
  fetchSummary()
}

const viewUserDetails = (userId: number) => {
  router.push(`/admin/users/${userId}/performance`)
}

// Format currency
const formatCurrency = (value: number | null | undefined) => {
  if (value === null || value === undefined) return '$0.00'
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(value)
}

// Format percentage
const formatPercentage = (value: number | null | undefined) => {
  if (value === null || value === undefined) return 'N/A'
  return `${value.toFixed(1)}%`
}

// Lifecycle
onMounted(() => {
  selectedPeriod.value = defaultPeriod
  // TODO: Fetch users list from API
  // For now, component expects user to be selected from elsewhere
})
</script>

<template>
  <div>
    <!-- Header -->
    <VRow>
      <VCol cols="12">
        <div class="mb-6">
          <h2 class="text-headline-large font-weight-bold mb-1">
            Commission Reports
          </h2>
          <p class="text-body-large text-medium-emphasis">
            View agent commission summaries and performance metrics
          </p>
        </div>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VRow>
      <VCol
        cols="12"
        md="6"
      >
        <VCard>
          <VCardText>
            <VSelect
              v-model="selectedUserId"
              label="Select Agent"
              :items="users"
              item-title="username"
              item-value="id"
              clearable
              @update:model-value="handleUserChange"
            >
              <template #prepend-inner>
                <VIcon icon="lucide:user" />
              </template>
            </VSelect>
          </VCardText>
        </VCard>
      </VCol>
      <VCol
        cols="12"
        md="6"
      >
        <VCard>
          <VCardText>
            <VSelect
              v-model="selectedPeriod"
              label="Period"
              :items="periodOptions"
              @update:model-value="handlePeriodChange"
            >
              <template #prepend-inner>
                <VIcon icon="lucide:calendar" />
              </template>
            </VSelect>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Loading State -->
    <VRow v-if="loading">
      <VCol cols="12">
        <div class="text-center py-12">
          <VProgressCircular
            indeterminate
            color="primary"
            size="64"
          />
          <p class="text-body-large mt-4">
            Loading commission summary...
          </p>
        </div>
      </VCol>
    </VRow>

    <!-- Empty State -->
    <VRow v-else-if="!selectedUserId">
      <VCol cols="12">
        <VCard class="text-center py-12">
          <VIcon
            icon="lucide:bar-chart-2"
            size="64"
            color="grey-lighten-2"
            class="mb-4"
          />
          <h3 class="text-headline-medium mb-2">
            Select an Agent
          </h3>
          <p class="text-body-large text-medium-emphasis">
            Choose an agent from the dropdown to view their commission summary
          </p>
        </VCard>
      </VCol>
    </VRow>

    <!-- Summary Dashboard -->
    <template v-else-if="displaySummary">
      <!-- Period Summary Cards -->
      <VRow>
        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="d-flex justify-space-between align-center">
                <div>
                  <p class="text-body-small text-medium-emphasis mb-1">
                    Total Policies
                  </p>
                  <h3 class="text-headline-large font-weight-bold">
                    {{ displaySummary.total_policies }}
                  </h3>
                </div>
                <VAvatar
                  color="primary"
                  variant="tonal"
                  size="48"
                >
                  <VIcon
                    icon="lucide:file-text"
                    size="24"
                  />
                </VAvatar>
              </div>
            </VCardText>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="d-flex justify-space-between align-center">
                <div>
                  <p class="text-body-small text-medium-emphasis mb-1">
                    Total Premium
                  </p>
                  <h3 class="text-headline-medium font-weight-bold">
                    {{ formatCurrency(displaySummary.total_premium) }}
                  </h3>
                </div>
                <VAvatar
                  color="secondary"
                  variant="tonal"
                  size="48"
                >
                  <VIcon
                    icon="lucide:circle-dollar-sign"
                    size="24"
                  />
                </VAvatar>
              </div>
            </VCardText>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="d-flex justify-space-between align-center">
                <div>
                  <p class="text-body-small text-medium-emphasis mb-1">
                    Total Commission
                  </p>
                  <h3 class="text-headline-medium font-weight-bold">
                    {{ formatCurrency(displaySummary.total_commission) }}
                  </h3>
                </div>
                <VAvatar
                  color="success"
                  variant="tonal"
                  size="48"
                >
                  <VIcon
                    icon="lucide:dollar-sign"
                    size="24"
                  />
                </VAvatar>
              </div>
            </VCardText>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="d-flex justify-space-between align-center">
                <div>
                  <p class="text-body-small text-medium-emphasis mb-1">
                    Agent Share
                  </p>
                  <h3 class="text-headline-medium font-weight-bold">
                    {{ formatCurrency(displaySummary.agent_share) }}
                  </h3>
                </div>
                <VAvatar
                  color="info"
                  variant="tonal"
                  size="48"
                >
                  <VIcon
                    icon="lucide:arrow-left-right"
                    size="24"
                  />
                </VAvatar>
              </div>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <!-- Transaction Breakdown -->
      <VRow>
        <VCol
          cols="12"
          md="8"
        >
          <VCard>
            <VCardTitle class="d-flex justify-space-between align-center">
              <span>Transaction Breakdown</span>
              <VChip
                size="small"
                color="primary"
              >
                {{ selectedPeriod }}
              </VChip>
            </VCardTitle>
            <VCardText>
              <VRow>
                <VCol
                  cols="6"
                  sm="3"
                >
                  <div class="stat-box">
                    <VIcon
                      icon="lucide:circle-plus"
                      color="success"
                      class="mb-2"
                    />
                    <div class="text-headline-small font-weight-bold">
                      {{ displaySummary.new_business }}
                    </div>
                    <div class="text-body-small text-medium-emphasis">
                      New Business
                    </div>
                  </div>
                </VCol>
                <VCol
                  cols="6"
                  sm="3"
                >
                  <div class="stat-box">
                    <VIcon
                      icon="lucide:refresh-cw"
                      color="primary"
                      class="mb-2"
                    />
                    <div class="text-headline-small font-weight-bold">
                      {{ displaySummary.renewals }}
                    </div>
                    <div class="text-body-small text-medium-emphasis">
                      Renewals
                    </div>
                  </div>
                </VCol>
                <VCol
                  cols="6"
                  sm="3"
                >
                  <div class="stat-box">
                    <VIcon
                      icon="lucide:x-circle"
                      color="error"
                      class="mb-2"
                    />
                    <div class="text-headline-small font-weight-bold">
                      {{ displaySummary.cancellations }}
                    </div>
                    <div class="text-body-small text-medium-emphasis">
                      Cancellations
                    </div>
                  </div>
                </VCol>
                <VCol
                  cols="6"
                  sm="3"
                >
                  <div class="stat-box">
                    <VIcon
                      icon="lucide:pencil"
                      color="warning"
                      class="mb-2"
                    />
                    <div class="text-headline-small font-weight-bold">
                      {{ displaySummary.endorsements }}
                    </div>
                    <div class="text-body-small text-medium-emphasis">
                      Endorsements
                    </div>
                  </div>
                </VCol>
              </VRow>

              <VDivider class="my-4" />

              <div class="d-flex justify-space-between">
                <span class="text-body-medium">Average Commission per Policy:</span>
                <span class="font-weight-bold">{{ formatCurrency(displaySummary.average_commission) }}</span>
              </div>
            </VCardText>
          </VCard>
        </VCol>

        <!-- Targets Card -->
        <VCol
          v-if="targets"
          cols="12"
          md="4"
        >
          <VCard>
            <VCardTitle>Performance vs Targets</VCardTitle>
            <VCardText>
              <div class="mb-4">
                <div class="d-flex justify-space-between mb-2">
                  <span class="text-body-medium">Policy Target:</span>
                  <span class="font-weight-medium">
                    {{ displaySummary.total_policies }} / {{ targets.monthly_target_policies || 'N/A' }}
                  </span>
                </div>
                <VProgressLinear
                  :model-value="targets.achievement_policies || 0"
                  :color="(targets.achievement_policies || 0) >= 100 ? 'success' : 'primary'"
                  height="8"
                  rounded
                />
                <div class="text-body-small text-medium-emphasis text-end mt-1">
                  {{ formatPercentage(targets.achievement_policies) }}
                </div>
              </div>

              <div>
                <div class="d-flex justify-space-between mb-2">
                  <span class="text-body-medium">Revenue Target:</span>
                  <span class="font-weight-medium">
                    {{ formatCurrency(displaySummary.total_commission) }} / {{ formatCurrency(targets.monthly_target_revenue) }}
                  </span>
                </div>
                <VProgressLinear
                  :model-value="targets.achievement_revenue || 0"
                  :color="(targets.achievement_revenue || 0) >= 100 ? 'success' : 'warning'"
                  height="8"
                  rounded
                />
                <div class="text-body-small text-medium-emphasis text-end mt-1">
                  {{ formatPercentage(targets.achievement_revenue) }}
                </div>
              </div>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <!-- YTD Summary -->
      <VRow v-if="ytdSummary">
        <VCol cols="12">
          <VCard>
            <VCardTitle>Year-to-Date Summary</VCardTitle>
            <VCardText>
              <VRow>
                <VCol
                  cols="12"
                  sm="6"
                >
                  <div class="ytd-stat">
                    <VIcon
                      icon="lucide:trending-up"
                      color="primary"
                      class="me-2"
                    />
                    <div>
                      <div class="text-body-small text-medium-emphasis">
                        YTD Policies
                      </div>
                      <div class="text-headline-medium font-weight-bold">
                        {{ ytdSummary.total_policies }}
                      </div>
                    </div>
                  </div>
                </VCol>
                <VCol
                  cols="12"
                  sm="6"
                >
                  <div class="ytd-stat">
                    <VIcon
                      icon="lucide:coins"
                      color="success"
                      class="me-2"
                    />
                    <div>
                      <div class="text-body-small text-medium-emphasis">
                        YTD Commission
                      </div>
                      <div class="text-headline-medium font-weight-bold">
                        {{ formatCurrency(ytdSummary.total_commission) }}
                      </div>
                    </div>
                  </div>
                </VCol>
              </VRow>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <!-- Actions -->
      <VRow>
        <VCol cols="12">
          <VCard>
            <VCardActions class="justify-end pa-4">
              <VBtn
                variant="outlined"
                prepend-icon="lucide:eye"
                @click="viewUserDetails(selectedUserId!)"
              >
                View Full Performance Report
              </VBtn>
            </VCardActions>
          </VCard>
        </VCol>
      </VRow>
    </template>
  </div>
</template>

<style scoped>
.stat-box {
  text-align: center;
  padding: 16px;
  border-radius: 8px;
  background-color: rgba(0, 0, 0, 0.02);
}

.ytd-stat {
  display: flex;
  align-items: center;
  padding: 16px;
}
</style>
