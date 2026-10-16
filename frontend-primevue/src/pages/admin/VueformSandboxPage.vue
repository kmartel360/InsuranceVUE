<template>
  <div class="max-w-3xl mx-auto flex flex-col gap-6">
    <div>
      <h2 class="text-2xl font-bold text-surface-900 m-0">Vueform Sandbox</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Test Vueform schema-driven form capabilities
      </p>
    </div>

    <!-- Live schema editor -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="bg-white border border-surface-200 rounded-xl p-4 flex flex-col gap-2">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Schema JSON
        </p>
        <textarea
          v-model="schemaJson"
          class="w-full font-mono text-xs border border-surface-200 rounded-lg p-3 resize-none focus:outline-none focus:ring-2 focus:ring-primary-300"
          rows="20"
          spellcheck="false"
        />
        <p v-if="schemaError" class="text-xs text-red-600 m-0">{{ schemaError }}</p>
      </div>

      <div class="bg-white border border-surface-200 rounded-xl p-4 flex flex-col gap-3">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Live Preview
        </p>
        <Vueform v-if="parsedSchema" :schema="parsedSchema" v-model="formValue" />
      </div>
    </div>

    <!-- Output -->
    <div class="bg-surface-50 border border-surface-200 rounded-xl p-4">
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0 mb-2">
        Form Data
      </p>
      <pre class="text-xs text-surface-700 m-0 overflow-auto max-h-48">{{
        JSON.stringify(formValue, null, 2)
      }}</pre>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";

const defaultSchema = {
  name: {
    type: "text",
    label: "Full Name",
    placeholder: "Enter your name",
    rules: ["required"],
  },
  email: {
    type: "text",
    inputType: "email",
    label: "Email",
    placeholder: "you@example.com",
    rules: ["required", "email"],
  },
  phone: {
    type: "text",
    inputType: "tel",
    label: "Phone",
    placeholder: "(555) 555-5555",
  },
  business_type: {
    type: "select",
    label: "Business Type",
    items: ["Sole Proprietor", "Partnership", "Corporation", "Non-Profit"],
  },
  notes: {
    type: "textarea",
    label: "Notes",
    rows: 3,
  },
};

const schemaJson = ref(JSON.stringify(defaultSchema, null, 2));
const formValue = ref({});

const schemaError = ref("");
const parsedSchema = computed(() => {
  try {
    const parsed = JSON.parse(schemaJson.value);
    schemaError.value = "";
    return parsed;
  } catch (e: any) {
    schemaError.value = e.message;
    return null;
  }
});
</script>
