<template>
  <main class="flex flex-col gap-5 p-4 md:p-5">
    <header class="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h2 class="m-0 text-xl font-semibold text-surface-900">Social Content</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Keep approved images and Facebook/Instagram drafts together.
        </p>
      </div>
      <Button label="New Post" icon="pi pi-plus" @click="openCreate" />
    </header>

    <Message v-if="pageError" severity="error" :closable="false">{{ pageError }}</Message>

    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="drafts"><i class="pi pi-file-edit mr-2" />Post Drafts</Tab>
        <Tab value="assets"><i class="pi pi-images mr-2" />Asset Library</Tab>
        <Tab value="branding"><i class="pi pi-palette mr-2" />Branding &amp; Images</Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="drafts">
          <section class="flex flex-wrap items-center justify-between gap-3 py-3">
            <p class="m-0 text-sm text-surface-500">Write once, tailor the caption, then post manually.</p>
            <Select
              v-model="statusFilter"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              aria-label="Filter post drafts by status"
              class="w-full sm:w-48"
              @change="loadDrafts"
            />
          </section>

          <Card>
            <template #content>
              <DataTable :value="drafts" data-key="id" size="small" :loading="draftsLoading" striped-rows>
                <template #empty>
                  <div class="py-10 text-center">
                    <i class="pi pi-file-edit mb-3 block text-3xl text-surface-300" />
                    <p class="m-0 text-sm font-semibold text-surface-700">No posts in this view</p>
                    <p class="m-0 mt-1 text-sm text-surface-500">Create a draft or import your Attempt 5 assets to get started.</p>
                  </div>
                </template>
                <Column header="Creative" style="width: 100px">
                  <template #body="{ data }">
                    <img
                      v-if="data.asset"
                      :src="socialAssetUrl(data.asset)"
                      :alt="data.asset.alt_text || data.asset.original_filename"
                      class="h-16 w-12 rounded border border-surface-200 object-cover"
                    />
                    <span v-else class="text-xs text-surface-400">No image</span>
                  </template>
                </Column>
                <Column field="title" header="Post">
                  <template #body="{ data }">
                    <p class="m-0 text-sm font-semibold text-surface-900">{{ data.title }}</p>
                    <p class="m-0 mt-1 line-clamp-2 text-sm text-surface-700">{{ data.caption || "No caption yet" }}</p>
                  </template>
                </Column>
                <Column header="Platforms" style="width: 155px">
                  <template #body="{ data }">
                    <div class="flex flex-wrap gap-1">
                      <Tag v-for="platform in data.platforms" :key="platform" :value="platformLabel(platform)" severity="info" />
                    </div>
                  </template>
                </Column>
                <Column field="status" header="Status" style="width: 120px">
                  <template #body="{ data }">
                    <Tag :value="statusLabel(data.status)" :severity="statusSeverity(data.status)" />
                  </template>
                </Column>
                <Column field="updated_at" header="Updated" style="width: 150px">
                  <template #body="{ data }">
                    <span class="text-sm text-surface-500">{{ formatDate(data.updated_at) }}</span>
                  </template>
                </Column>
                <Column header="" style="width: 150px">
                  <template #body="{ data }">
                    <div class="flex justify-end gap-1">
                      <Button v-if="data.status === 'ready'" icon="pi pi-check" text rounded size="small" title="Record as published" aria-label="Record as published" @click="openPublish(data)" />
                      <Button v-if="data.status !== 'published'" icon="pi pi-pencil" text rounded size="small" title="Edit draft" aria-label="Edit draft" @click="openEdit(data)" />
                      <Button v-if="data.status !== 'published'" icon="pi pi-trash" text rounded size="small" severity="danger" title="Delete draft" aria-label="Delete draft" @click="confirmDeleteDraft(data)" />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </template>
          </Card>
        </TabPanel>

        <TabPanel value="assets">
          <section class="flex flex-wrap items-center justify-between gap-3 py-3">
            <div>
              <p class="m-0 text-sm font-semibold text-surface-800">Your campaign images</p>
              <p class="m-0 mt-0.5 text-sm text-surface-500">JPEG, PNG, or WebP up to 10 MB.</p>
            </div>
            <div class="flex flex-wrap gap-2">
              <Button label="Import Attempt 5" icon="pi pi-download" severity="secondary" outlined :loading="importing" @click="importStarterPack" />
              <input ref="fileInput" class="hidden" type="file" accept="image/jpeg,image/png,image/webp" @change="onFileSelected" />
              <Button label="Upload Image" icon="pi pi-upload" :loading="uploading" @click="fileInput?.click()" />
            </div>
          </section>
          <Message v-if="assetError" severity="error" :closable="false">{{ assetError }}</Message>
              <label for="social-asset-alt" class="mb-1 mt-3 block text-xs font-semibold uppercase tracking-wider text-surface-500">Image description <span class="font-normal normal-case text-surface-400">(optional)</span></label>
              <InputText id="social-asset-alt" v-model="uploadAltText" class="w-full max-w-xl" maxlength="500" placeholder="Briefly describe the image" />
          <Card>
            <template #content>
              <DataTable :value="assets" data-key="id" size="small" :loading="assetsLoading" striped-rows>
                <template #empty>
                  <div class="py-10 text-center">
                    <i class="pi pi-images mb-3 block text-3xl text-surface-300" />
                    <p class="m-0 text-sm font-semibold text-surface-700">Your asset library is empty</p>
                    <p class="m-0 mt-1 text-sm text-surface-500">Import the approved Attempt 5 set or upload an image.</p>
                  </div>
                </template>
                <Column header="Preview" style="width: 110px">
                  <template #body="{ data }">
                    <button
                      type="button"
                      class="block cursor-zoom-in rounded border-0 bg-transparent p-0"
                      :aria-label="`Expand ${data.original_filename}`"
                      title="Expand preview"
                      @click="openAssetPreview(data)"
                    >
                      <img
                        :src="socialAssetUrl(data)"
                        :alt="data.alt_text || data.original_filename"
                        class="h-28 w-20 rounded border border-surface-200 object-contain"
                      />
                    </button>
                  </template>
                </Column>
                <Column field="original_filename" header="Asset">
                  <template #body="{ data }">
                    <p class="m-0 text-sm font-semibold text-surface-900">{{ data.original_filename }}</p>
                    <p class="m-0 mt-1 text-xs text-surface-500">{{ data.width }} × {{ data.height }} · {{ formatBytes(data.size_bytes) }}</p>
                  </template>
                </Column>
                <Column field="alt_text" header="Description">
                  <template #body="{ data }"><span class="text-sm text-surface-700">{{ data.alt_text || "—" }}</span></template>
                </Column>
                <Column field="created_at" header="Added" style="width: 150px">
                  <template #body="{ data }"><span class="text-sm text-surface-500">{{ formatDate(data.created_at) }}</span></template>
                </Column>
                <Column header="" style="width: 80px">
                  <template #body="{ data }">
                    <Button icon="pi pi-trash" text rounded size="small" severity="danger" title="Remove asset" aria-label="Remove asset" @click="confirmDeleteAsset(data)" />
                  </template>
                </Column>
              </DataTable>
            </template>
          </Card>
        </TabPanel>
        <TabPanel value="branding">
          <SocialCreativeStudio :assets="assets" @saved="loadAssets" />
        </TabPanel>
      </TabPanels>
    </Tabs>

    <Dialog
      v-model:visible="assetPreviewVisible"
      :header="previewAsset?.original_filename ?? 'Asset Preview'"
      :style="{ width: 'min(96vw, 960px)' }"
      modal
    >
      <div v-if="previewAsset" class="flex flex-col gap-3">
        <div class="flex max-h-[78vh] items-center justify-center rounded bg-surface-50 p-2">
          <img
            :src="socialAssetUrl(previewAsset)"
            :alt="previewAsset.alt_text || previewAsset.original_filename"
            class="social-content-asset-expanded max-h-[72vh] max-w-full object-contain"
          />
        </div>
        <div class="flex flex-wrap gap-x-5 gap-y-1 text-sm text-surface-700">
          <span>{{ previewAsset.width }} × {{ previewAsset.height }} px</span>
          <span>{{ formatBytes(previewAsset.size_bytes) }}</span>
          <span>{{ previewAsset.alt_text || "No image description" }}</span>
        </div>
      </div>
    </Dialog>

    <Dialog v-model:visible="editorVisible" :header="editingId ? 'Edit Post Draft' : 'New Post Draft'" :style="{ width: 'min(96vw, 760px)' }" modal>
      <div class="mb-4">
        <Button
          :label="copilotBriefOpen ? 'Close Copilot brief' : 'Draft with Copilot'"
          :icon="copilotBriefOpen ? 'pi pi-times' : 'pi pi-sparkles'"
          severity="secondary"
          outlined
          :disabled="Boolean(editingId)"
          @click="copilotBriefOpen = !copilotBriefOpen"
        />
        <div v-if="copilotBriefOpen" class="mt-3 rounded border border-surface-200 bg-surface-50 p-3">
          <div class="grid gap-3 md:grid-cols-2">
            <div class="md:col-span-2">
              <label for="copilot-campaign-brief" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Campaign brief</label>
              <Textarea
                id="copilot-campaign-brief"
                v-model="copilotBrief"
                class="w-full"
                rows="3"
                maxlength="500"
                placeholder="What should this post encourage people to consider?"
              />
              <p class="m-0 mt-1 text-xs text-surface-500">Do not include customer names or private account details.</p>
            </div>
            <div>
              <label for="copilot-campaign-audience" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Audience</label>
              <Select
                id="copilot-campaign-audience"
                v-model="copilotAudience"
                :options="copilotAudienceOptions"
                option-label="label"
                option-value="value"
                class="w-full"
              />
            </div>
            <div>
              <label for="copilot-campaign-tone" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Tone</label>
              <Select
                id="copilot-campaign-tone"
                v-model="copilotTone"
                :options="copilotToneOptions"
                option-label="label"
                option-value="value"
                class="w-full"
              />
            </div>
          </div>
          <Message v-if="copilotError" class="mt-3" severity="error" :closable="false">{{ copilotError }}</Message>
          <div class="mt-3 flex justify-end">
            <Button
              label="Generate Draft"
              icon="pi pi-sparkles"
              :loading="copilotGenerating"
              :disabled="copilotBrief.trim().length < 4 || form.platforms.length === 0"
              @click="generateWithCopilot"
            />
          </div>
        </div>
      </div>
      <div class="grid gap-5 pt-2 md:grid-cols-[minmax(0,1fr)_220px]">
        <div class="flex flex-col gap-4">
          <div>
            <label for="social-post-title" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Internal title</label>
            <InputText id="social-post-title" v-model="form.title" class="w-full" maxlength="180" placeholder="e.g. Roofing operations review" />
          </div>
          <div>
            <label for="social-post-caption" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Caption</label>
            <Textarea id="social-post-caption" v-model="form.caption" class="w-full" rows="7" maxlength="5000" auto-resize />
            <div class="mt-1 flex justify-end"><span class="text-xs text-surface-500">{{ form.caption.length }} / 5000</span></div>
          </div>
          <fieldset class="m-0 border-0 p-0">
            <legend class="mb-2 text-xs font-semibold uppercase tracking-wider text-surface-500">Platforms</legend>
            <div class="flex flex-wrap gap-x-5 gap-y-2">
              <label class="flex items-center gap-2 text-sm text-surface-700"><Checkbox v-model="form.platforms" input-id="platform-facebook" value="facebook" />Facebook</label>
              <label class="flex items-center gap-2 text-sm text-surface-700"><Checkbox v-model="form.platforms" input-id="platform-instagram" value="instagram" />Instagram</label>
            </div>
          </fieldset>
          <div>
            <label for="social-post-asset" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Image</label>
            <Select id="social-post-asset" v-model="form.asset_id" :options="assets" option-label="original_filename" option-value="id" class="w-full" placeholder="Choose from Asset Library" show-clear />
            <Button class="mt-2" label="Open Asset Library" icon="pi pi-images" severity="secondary" text size="small" @click="editorVisible = false; activeTab = 'assets'" />
          </div>
          <div>
            <label for="social-post-status" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Workflow</label>
            <Select id="social-post-status" v-model="form.status" :options="workflowOptions" option-label="label" option-value="value" class="w-full" />
          </div>
        </div>
        <aside class="hidden md:block">
          <p class="mb-2 mt-0 text-xs font-semibold uppercase tracking-wider text-surface-500">Preview</p>
          <img v-if="selectedAsset" :src="socialAssetUrl(selectedAsset)" :alt="selectedAsset.alt_text || selectedAsset.original_filename" class="aspect-[4/5] w-full rounded border border-surface-200 object-cover" />
          <div v-else class="flex aspect-[4/5] items-center justify-center rounded border border-dashed border-surface-300 bg-surface-50 p-4 text-center text-sm text-surface-400">Choose an image to preview the post.</div>
        </aside>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="editorVisible = false" />
        <Button :label="editingId ? 'Save Changes' : 'Save Draft'" icon="pi pi-check" :loading="saving" :disabled="!form.title.trim() || form.platforms.length === 0" @click="saveDraft" />
      </template>
    </Dialog>

    <Dialog v-model:visible="publishVisible" header="Record Manual Publishing" :style="{ width: 'min(96vw, 520px)' }" modal>
      <div class="flex flex-col gap-4 pt-2">
        <Message severity="info" :closable="false">This records a post you published manually. InsureManager does not publish to Facebook or Instagram.</Message>
        <div>
          <label for="published-url" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Published post link (optional)</label>
          <InputText id="published-url" v-model="publishedUrl" class="w-full" placeholder="https://..." />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="publishVisible = false" />
        <Button label="Record Published" icon="pi pi-check" :loading="saving" @click="recordPublished" />
      </template>
    </Dialog>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import SocialCreativeStudio from "./SocialCreativeStudio.vue";
import { socialContentApi, socialAssetUrl, type SocialContentAsset, type SocialPostDraft, type SocialPostStatus, type SocialPlatform } from "@/services/socialContentApi";

const toast = useToast();
const confirm = useConfirm();
const activeTab = ref("drafts");
const statusFilter = ref<SocialPostStatus | "all">("all");
const drafts = ref<SocialPostDraft[]>([]);
const assets = ref<SocialContentAsset[]>([]);
const draftsLoading = ref(false);
const assetsLoading = ref(false);
const importing = ref(false);
const uploading = ref(false);
const saving = ref(false);
const pageError = ref("");
const assetError = ref("");
const fileInput = ref<HTMLInputElement | null>(null);
const uploadAltText = ref("");
const assetPreviewVisible = ref(false);
const previewAsset = ref<SocialContentAsset | null>(null);
const editorVisible = ref(false);
const publishVisible = ref(false);
const editingId = ref<number | null>(null);
const publishingDraft = ref<SocialPostDraft | null>(null);
const publishedUrl = ref("");

const statusOptions = [
  { label: "All posts", value: "all" },
  { label: "Draft", value: "draft" },
  { label: "Ready to post", value: "ready" },
  { label: "Published", value: "published" },
];
const workflowOptions = [
  { label: "Draft", value: "draft" },
  { label: "Ready to post", value: "ready" },
];
const form = reactive<{ title: string; caption: string; platforms: SocialPlatform[]; asset_id: number | null; status: "draft" | "ready" }>({
  title: "", caption: "", platforms: ["facebook"], asset_id: null, status: "draft",
});
const copilotBriefOpen = ref(false);
const copilotBrief = ref("");
const copilotAudience = ref<"home" | "auto" | "commercial" | "general">("home");
const copilotTone = ref<"professional" | "friendly" | "educational">("professional");
const copilotGenerating = ref(false);
const copilotError = ref("");
const copilotAudienceOptions = [
  { label: "Home insurance", value: "home" },
  { label: "Auto insurance", value: "auto" },
  { label: "Commercial insurance", value: "commercial" },
  { label: "General", value: "general" },
];
const copilotToneOptions = [
  { label: "Professional", value: "professional" },
  { label: "Friendly", value: "friendly" },
  { label: "Educational", value: "educational" },
];
const selectedAsset = computed(() => assets.value.find((asset) => asset.id === form.asset_id) ?? null);

function apiMessage(error: unknown, fallback: string): string {
  const response = error as { response?: { data?: { error?: string; message?: string } } };
  return response.response?.data?.message ?? response.response?.data?.error ?? fallback;
}
function platformLabel(platform: SocialPlatform): string { return platform === "facebook" ? "Facebook" : "Instagram"; }
function statusLabel(status: SocialPostStatus): string { return ({ draft: "Draft", ready: "Ready to post", published: "Published" })[status]; }
function statusSeverity(status: SocialPostStatus) { return ({ draft: "secondary", ready: "info", published: "success" })[status]; }
function formatDate(value: string | null) { return value ? new Date(value).toLocaleDateString() : "—"; }
function formatBytes(bytes: number) { return bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`; }
function openAssetPreview(asset: SocialContentAsset) {
  previewAsset.value = asset;
  assetPreviewVisible.value = true;
}

async function loadDrafts() {
  draftsLoading.value = true;
  pageError.value = "";
  try { drafts.value = (await socialContentApi.listDrafts(statusFilter.value === "all" ? undefined : statusFilter.value)).data; }
  catch (error) { pageError.value = apiMessage(error, "Could not load post drafts."); }
  finally { draftsLoading.value = false; }
}
async function loadAssets() {
  assetsLoading.value = true;
  assetError.value = "";
  try { assets.value = (await socialContentApi.listAssets()).data; }
  catch (error) { assetError.value = apiMessage(error, "Could not load the asset library."); }
  finally { assetsLoading.value = false; }
}
function resetForm() {
  editingId.value = null;
  Object.assign(form, { title: "", caption: "", platforms: ["facebook"], asset_id: null, status: "draft" });
}
function openCreate() { resetForm(); editorVisible.value = true; }
async function generateWithCopilot() {
  copilotGenerating.value = true;
  copilotError.value = "";
  try {
    const generated = await socialContentApi.generateCampaignCopy({
      brief: copilotBrief.value.trim(),
      audience: copilotAudience.value,
      platforms: [...form.platforms],
      tone: copilotTone.value,
    });
    form.title = generated.title;
    form.caption = generated.caption;
    copilotBriefOpen.value = false;
    toast.add({ severity: "success", summary: "Draft generated", detail: "Review the copy before saving.", life: 3500 });
  } catch (error) {
    copilotError.value = apiMessage(error, "Could not generate copy. Check your Copilot connection and try again.");
  } finally {
    copilotGenerating.value = false;
  }
}
function openEdit(draft: SocialPostDraft) {
  editingId.value = draft.id;
  Object.assign(form, { title: draft.title, caption: draft.caption, platforms: [...draft.platforms], asset_id: draft.asset?.id ?? null, status: draft.status === "published" ? "draft" : draft.status });
  editorVisible.value = true;
}
async function saveDraft() {
  saving.value = true;
  pageError.value = "";
  try {
    const payload = { title: form.title.trim(), caption: form.caption, platforms: form.platforms, asset_id: form.asset_id, status: form.status };
    if (editingId.value) await socialContentApi.updateDraft(editingId.value, payload);
    else await socialContentApi.createDraft(payload);
    editorVisible.value = false;
    toast.add({ severity: "success", summary: "Post draft saved", life: 3000 });
    await loadDrafts();
  } catch (error) { pageError.value = apiMessage(error, "Could not save this post draft."); }
  finally { saving.value = false; }
}
function confirmDeleteDraft(draft: SocialPostDraft) {
  confirm.require({ message: `Delete “${draft.title}”?`, header: "Delete Post Draft", icon: "pi pi-exclamation-triangle", acceptLabel: "Delete", rejectLabel: "Cancel", acceptClass: "p-button-danger", accept: async () => {
    try { await socialContentApi.deleteDraft(draft.id); await loadDrafts(); toast.add({ severity: "success", summary: "Draft deleted", life: 2500 }); }
    catch (error) { pageError.value = apiMessage(error, "Could not delete the draft."); }
  } });
}
function confirmDeleteAsset(asset: SocialContentAsset) {
  confirm.require({ message: `Remove “${asset.original_filename}”? Drafts using it will keep their captions but lose the image.`, header: "Remove Asset", icon: "pi pi-exclamation-triangle", acceptLabel: "Remove", rejectLabel: "Cancel", acceptClass: "p-button-danger", accept: async () => {
    try { await socialContentApi.deleteAsset(asset.id); await Promise.all([loadAssets(), loadDrafts()]); toast.add({ severity: "success", summary: "Asset removed", life: 2500 }); }
    catch (error) { assetError.value = apiMessage(error, "Could not remove the image."); }
  } });
}
function openPublish(draft: SocialPostDraft) { publishingDraft.value = draft; publishedUrl.value = ""; publishVisible.value = true; }
async function recordPublished() {
  if (!publishingDraft.value) return;
  saving.value = true;
  try { await socialContentApi.markPublished(publishingDraft.value.id, publishedUrl.value.trim() || null); publishVisible.value = false; toast.add({ severity: "success", summary: "Publishing recorded", life: 3000 }); await loadDrafts(); }
  catch (error) { pageError.value = apiMessage(error, "Could not record this post."); }
  finally { saving.value = false; }
}
async function importStarterPack() {
  importing.value = true;
  assetError.value = "";
  try { const result = await socialContentApi.importStarterPack(); await loadAssets(); toast.add({ severity: "success", summary: "Attempt 5 assets imported", detail: `${result.imported} added, ${result.skipped} already present.`, life: 4000 }); }
  catch (error) { assetError.value = apiMessage(error, "Could not import the Attempt 5 assets."); }
  finally { importing.value = false; }
}
async function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  uploading.value = true;
  assetError.value = "";
  try { await socialContentApi.uploadAsset(file, uploadAltText.value); uploadAltText.value = ""; await loadAssets(); toast.add({ severity: "success", summary: "Image uploaded", life: 2500 }); }
  catch (error) { assetError.value = apiMessage(error, "Could not upload this image."); }
  finally { uploading.value = false; }
}

onMounted(() => { void Promise.all([loadDrafts(), loadAssets()]); });
</script>
