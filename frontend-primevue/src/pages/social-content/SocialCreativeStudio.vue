<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import SelectButton from "primevue/selectbutton";
import Skeleton from "primevue/skeleton";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import { socialContentApi, socialAssetUrl, type SocialBrandProfile, type SocialContentAsset, type GeneratedSocialImage } from "@/services/socialContentApi";

const props = defineProps<{ assets: SocialContentAsset[] }>();
const emit = defineEmits<{ saved: [] }>();
const toast = useToast();
const branding = reactive<SocialBrandProfile>({
  business_name: "", broker_name: "", tagline: "", email: "", phone: "", website: "",
  primary_color: "#152638", secondary_color: "#009ddc", guidelines: "", logo_asset_id: null,
});
const loading = ref(true);
const saving = ref(false);
const generating = ref(false);
const savingImage = ref(false);
const brandingError = ref("");
const imageError = ref("");
const prompt = ref("");
const imageFormat = ref<"square" | "portrait">("portrait");
const applyBranding = ref(true);
const generated = ref<GeneratedSocialImage | null>(null);
const imageSaved = ref(false);
const altText = ref("");
const savedSnapshot = ref("");
const isDirty = computed(() => JSON.stringify(branding) !== savedSnapshot.value);
const previewUrl = computed(() => generated.value ? `data:image/png;base64,${generated.value.image_base64}` : "");
const logo = computed(() => props.assets.find((asset) => asset.id === branding.logo_asset_id));
const formats = [{ label: "Square", value: "square" }, { label: "Portrait", value: "portrait" }];
const textFields = [
  { key: "business_name", label: "Business name", max: 120 },
  { key: "broker_name", label: "Broker name", max: 120 },
  { key: "tagline", label: "Tagline", max: 180 },
  { key: "phone", label: "Phone", max: 50 },
  { key: "email", label: "Email", max: 254 },
  { key: "website", label: "Website", max: 255 },
] as const;

function errorMessage(error: unknown, fallback: string) {
  const data = (error as { response?: { data?: { error?: string; message?: string; details?: unknown } } }).response?.data;
  return data?.details ? `${data.error}: ${JSON.stringify(data.details)}` : data?.message || data?.error || fallback;
}

async function load() {
  loading.value = true;
  brandingError.value = "";
  try {
    Object.assign(branding, await socialContentApi.getBranding());
    savedSnapshot.value = JSON.stringify(branding);
  } catch (error) {
    brandingError.value = errorMessage(error, "Could not load your branding.");
  } finally {
    loading.value = false;
  }
}

async function saveBranding() {
  saving.value = true;
  brandingError.value = "";
  try {
    Object.assign(branding, await socialContentApi.saveBranding({ ...branding }));
    savedSnapshot.value = JSON.stringify(branding);
    toast.add({ severity: "success", summary: "Branding saved", life: 3000 });
  } catch (error) {
    brandingError.value = errorMessage(error, "Could not save your branding.");
  } finally {
    saving.value = false;
  }
}

async function generate() {
  generating.value = true;
  imageError.value = "";
  try {
    generated.value = await socialContentApi.generateImage({
      prompt: prompt.value.trim(), format: imageFormat.value, apply_branding: applyBranding.value,
    });
    imageSaved.value = false;
  } catch (error) {
    imageError.value = errorMessage(error, "Could not generate an image.");
  } finally {
    generating.value = false;
  }
}

async function saveImage() {
  if (!generated.value) return;
  savingImage.value = true;
  imageError.value = "";
  try {
    const bytes = Uint8Array.from(atob(generated.value.image_base64), (character) => character.charCodeAt(0));
    await socialContentApi.uploadAsset(new File([bytes], `campaign-${Date.now()}.png`, { type: "image/png" }), altText.value);
    imageSaved.value = true;
    emit("saved");
    toast.add({ severity: "success", summary: "Image saved to Asset Library", life: 3000 });
  } catch (error) {
    imageError.value = errorMessage(error, "Could not save the image.");
  } finally {
    savingImage.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="flex flex-col gap-8 pt-5">
    <section class="border-b border-surface-200 pb-6">
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 class="m-0 text-base font-semibold text-surface-900">Brand Identity</h3>
        <Button label="Save Branding" icon="pi pi-save" :loading="saving" :disabled="loading || generating || savingImage" @click="saveBranding" />
      </div>
      <Message v-if="brandingError" severity="error" :closable="false" class="mb-4">{{ brandingError }}</Message>
      <Skeleton v-if="loading" height="16rem" />
      <div v-else class="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <div v-for="field in textFields" :key="field.key" class="min-w-0">
          <label :for="`brand-${field.key}`" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">{{ field.label }}</label>
          <InputText :id="`brand-${field.key}`" v-model="branding[field.key]" :maxlength="field.max" class="w-full" />
        </div>
        <div>
          <label for="brand-primary" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Primary Color</label>
          <input id="brand-primary" v-model="branding.primary_color" type="color" class="h-10 w-16 cursor-pointer rounded border border-surface-200" />
          <span class="ml-2 text-sm text-surface-700">{{ branding.primary_color }}</span>
        </div>
        <div>
          <label for="brand-secondary" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Accent Color</label>
          <input id="brand-secondary" v-model="branding.secondary_color" type="color" class="h-10 w-16 cursor-pointer rounded border border-surface-200" />
          <span class="ml-2 text-sm text-surface-700">{{ branding.secondary_color }}</span>
        </div>
        <div class="min-w-0">
          <label for="brand-logo" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Approved Logo</label>
          <Select input-id="brand-logo" v-model="branding.logo_asset_id" :options="assets" option-label="original_filename" option-value="id" show-clear placeholder="Select from Asset Library" class="w-full" />
          <img v-if="logo" :src="socialAssetUrl(logo)" :alt="logo.alt_text || logo.original_filename" class="mt-2 h-16 max-w-full object-contain" />
        </div>
        <div class="md:col-span-2 lg:col-span-3">
          <label for="brand-guidelines" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Visual Guidelines</label>
          <Textarea id="brand-guidelines" v-model="branding.guidelines" :maxlength="1500" rows="3" class="w-full" placeholder="Photography style, subjects, mood, and visual restrictions" />
        </div>
      </div>
    </section>

    <section class="grid items-start gap-6 lg:grid-cols-2">
      <div class="flex min-w-0 flex-col gap-4">
        <h3 class="m-0 text-base font-semibold text-surface-900">Generate Campaign Image</h3>
        <div>
          <label for="image-brief" class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">Image Brief</label>
          <Textarea id="image-brief" v-model="prompt" rows="5" maxlength="1500" class="w-full" placeholder="A clear winter morning outside a well-maintained Ontario home, realistic photography, no text" />
        </div>
        <SelectButton v-model="imageFormat" :options="formats" option-label="label" option-value="value" :allow-empty="false" aria-label="Image format" />
        <label class="flex items-center gap-2 text-sm text-surface-700">
          <Checkbox v-model="applyBranding" binary input-id="apply-branding" /> Apply saved branding
        </label>
        <Message v-if="isDirty && applyBranding" severity="warn" :closable="false">Save your branding changes before generating.</Message>
        <Message v-if="imageError" severity="error" :closable="false">{{ imageError }}</Message>
        <Button label="Generate Image" icon="pi pi-sparkles" :loading="generating" :disabled="loading || saving || savingImage || prompt.trim().length < 10 || (applyBranding && isDirty)" @click="generate" />
        <p class="m-0 text-sm text-surface-500">Uses Google Gemini to generate campaign artwork. Connect your Gemini API key in Account Settings → Integrations.</p>
      </div>
      <div class="flex min-w-0 flex-col gap-3">
        <div class="flex min-h-64 items-center justify-center rounded border border-surface-200 bg-surface-50 p-3">
          <img v-if="generated" :src="previewUrl" :alt="altText || 'Generated campaign preview'" class="max-h-[70vh] max-w-full object-contain" />
          <div v-else class="flex flex-col items-center gap-2 py-12 text-surface-500">
            <i :class="generating ? 'pi pi-spin pi-spinner' : 'pi pi-image'" class="text-3xl" />
            <span class="text-sm">{{ generating ? 'Generating image...' : 'No preview yet' }}</span>
          </div>
        </div>
        <template v-if="generated">
          <span class="text-sm text-surface-500">{{ generated.width }} × {{ generated.height }} px</span>
          <label for="generated-alt" class="text-xs font-semibold uppercase tracking-wider text-surface-500">Image Description</label>
          <InputText id="generated-alt" v-model="altText" maxlength="500" class="w-full" />
          <Button :label="imageSaved ? 'Saved to Library' : 'Save to Library'" icon="pi pi-check" :disabled="imageSaved || generating" :loading="savingImage" @click="saveImage" />
        </template>
      </div>
    </section>
  </div>
</template>