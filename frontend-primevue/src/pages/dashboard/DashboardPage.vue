<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div>
      <h2 class="text-2xl font-bold text-surface-900 m-0">Dashboard</h2>
      <p class="text-surface-400 text-sm mt-1 mb-0">{{ monthLabel }}</p>
    </div>

    <!-- KPI stat cards -->
    <div class="grid grid-cols-2 xl:grid-cols-4 gap-4">
      <Card v-for="card in kpiCards" :key="card.label" class="!shadow-sm">
        <template #content>
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <p class="text-surface-400 text-xs uppercase tracking-wider font-semibold m-0 mb-2">
                {{ card.label }}
              </p>
              <p class="text-3xl font-bold text-surface-900 m-0 leading-none">
                <template v-if="cardStats !== null">{{ card.value }}</template>
                <Skeleton v-else height="2.25rem" width="3.5rem" />
              </p>
              <p v-if="card.sub && cardStats !== null" class="text-xs mt-2 mb-0" :class="card.subClass">
                {{ card.sub }}
              </p>
            </div>
            <div :class="['shrink-0 w-11 h-11 rounded-xl flex items-center justify-center', card.bgClass]">
              <i :class="['pi text-lg', card.icon, card.textClass]" />
            </div>
          </div>
        </template>
      </Card>
    </div>

    <!-- Monthly performance -->
    <div>
      <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">
        This Month's Performance
      </h3>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card v-for="perf in perfCards" :key="perf.label" class="!shadow-sm">
          <template #content>
            <div class="flex items-center gap-2 mb-4">
              <span :class="['w-2.5 h-2.5 rounded-full shrink-0', perf.dotClass]" />
              <span class="text-sm font-semibold text-surface-800">{{ perf.label }}</span>
            </div>
            <div class="space-y-3">
              <div class="flex justify-between items-baseline">
                <span class="text-xs text-surface-400 uppercase tracking-wide">Premium</span>
                <span class="font-bold text-surface-900">
                  <template v-if="monthStats !== null">{{ fmt(perf.premium) }}</template>
                  <Skeleton v-else height="1.1rem" width="70px" />
                </span>
              </div>
              <div class="flex justify-between items-baseline">
                <span class="text-xs text-surface-400 uppercase tracking-wide">Commission</span>
                <span :class="['font-bold', perf.commClass]">
                  <template v-if="monthStats !== null">{{ fmt(perf.commission) }}</template>
                  <Skeleton v-else height="1.1rem" width="70px" />
                </span>
              </div>
            </div>
          </template>
        </Card>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import Skeleton from 'primevue/skeleton'
import { dashboardApi, type CardStats, type MonthStats } from '@/services/dashboardApi'

const cardStats = ref<CardStats | null>(null)
const monthStats = ref<MonthStats | null>(null)

const monthLabel = computed(() =>
  new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
)

function fmt(value: number): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value)
}

const kpiCards = computed(() => {
  const s = cardStats.value
  const overdue = s?.overdueFollowups ?? 0
  return [
    {
      label: 'Total Clients',
      value: s?.totalClients ?? 0,
      sub: s ? `${s.activeClients} active` : null,
      subClass: 'text-surface-400',
      icon: 'pi-users',
      bgClass: 'bg-blue-50',
      textClass: 'text-blue-500',
    },
    {
      label: 'Active Policies',
      value: s?.activePolicies ?? 0,
      sub: s ? `${s.totalPolicies} total` : null,
      subClass: 'text-surface-400',
      icon: 'pi-file',
      bgClass: 'bg-teal-50',
      textClass: 'text-teal-600',
    },
    {
      label: 'Open Activities',
      value: s?.openActivities ?? 0,
      sub: null,
      subClass: '',
      icon: 'pi-clock',
      bgClass: 'bg-amber-50',
      textClass: 'text-amber-600',
    },
    {
      label: 'Overdue',
      value: overdue,
      sub: overdue ? 'Requires attention' : 'All caught up',
      subClass: overdue ? 'text-red-500 font-medium' : 'text-teal-600',
      icon: 'pi-exclamation-triangle',
      bgClass: overdue ? 'bg-red-50' : 'bg-teal-50',
      textClass: overdue ? 'text-red-500' : 'text-teal-600',
    },
  ]
})

const perfCards = computed(() => {
  const s = monthStats.value
  return [
    {
      label: 'New Business',
      premium: s?.newbusinesspremium ?? 0,
      commission: s?.newbusinesscommission ?? 0,
      dotClass: 'bg-primary',
      commClass: 'text-primary',
    },
    {
      label: 'Renewals',
      premium: s?.renewalpremium ?? 0,
      commission: s?.renewalcommission ?? 0,
      dotClass: 'bg-teal-500',
      commClass: 'text-teal-600',
    },
    {
      label: 'Total',
      premium: s?.totalpremium ?? 0,
      commission: s?.totalcommission ?? 0,
      dotClass: 'bg-surface-300',
      commClass: 'text-surface-800',
    },
  ]
})

onMounted(async () => {
  try {
    const [cards, month] = await Promise.all([
      dashboardApi.getCardStats(),
      dashboardApi.getMonthStats(),
    ])
    cardStats.value = cards
    monthStats.value = month
  } catch (e) {
    console.error('Dashboard stats failed:', e)
  }
})
</script>
