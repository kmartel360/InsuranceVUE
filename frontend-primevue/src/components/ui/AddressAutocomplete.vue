<template>
  <AutoComplete
    v-model="displayValue"
    :suggestions="suggestions"
    :delay="350"
    class="w-full"
    :input-class="inputClass"
    :placeholder="placeholder"
    :disabled="disabled"
    @complete="fetchSuggestions"
    @item-select="handleSelect"
  />
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import AutoComplete from 'primevue/autocomplete'

interface AddressResult {
  street: string
  city: string
  province: string
  postalCode: string
}

const props = withDefaults(defineProps<{
  modelValue?: string | null | undefined
  placeholder?: string | undefined
  disabled?: boolean | undefined
  size?: string | undefined
}>(), {
  placeholder: 'Street address',
  disabled: false,
})

const emit = defineEmits<{
  'update:modelValue': [value: string]
  'address-selected': [data: AddressResult]
}>()

const GEOAPIFY_KEY = import.meta.env.VITE_GEOAPIFY_KEY as string

const displayValue = ref(props.modelValue ?? '')
const suggestions = ref<string[]>([])
const resultsMap = new Map<string, AddressResult>()

// Sync when parent updates modelValue (e.g. edit mode pre-population)
watch(() => props.modelValue, (val) => {
  if ((val ?? '') !== displayValue.value) {
    displayValue.value = val ?? ''
  }
})

// Keep parent form field in sync as user types
watch(displayValue, (val) => {
  if (typeof val === 'string') {
    emit('update:modelValue', val)
  }
})

const inputClass = computed(() =>
  props.size === 'small' ? 'w-full p-inputtext-sm' : 'w-full'
)

async function fetchSuggestions(event: { query: string }) {
  const q = event.query.trim()
  if (q.length < 3) {
    suggestions.value = []
    return
  }

  if (!GEOAPIFY_KEY) {
    console.warn('[AddressAutocomplete] VITE_GEOAPIFY_KEY is not set')
    return
  }

  try {
    const url =
      `https://api.geoapify.com/v1/geocode/autocomplete` +
      `?text=${encodeURIComponent(q)}` +
      `&filter=countrycode:ca` +
      `&limit=5` +
      `&format=json` +
      `&apiKey=${GEOAPIFY_KEY}`

    const res = await fetch(url)
    if (!res.ok) {
      console.error('[AddressAutocomplete] API error', res.status, await res.text())
      suggestions.value = []
      return
    }
    const data = await res.json()

    resultsMap.clear()
    const next: string[] = []

    for (const r of data.results ?? []) {
      const houseNum   = (r.housenumber ?? '').trim()
      const streetName = (r.street ?? '').trim()
      const street     = [houseNum, streetName].filter(Boolean).join(' ')
      const city       = (r.city ?? r.county ?? '').trim()
      const province   = (r.state_code ?? '').trim()
      const postalCode = (r.postcode ?? '').trim()

      const label = [street, city, province, postalCode].filter(Boolean).join(', ')
      if (label && street) {
        next.push(label)
        resultsMap.set(label, { street, city, province, postalCode })
      }
    }

    suggestions.value = next
  } catch (err) {
    console.error('[AddressAutocomplete] fetch failed', err)
    suggestions.value = []
  }
}

function handleSelect(event: { value: string }) {
  const result = resultsMap.get(event.value)
  if (!result) return

  // Show only the street portion in the input after selection
  displayValue.value = result.street
  emit('update:modelValue', result.street)
  emit('address-selected', result)
}
</script>
