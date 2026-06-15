<template>
  <div class="p-6 max-w-4xl">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text severity="secondary" @click="router.back()" />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">
          <i v-if="schema?.icon" :class="['pi', schema.icon, 'text-xl mr-2 text-primary']" />
          {{ schema?.name ?? "Coverage" }}
        </h2>
        <p v-if="policy" class="text-sm text-surface-500 m-0 mt-0.5">
          Policy {{ policy.policy_number }}
          <template v-if="policy.insurance_company_name">
            <span class="mx-1">·</span>{{ policy.insurance_company_name }}
          </template>
        </p>
      </div>
    </div>

    <!-- Schema not found -->
    <Message v-if="!loading && !schema" severity="warn">
      No active coverage schema found for "{{ schemaSlug }}".
    </Message>

    <!-- Form -->
    <DynamicCoverageForm
      v-else
      :policy-id="policyId"
      :schema-slug="schemaSlug"
      show-insurer
      @saved="onSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import { listCoverageSchemas } from "@/services/coverageSchemaApi";
import type { CoverageSchemaRecord } from "@/services/coverageSchemaApi";
import DynamicCoverageForm from "@/components/coverage/DynamicCoverageForm.vue";

interface PolicySummary {
  policy_number: string;
  insurance_company_name?: string | null;
}

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = computed(() => Number(route.params.policyId));
const schemaSlug = computed(() => String(route.params.slug));

const policy = ref<PolicySummary | null>(null);
const schema = ref<CoverageSchemaRecord | null>(null);
const loading = ref(true);

async function loadMeta() {
  loading.value = true;
  try {
    const [policyRes, schemas] = await Promise.all([
      api.get(`/policies/${policyId.value}`),
      listCoverageSchemas(true),
    ]);
    policy.value = policyRes.data;
    schema.value = schemas.find((s) => s.slug === schemaSlug.value) ?? null;
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to load page", life: 5000 });
  } finally {
    loading.value = false;
  }
}

onMounted(loadMeta);
watch([policyId, schemaSlug], loadMeta);

function onSaved(_formData: Record<string, unknown>) {
  // Could navigate back or show a follow-up action — currently a no-op
}
</script>
