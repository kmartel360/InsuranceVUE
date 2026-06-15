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
import { ref, computed, watch } from "vue";
import AutoComplete from "primevue/autocomplete";
import { api } from "@/services/api";

interface Prediction {
  description: string;
  place_id: string;
}

interface AddressResult {
  street: string;
  city: string;
  province: string;
  postalCode: string;
}

const props = withDefaults(
  defineProps<{
    modelValue?: string | null | undefined;
    placeholder?: string | undefined;
    disabled?: boolean | undefined;
    size?: string | undefined;
  }>(),
  {
    placeholder: "Street address",
    disabled: false,
  },
);

const emit = defineEmits<{
  "update:modelValue": [value: string];
  "address-selected": [data: AddressResult];
}>();

const displayValue = ref(props.modelValue ?? "");
const suggestions = ref<Prediction[]>([]);

// Sync when parent updates modelValue (e.g. edit mode pre-population)
watch(
  () => props.modelValue,
  (val) => {
    if ((val ?? "") !== displayValue.value) {
      displayValue.value = val ?? "";
    }
  },
);

// Keep parent form field in sync as user types
watch(displayValue, (val) => {
  if (typeof val === "string") {
    emit("update:modelValue", val);
  }
});

const inputClass = computed(() => (props.size === "small" ? "w-full p-inputtext-sm" : "w-full"));

async function fetchSuggestions(event: { query: string }) {
  const q = event.query.trim();
  if (q.length < 3) {
    suggestions.value = [];
    return;
  }
  try {
    const resp = await api.get<{ success: boolean; data: Prediction[] }>("/places/autocomplete", {
      params: { input: q },
    });
    suggestions.value = resp.data.data ?? [];
  } catch {
    suggestions.value = [];
  }
}

interface AddressComponent {
  types: string[];
  long_name: string;
  short_name: string;
}

async function handleSelect(event: { value: Prediction | string }) {
  if (typeof event.value === "string" || !event.value.place_id) return;

  const prediction = event.value;
  // Show the street portion immediately while we fetch full details
  displayValue.value = prediction.description.split(",")[0];

  try {
    const resp = await api.get<{
      success: boolean;
      data: { address_components: AddressComponent[] };
    }>("/places/details", { params: { place_id: prediction.place_id } });

    const components = resp.data.data?.address_components ?? [];

    let streetNum = "";
    let route = "";
    let city = "";
    let province = "";
    let postalCode = "";

    for (const comp of components) {
      const types = comp.types;
      if (types.includes("street_number")) streetNum = comp.long_name;
      if (types.includes("route")) route = comp.short_name || comp.long_name;
      if (types.includes("locality")) city = comp.long_name;
      if (types.includes("administrative_area_level_1")) province = comp.short_name;
      if (types.includes("postal_code")) postalCode = comp.long_name;
    }

    const street = [streetNum, route].filter(Boolean).join(" ");
    displayValue.value = street;
    emit("update:modelValue", street);
    emit("address-selected", { street, city, province, postalCode });
  } catch (err) {
    console.error("[AddressAutocomplete] details fetch failed", err);
  }
}
</script>
