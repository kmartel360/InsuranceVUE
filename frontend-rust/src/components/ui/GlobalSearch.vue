<template>
  <div class="relative w-full">
    <AutoComplete
      ref="acRef"
      v-model="query"
      :suggestions="results"
      option-label="name"
      placeholder="🔍  Search clients…"
      :loading="loading"
      :min-length="2"
      force-selection
      class="w-full"
      style="width: 100%"
      :pt="{
        root: { class: 'w-full', style: 'width: 100%' },
        input: { class: 'w-full px-4 text-sm h-11 rounded-lg', style: 'width: 100%', autocomplete: 'off' },
      }"
      @complete="onSearch"
      @item-select="onSelect"
      @keydown.escape="clear"
    >
      <template #option="{ option }">
        <div class="flex items-center justify-between gap-4 w-full py-0.5 min-w-0">
          <div class="min-w-0 flex-1">
            <p class="font-medium text-surface-900 m-0 truncate text-sm">{{ option.name }}</p>
            <p class="text-xs text-surface-400 m-0 mt-0.5 truncate">
              {{ option.customer_code }}
              <template v-if="option.city">· {{ option.city }}<template v-if="option.province">, {{ option.province }}</template></template>
              <template v-if="option.matching_policy">
                · <span class="text-primary font-medium">Policy {{ option.matching_policy }}</span>
              </template>
            </p>
          </div>
          <i class="pi pi-arrow-right text-xs text-surface-300 shrink-0" />
        </div>
      </template>

      <!-- Empty state -->
      <template #empty>
        <div class="text-sm text-surface-400 px-3 py-2">No clients found</div>
      </template>
    </AutoComplete>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import AutoComplete from 'primevue/autocomplete'
import { useDebounceFn } from '@vueuse/core'
import { api } from '@/services/api'

interface SearchResult {
  customer_code: string
  name: string
  phone: string | null
  city: string | null
  province: string | null
  matching_policy: string | null
}

const router = useRouter()
const query = ref('')
const results = ref<SearchResult[]>([])
const loading = ref(false)
const acRef = ref<InstanceType<typeof AutoComplete> | null>(null)

function focusInput() {
  const inputEl = (acRef.value as any)?.$el?.querySelector('input') as HTMLElement | undefined
  inputEl?.focus()
}

function clear() {
  query.value = ''
  results.value = []
}

const fetchResults = useDebounceFn(async (q: string) => {
  loading.value = true
  try {
    const { data } = await api.get<SearchResult[]>('/clients/search', {
      params: { q, limit: 8 },
    })
    results.value = data
  } catch {
    results.value = []
  } finally {
    loading.value = false
  }
}, 200)

async function onSearch(event: { query: string }) {
  const q = event.query.trim()
  if (q.length < 2) {
    results.value = []
    return
  }
  await fetchResults(q)
}

function onSelect(event: { value: SearchResult }) {
  const code = event.value.customer_code
  clear()
  void router.push(`/clients/${code}`)
}

function onGlobalKey(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
    e.preventDefault()
    focusInput()
  }
}

onMounted(() => document.addEventListener('keydown', onGlobalKey))
onUnmounted(() => document.removeEventListener('keydown', onGlobalKey))
</script>

<style scoped>
/* Force full width — overrides PrimeVue's default display:inline-flex */
:deep(.p-autocomplete) {
  display: block;
  width: 100%;
}
:deep(.p-autocomplete-input) {
  width: 100%;
}
</style>
