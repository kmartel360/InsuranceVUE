<template>
  <AutoComplete
    v-model="displayValue"
    :suggestions="suggestions"
    option-label="description"
    :delay="300"
    class="w-full"
    :input-class="inputClass"
    :placeholder="placeholder"
    :disabled="disabled"
    @complete="fetchSuggestions"
    @item-select="handleSelect"
  />
</template>

<script setup lang="ts">
/// <reference types="@types/google.maps" />
import { ref, computed, watch, onMounted } from 'vue'
import AutoComplete from 'primevue/autocomplete'
import { Loader } from '@googlemaps/js-api-loader'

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

// Prefer runtime config (set via docker-entrypoint.sh) so the key can be
// injected at deploy time without rebuilding the image. Falls back to the
// build-time Vite env var for local dev.
const GOOGLE_MAPS_KEY: string =
  (window as Record<string, any>).APP_CONFIG?.GOOGLE_MAPS_KEY ||
  import.meta.env.VITE_GOOGLE_MAPS_KEY ||
  ''

const displayValue = ref(props.modelValue ?? '')
const suggestions = ref<any[]>([]) // Store full prediction objects
const mapsLoaded = ref(false)

let autocompleteService: google.maps.places.AutocompleteService | null = null
let placesService: google.maps.places.PlacesService | null = null

onMounted(async () => {
  if (!GOOGLE_MAPS_KEY) {
    console.error('[AddressAutocomplete] Missing VITE_GOOGLE_MAPS_KEY')
    return
  }
  
  try {
    const loader = new Loader({
      apiKey: GOOGLE_MAPS_KEY,
      version: 'weekly',
      libraries: ['places']
    })
    
    await loader.load()
    autocompleteService = new google.maps.places.AutocompleteService()
    
    // PlacesService needs a dummy element to initialize
    const dummyElement = document.createElement('div')
    placesService = new google.maps.places.PlacesService(dummyElement)
    
    mapsLoaded.value = true
  } catch (err) {
    console.error('[AddressAutocomplete] Failed to load Google Maps script', err)
  }
})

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
  if (q.length < 3 || !autocompleteService) {
    suggestions.value = []
    return
  }

  try {
    const request: google.maps.places.AutocompletionRequest = {
      input: q,
      componentRestrictions: { country: 'ca' },
      types: ['address']
    }
    
    const response = await autocompleteService.getPlacePredictions(request)
    // We return the raw predictions to AutoComplete so we can extract the place_id later
    suggestions.value = response.predictions || []
  } catch (err) {
    console.error('[AddressAutocomplete] fetch failed', err)
    suggestions.value = []
  }
}

function handleSelect(event: { value: google.maps.places.AutocompletePrediction | string }) {
  if (!placesService || typeof event.value === 'string' || !event.value.place_id) return
  
  const placeId = event.value.place_id
  
  // Set immediate text to description while fetching details
  displayValue.value = event.value.structured_formatting.main_text
  
  placesService.getDetails(
    {
      placeId,
      fields: ['address_components', 'name']
    },
    (place, status) => {
      if (status !== google.maps.places.PlacesServiceStatus.OK || !place?.address_components) return
      
      let streetNum = ''
      let route = ''
      let city = ''
      let province = ''
      let postalCode = ''
      
      place.address_components.forEach(comp => {
        const types = comp.types
        if (types.includes('street_number')) streetNum = comp.long_name
        if (types.includes('route')) route = comp.short_name || comp.long_name
        if (types.includes('locality')) city = comp.long_name
        if (types.includes('administrative_area_level_1')) province = comp.short_name
        if (types.includes('postal_code')) postalCode = comp.long_name
      })
      
      const street = [streetNum, route].filter(Boolean).join(' ')
      
      // Update display value to exactly the street portion
      displayValue.value = street
      emit('update:modelValue', street)
      emit('address-selected', { street, city, province, postalCode })
    }
  )
}
</script>
