<script setup lang="ts">
import type { RewriteContractSnapshot } from "@/services/policyRewriteApi";
import RewriteSnapshotFields from "./RewriteSnapshotFields.vue";

defineProps<{
  differences: {
    key: string;
    label: string;
    before: Record<string, unknown>;
    after: Record<string, unknown>;
  }[];
  before?: RewriteContractSnapshot<unknown> | undefined;
  after?: RewriteContractSnapshot<unknown> | undefined;
}>();
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function vehicleNames(snapshot: RewriteContractSnapshot<unknown> | undefined) {
  const contract = snapshot?.contract_data;
  if (!isRecord(contract) || !Array.isArray(contract.vehicles)) return {};
  return Object.fromEntries(
    contract.vehicles.flatMap((vehicle) => {
      if (!isRecord(vehicle) || typeof vehicle.vehicle_key !== "string") return [];
      return [
        [
          vehicle.vehicle_key,
          [vehicle.year, vehicle.make, vehicle.model].filter(Boolean).join(" ") || "Vehicle",
        ],
      ];
    }),
  );
}
</script>

<template>
  <div class="space-y-4">
    <section
      v-for="difference in differences"
      :key="difference.key"
      class="space-y-2"
      :aria-label="`${difference.label} changes`"
    >
      <h4 class="m-0 text-sm font-semibold text-surface-900 capitalize">{{ difference.label }}</h4>
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section
          class="min-w-0 overflow-auto rounded-md border border-surface-200 bg-surface-0 p-3"
        >
          <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">Before</h5>
          <RewriteSnapshotFields
            :value="difference.before"
            compact
            missing-value="-"
            :vehicle-names="vehicleNames(before)"
          />
        </section>
        <section
          class="min-w-0 overflow-auto rounded-md border border-surface-200 bg-surface-0 p-3"
        >
          <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">After</h5>
          <RewriteSnapshotFields
            :value="difference.after"
            compact
            missing-value="-"
            :vehicle-names="vehicleNames(after)"
          />
        </section>
      </div>
    </section>
    <p v-if="!differences.length" class="m-0 text-sm text-surface-500">
      No saved contract differences. Edit and save the draft before issuing.
    </p>
  </div>
</template>
