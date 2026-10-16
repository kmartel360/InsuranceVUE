<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { commappSignoffsApi, type CommAppSignOff } from "@/services/commappSignoffsApi";

const props = defineProps<{ modelValue: number[] }>();
const emit = defineEmits<{ "update:modelValue": [ids: number[]] }>();

const allSignoffs = ref<CommAppSignOff[]>([]);
const categories = ref<string[]>([]);
const loading = ref(false);
const searchQuery = ref("");
const selectedCategory = ref<string | null>(null);

const filtered = computed(() => {
  let list = allSignoffs.value;
  if (selectedCategory.value) list = list.filter((s) => s.category === selectedCategory.value);
  if (searchQuery.value.trim()) {
    const q = searchQuery.value.toLowerCase();
    list = list.filter(
      (s) => s.name.toLowerCase().includes(q) || s.description?.toLowerCase().includes(q),
    );
  }
  return list;
});

const selectedSet = computed(() => new Set(props.modelValue));

const selectedNames = computed(() =>
  props.modelValue.map((id) => allSignoffs.value.find((s) => s.id === id)?.name ?? `#${id}`),
);

function toggle(id: number) {
  const current = new Set(props.modelValue);
  if (current.has(id)) {
    current.delete(id);
  } else {
    current.add(id);
  }
  const newIds = [...current];
  console.log("[CommAppSignoffPicker] emitting selected_signoffs:", newIds);
  emit("update:modelValue", newIds);
}

async function load() {
  loading.value = true;
  try {
    const result = await commappSignoffsApi.list();
    allSignoffs.value = result.data;
    categories.value = result.categories;
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="space-y-4">
    <!-- Selection summary -->
    <div class="rounded-lg border border-surface-200 bg-surface-50 p-3 min-h-[52px]">
      <div v-if="!modelValue.length" class="text-sm text-surface-400">
        No sign-offs selected — continue if none apply.
      </div>
      <div v-else class="flex flex-wrap gap-2">
        <Tag
          v-for="name in selectedNames"
          :key="name"
          :value="name"
          severity="info"
          class="text-xs"
        />
      </div>
    </div>

    <!-- Filters -->
    <div class="flex gap-3">
      <InputText
        v-model="searchQuery"
        placeholder="Search sign-offs…"
        class="flex-1"
        size="small"
      />
      <Select
        v-model="selectedCategory"
        :options="[
          { label: 'All Categories', value: null },
          ...categories.map((c) => ({ label: c, value: c })),
        ]"
        option-label="label"
        option-value="value"
        placeholder="All Categories"
        class="w-52"
        size="small"
      />
    </div>

    <!-- List -->
    <div v-if="loading" class="flex justify-center py-8">
      <i class="pi pi-spin pi-spinner text-xl text-surface-400" />
    </div>

    <div v-else-if="!filtered.length" class="text-center py-8 text-surface-400 text-sm">
      <i class="pi pi-search text-2xl block mb-2 opacity-40" />
      No sign-offs found.
    </div>

    <DataTable v-else :value="filtered" size="small" striped-rows>
      <Column style="width: 44px">
        <template #body="{ data: s }">
          <Checkbox
            :model-value="selectedSet.has(s.id)"
            :binary="true"
            @update:model-value="toggle(s.id)"
          />
        </template>
      </Column>
      <Column header="Name" style="min-width: 220px">
        <template #body="{ data: s }">
          <span
            class="text-sm font-semibold cursor-pointer"
            :class="selectedSet.has(s.id) ? 'text-primary' : 'text-surface-900'"
            @click="toggle(s.id)"
            >{{ s.name }}</span
          >
          <p v-if="s.description" class="text-xs text-surface-500 m-0 mt-0.5">
            {{ s.description }}
          </p>
        </template>
      </Column>
      <Column header="Category" style="width: 200px">
        <template #body="{ data: s }">
          <Tag :value="s.category" severity="secondary" class="text-xs" />
        </template>
      </Column>
    </DataTable>
  </div>
</template>
