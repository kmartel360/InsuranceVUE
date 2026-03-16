<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from 'axios'

interface Transaction {
  policy_number: string
  client_name?: string
  client_customer_code?: string
  company_name?: string
  lob_name?: string
  transaction_type?: string
  premium: number
  commission_rate?: number
  commission: number
}

interface MonthData {
  month: string
  statement_month: string
  transactions: Transaction[]
}

const route = useRoute()
const router = useRouter()

const loading = ref<boolean>(false)
const monthData = ref<MonthData>({
  month: '',
  statement_month: '',
  transactions: [],
})

const monthDisplay: ComputedRef<string> = computed(() => {
  if (!monthData.value.month) return ''
  return new Date(monthData.value.month + '-01').toLocaleDateString('en-US', { 
    month: 'long', 
    year: 'numeric' 
  })
})

const totalCommission: ComputedRef<number> = computed(() => {
  return monthData.value.transactions.reduce((sum, t) => sum + (t.commission || 0), 0)
})

const totalPremium: ComputedRef<number> = computed(() => {
  return monthData.value.transactions.reduce((sum, t) => sum + (t.premium || 0), 0)
})

const loadData = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await axios.get('/api/analytics/earnings/month-details', {
      params: {
        month: route.params.month,
        fiscal_year: route.query.fiscal_year,
      },
    })
    monthData.value = response.data
  } catch (error: any) {
    console.error('Error loading month details:', error)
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

const getTransactionTypeColor = (type?: string): string => {
  if (!type) return 'grey'
  const t = type.toUpperCase()
  if (t === 'NBS' || t === 'NEW BUSINESS') return 'success'
  if (t === 'RWL' || t === 'RENEWAL') return 'info'
  if (t === 'CAN' || t === 'CANCEL') return 'error'
  if (t === 'CHG' || t === 'CHANGE') return 'warning'
  return 'grey'
}

const goBack = (): void => {
  router.push({ 
    name: 'earnings', 
    query: { fiscal_year: route.query.fiscal_year } 
  })
}

const navigateToClient = (customerCode?: string): void => {
  if (customerCode) {
    router.push(`/clients/${customerCode}`)
  }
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
        <div class="d-flex align-center mb-2">
          <VBtn
            icon="lucide:arrow-left"
            variant="text"
            size="small"
            @click="goBack"
            class="me-2"
          />
          <h1 class="text-headline-large font-weight-bold">
            {{ monthDisplay }} Earnings
          </h1>
        </div>
        <p class="text-body-large text-medium-emphasis">
          Detailed transaction breakdown for payment month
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

    <!-- Summary Cards -->
    <VRow class="mb-6">
      <VCol cols="12" md="4">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:circle-dollar-sign" size="24" color="success" />
              <span class="text-body-small text-medium-emphasis">Total Commission</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(totalCommission) }}
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" md="4">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:circle-dollar-sign" size="24" color="primary" />
              <span class="text-body-small text-medium-emphasis">Total Premium</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(totalPremium) }}
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" md="4">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:files" size="24" color="info" />
              <span class="text-body-small text-medium-emphasis">Transactions</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ monthData.transactions.length }}
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Transactions Table -->
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:arrow-left-right" class="me-2" />
        Transactions
      </VCardTitle>

      <VCardText>
        <VProgressLinear v-if="loading" indeterminate color="primary" class="mb-4" />
        
        <div v-else-if="monthData.transactions.length === 0" class="text-center py-8">
          <VIcon icon="lucide:inbox" size="64" color="grey" class="mb-4" />
          <p class="text-body-large text-medium-emphasis">
            No transactions found for this month
          </p>
        </div>

        <VDataTable
          v-else
          :items="monthData.transactions"
          :headers="[
            { title: 'Policy Number', key: 'policy_number', sortable: true },
            { title: 'Client', key: 'client_name', sortable: true },
            { title: 'Company', key: 'company_name', sortable: true },
            { title: 'Line of Business', key: 'lob_name', sortable: true },
            { title: 'Type', key: 'transaction_type', sortable: true },
            { title: 'Premium', key: 'premium', sortable: true, align: 'end' },
            { title: 'Rate', key: 'commission_rate', sortable: true, align: 'end' },
            { title: 'Commission', key: 'commission', sortable: true, align: 'end' },
          ]"
          items-per-page="50"
          density="comfortable"
          hover
        >
          <template #item.policy_number="{ item }">
            <span
              class="font-weight-medium text-primary"
              :class="{ 'cursor-pointer': !!item.client_customer_code }"
              @click="navigateToClient(item.client_customer_code)"
            >
              {{ item.policy_number }}
            </span>
          </template>

          <template #item.client_name="{ item }">
            <span
              class="text-body-medium"
              :class="{ 'text-primary cursor-pointer': !!item.client_customer_code }"
              @click="navigateToClient(item.client_customer_code)"
            >
              {{ item.client_name || item.client_customer_code || '—' }}
            </span>
          </template>

          <template #item.company_name="{ item }">
            <span class="text-body-medium">{{ item.company_name || '—' }}</span>
          </template>

          <template #item.lob_name="{ item }">
            <span class="text-body-medium">{{ item.lob_name || '—' }}</span>
          </template>

          <template #item.transaction_type="{ item }">
            <VChip
              size="small"
              :color="getTransactionTypeColor(item.transaction_type)"
              variant="tonal"
            >
              {{ item.transaction_type || '—' }}
            </VChip>
          </template>

          <template #item.premium="{ item }">
            <span class="text-body-medium">
              {{ formatCurrency(item.premium || 0) }}
            </span>
          </template>

          <template #item.commission_rate="{ item }">
            <span v-if="item.commission_rate" class="text-body-medium">
              {{ (item.commission_rate * 100).toFixed(2) }}%
            </span>
            <span v-else class="text-disabled">—</span>
          </template>

          <template #item.commission="{ item }">
            <span class="font-weight-bold">
              {{ formatCurrency(item.commission || 0) }}
            </span>
          </template>

          <template #bottom>
            <div class="v-data-table-footer">
              <div class="v-data-table-footer__items-per-page" />
              <div class="v-data-table-footer__info">
                <div class="pa-4 d-flex justify-end align-center">
                  <div class="text-body-medium text-medium-emphasis me-4">
                    Total Premium: <strong>{{ formatCurrency(totalPremium) }}</strong>
                  </div>
                  <div class="text-body-large font-weight-bold">
                    Total Commission: {{ formatCurrency(totalCommission) }}
                  </div>
                </div>
              </div>
              <div class="v-data-table-footer__pagination" />
            </div>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>
  </div>
</template>
