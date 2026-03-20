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
import axios from 'axios'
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

// Env var preferred; hardcoded constant as fallback
const GEOAPIFY_KEY: string =
  (import.meta.env.VITE_GEOAPIFY_KEY as string | undefined) ||
  'c78e1f2b70d540ed801b063c73cc6f92'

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

  try {
    const { data } = await axios.get(
      'https://api.geoapify.com/v1/geocode/autocomplete',
      {
        params: {
          text: q,
          filter: 'countrycode:ca',
          limit: 5,
          apiKey: GEOAPIFY_KEY,
        },
      }
    )

    resultsMap.clear()
    const next: string[] = []

    // Default Geoapify response is GeoJSON: { type: "FeatureCollection", features: [...] }
    for (const feature of data.features ?? []) {
      const p = feature.properties ?? {}
      const houseNum   = (p.housenumber ?? '').trim()
      const streetName = (p.street ?? '').trim()
      const street     = [houseNum, streetName].filter(Boolean).join(' ')
      const city       = (p.city ?? p.county ?? '').trim()
      const province   = (p.state_code ?? '').trim()
      const postalCode = (p.postcode ?? '').trim()

      const label = [street, city, province, postalCode].filter(Boolean).join(', ')
      if (label && street) {
        next.push(label)
        resultsMap.set(label, { street, city, province, postalCode })
      }
    }

    suggestions.value = next
  } catch (err) {
    console.error('[AddressAutocomplete] request failed', err)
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
