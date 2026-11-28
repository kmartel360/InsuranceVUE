<script setup lang="ts">
import { onActivated, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Message from "primevue/message";
import Tag from "primevue/tag";
import CoverageRewriteLibraryNav from "../components/CoverageRewriteLibraryNav.vue";
import { builderError } from "../services/coverageBuilderApi";
import { formsApi, type FormSummary } from "../services/formsApi";
const router = useRouter();
const rows = ref<FormSummary[]>([]);
const loading = ref(false);
const error = ref("");
async function load() {
  loading.value = true;
  error.value = "";
  try {
    rows.value = await formsApi.list();
  } catch (cause) {
    error.value = builderError(cause);
  } finally {
    loading.value = false;
  }
}
onMounted(load);
let firstActivation = true;
onActivated(() => {
  if (firstActivation) firstActivation = false;
  else void load();
});
</script>
<template>
  <div class="space-y-4">
    <div class="flex flex-wrap justify-between items-start gap-3">
      <div>
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Coverage Builder Rewrite</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Forms pin published pages in order. Existing builders and policy coverage are unchanged.
        </p>
      </div>
      <Button
        label="New form"
        icon="pi pi-plus"
        @click="
          router.push({ name: 'coverage-builder-rewrite-form-editor', params: { id: 'new' } })
        "
      />
    </div>
    <CoverageRewriteLibraryNav />
    <Message v-if="error" severity="error" :closable="false"
      >{{ error }} <Button label="Retry" text size="small" @click="load"
    /></Message>
    <DataTable v-else :value="rows" :loading="loading" size="small" paginator :rows="25">
      <Column header="Form"
        ><template #body="{ data }"
          ><RouterLink
            :to="{ name: 'coverage-builder-rewrite-form-editor', params: { id: data.id } }"
            class="inline-block max-w-md break-words align-bottom text-sm font-semibold text-primary hover:underline"
            >{{ data.name }}</RouterLink
          ></template
        ></Column
      >
      <Column header="Pages"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.page_count }}</span></template
        ></Column
      >
      <Column header="Specialty pages offered"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.specialty_count }}</span></template
        ></Column
      >
      <Column header="Status"
        ><template #body="{ data }"
          ><Tag
            :severity="data.has_unpublished_changes ? 'warn' : 'success'"
            :value="
              data.published_version
                ? data.has_unpublished_changes
                  ? 'Unpublished changes'
                  : 'Published'
                : 'Draft'
            " /></template
      ></Column>
      <Column header="Published version"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700">{{
            data.published_version || "—"
          }}</span></template
        ></Column
      >
      <Column header="Updated by"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.updated_by }}</span></template
        ></Column
      >
      <template #empty
        ><div class="py-8 text-center">
          <p class="text-sm text-surface-700">No forms yet.</p>
          <p class="text-sm text-surface-500">
            A form pins published pages in order. Publish at least one page, then create a form to
            group them.
          </p>
        </div></template
      >
    </DataTable>
  </div>
</template>
