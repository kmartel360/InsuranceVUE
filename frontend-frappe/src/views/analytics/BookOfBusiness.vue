<script setup lang="ts">
import { ref, onMounted } from 'vue'
import axios from '@/config/api'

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
  date_range: { from: string; to: string }
  summary: Summary
  companies: Company[]
}

const loading = ref(false)
const activeOnly = ref(true)
const includeUnassigned = ref(true)
const expandedCompanies = ref<Set<string>>(new Set())

const data = ref<BookOfBusinessData>({
  date_range: { from: '', to: '' },
  summary: {
    total_policies: 0,
    total_premium: 0,
    total_commission: 0,
    company_count: 0,
    personal: { policy_count: 0, total_premium: 0, total_commission: 0 },
    commercial: { policy_count: 0, total_premium: 0, total_commission: 0 },
  },
  companies: [],
})

async function loadData() {
  loading.value = true
  try {
    const res = await axios.get('/api/analytics/book-of-business', {
      params: { active_only: activeOnly.value, include_unassigned: includeUnassigned.value },
    })
    data.value = res.data
  } catch (e) {
    console.error('Error loading book of business:', e)
  } finally {
    loading.value = false
  }
}

function toggleCompany(key: string) {
  if (expandedCompanies.value.has(key)) {
    expandedCompanies.value.delete(key)
  } else {
    expandedCompanies.value.add(key)
  }
}

function isExpanded(key: string) {
  return expandedCompanies.value.has(key)
}

const fmt = (n: number) =>
  new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD', maximumFractionDigits: 0 }).format(n)

const pct = (part: number, total: number) =>
  total ? ((part / total) * 100).toFixed(1) + '%' : '0%'

onMounted(loadData)
</script>

<template>
  <div class="space-y-5">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h1 class="text-xl font-semibold text-gray-900">Book of Business</h1>
        <p class="text-sm text-gray-500 mt-0.5">
          12-month rolling window &mdash; premium &amp; policy distribution by insurer
        </p>
      </div>
      <Button variant="outline" theme="gray" :loading="loading" @click="loadData">
        <template #prefix>
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99" />
          </svg>
        </template>
        Refresh
      </Button>
    </div>

    <!-- Filters -->
    <div class="bg-white rounded-xl border border-gray-200 p-4 flex flex-wrap gap-6">
      <label class="flex items-center gap-2.5 cursor-pointer select-none">
        <input
          v-model="activeOnly"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500 cursor-pointer"
          @change="loadData"
        />
        <span class="text-sm text-gray-700 font-medium">Non-Expired Only</span>
        <span class="text-xs text-gray-400">(cancelled always excluded)</span>
      </label>
      <label class="flex items-center gap-2.5 cursor-pointer select-none">
        <input
          v-model="includeUnassigned"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500 cursor-pointer"
          @change="loadData"
        />
        <span class="text-sm text-gray-700 font-medium">Include Unassigned</span>
      </label>
    </div>

    <!-- Stat cards -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Companies</p>
        <p class="text-2xl font-semibold text-gray-900">{{ data.summary.company_count }}</p>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Policies</p>
        <p class="text-2xl font-semibold text-gray-900">{{ data.summary.total_policies }}</p>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Total Premium</p>
        <p class="text-2xl font-semibold text-gray-900">{{ fmt(data.summary.total_premium) }}</p>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Total Commission</p>
        <p class="text-2xl font-semibold text-gray-900">{{ fmt(data.summary.total_commission) }}</p>
      </div>
    </div>

    <!-- Personal / Commercial split -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <!-- Personal -->
      <div class="bg-white rounded-xl border border-gray-200 p-5">
        <div class="flex items-center gap-2 mb-4">
          <div class="w-8 h-8 rounded-lg bg-blue-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-blue-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
              <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
            </svg>
          </div>
          <div>
            <p class="text-sm font-semibold text-gray-900">Personal Lines</p>
            <p class="text-xs text-gray-500">Individual policies</p>
          </div>
        </div>
        <div class="grid grid-cols-3 gap-3">
          <div>
            <p class="text-xs text-gray-500 mb-0.5">Policies</p>
            <p class="text-lg font-semibold text-gray-900">{{ data.summary.personal.policy_count }}</p>
            <p class="text-xs text-gray-400">{{ pct(data.summary.personal.policy_count, data.summary.total_policies) }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-500 mb-0.5">Premium</p>
            <p class="text-sm font-semibold text-gray-900">{{ fmt(data.summary.personal.total_premium) }}</p>
            <p class="text-xs text-gray-400">{{ pct(data.summary.personal.total_premium, data.summary.total_premium) }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-500 mb-0.5">Commission</p>
            <p class="text-sm font-semibold text-gray-900">{{ fmt(data.summary.personal.total_commission) }}</p>
            <p class="text-xs text-gray-400">{{ pct(data.summary.personal.total_commission, data.summary.total_commission) }}</p>
          </div>
        </div>
      </div>

      <!-- Commercial -->
      <div class="bg-white rounded-xl border border-gray-200 p-5">
        <div class="flex items-center gap-2 mb-4">
          <div class="w-8 h-8 rounded-lg bg-green-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-green-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 21h16.5M4.5 3h15M5.25 3v18m13.5-18v18M9 6.75h1.5m-1.5 3h1.5m-1.5 3h1.5m3-6H15m-1.5 3H15m-1.5 3H15M9 21v-3.375c0-.621.504-1.125 1.125-1.125h3.75c.621 0 1.125.504 1.125 1.125V21" />
            </svg>
          </div>
          <div>
            <p class="text-sm font-semibold text-gray-900">Commercial Lines</p>
            <p class="text-xs text-gray-500">Business policies</p>
          </div>
        </div>
        <div class="grid grid-cols-3 gap-3">
          <div>
            <p class="text-xs text-gray-500 mb-0.5">Policies</p>
            <p class="text-lg font-semibold text-gray-900">{{ data.summary.commercial.policy_count }}</p>
            <p class="text-xs text-gray-400">{{ pct(data.summary.commercial.policy_count, data.summary.total_policies) }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-500 mb-0.5">Premium</p>
            <p class="text-sm font-semibold text-gray-900">{{ fmt(data.summary.commercial.total_premium) }}</p>
            <p class="text-xs text-gray-400">{{ pct(data.summary.commercial.total_premium, data.summary.total_premium) }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-500 mb-0.5">Commission</p>
            <p class="text-sm font-semibold text-gray-900">{{ fmt(data.summary.commercial.total_commission) }}</p>
            <p class="text-xs text-gray-400">{{ pct(data.summary.commercial.total_commission, data.summary.total_commission) }}</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Companies accordion -->
    <div class="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <div class="px-5 py-3.5 border-b border-gray-100 flex items-center gap-2">
        <svg class="w-4 h-4 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 21h16.5M4.5 3h15M5.25 3v18m13.5-18v18M9 6.75h1.5m-1.5 3h1.5m-1.5 3h1.5m3-6H15m-1.5 3H15m-1.5 3H15M9 21v-3.375c0-.621.504-1.125 1.125-1.125h3.75c.621 0 1.125.504 1.125 1.125V21" />
        </svg>
        <h2 class="text-sm font-semibold text-gray-900">Insurance Companies</h2>
        <Badge v-if="data.companies.length" theme="blue" class="ml-auto">{{ data.companies.length }}</Badge>
      </div>

      <!-- Loading -->
      <div v-if="loading" class="flex items-center justify-center py-12">
        <Spinner class="w-6 h-6 text-blue-600" />
      </div>

      <!-- Empty -->
      <div v-else-if="data.companies.length === 0" class="text-center py-12 text-sm text-gray-500">
        No policies found in the last 12 months
      </div>

      <!-- List -->
      <div v-else class="divide-y divide-gray-100">
        <div v-for="company in data.companies" :key="String(company.id ?? 'unassigned')">
          <!-- Company header row -->
          <button
            class="w-full flex items-center gap-4 px-5 py-3.5 hover:bg-gray-50 transition-colors text-left"
            @click="toggleCompany(String(company.id ?? 'unassigned'))"
          >
            <!-- Chevron -->
            <svg
              :class="['w-4 h-4 text-gray-400 transition-transform shrink-0', isExpanded(String(company.id ?? 'unassigned')) ? 'rotate-90' : '']"
              viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
            >
              <path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" />
            </svg>

            <!-- Name + count -->
            <div class="flex-1 min-w-0">
              <p class="text-sm font-medium text-gray-900 truncate">{{ company.name }}</p>
              <p class="text-xs text-gray-500">{{ company.policy_count }} {{ company.policy_count === 1 ? 'policy' : 'policies' }}</p>
            </div>

            <!-- Stats -->
            <div class="hidden sm:flex items-center gap-6 shrink-0 text-right">
              <div>
                <p class="text-xs text-gray-400">Premium</p>
                <p class="text-sm font-semibold text-gray-900">{{ fmt(company.total_premium) }}</p>
                <p class="text-xs text-green-600">{{ pct(company.total_premium, data.summary.total_premium) }}</p>
              </div>
              <div>
                <p class="text-xs text-gray-400">Commission</p>
                <p class="text-sm font-semibold text-gray-900">{{ fmt(company.total_commission) }}</p>
                <p class="text-xs text-blue-600">{{ pct(company.total_commission, data.summary.total_commission) }}</p>
              </div>
            </div>
          </button>

          <!-- LOB detail table -->
          <div v-if="isExpanded(String(company.id ?? 'unassigned'))" class="bg-gray-50 border-t border-gray-100 px-5 py-3">
            <p v-if="company.lines_of_business.length === 0" class="text-sm text-gray-400 py-2 text-center">
              No line of business breakdown available
            </p>
            <table v-else class="w-full text-sm">
              <thead>
                <tr class="text-xs text-gray-500 uppercase tracking-wide">
                  <th class="text-left pb-2 font-medium">Line of Business</th>
                  <th class="text-right pb-2 font-medium">Policies</th>
                  <th class="text-right pb-2 font-medium">Premium</th>
                  <th class="text-right pb-2 font-medium">% of Company</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-200">
                <tr v-for="lob in company.lines_of_business" :key="lob.name">
                  <td class="py-2 text-gray-700">{{ lob.name }}</td>
                  <td class="py-2 text-right text-gray-600">{{ lob.count }}</td>
                  <td class="py-2 text-right font-medium text-gray-900">{{ fmt(lob.premium) }}</td>
                  <td class="py-2 text-right">
                    <Badge theme="blue">{{ pct(lob.premium, company.total_premium) }}</Badge>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
