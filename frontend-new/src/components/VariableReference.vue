<script setup lang="ts">
import { ref, computed, onMounted, type Ref, type ComputedRef } from 'vue'
import { emailTemplateApi } from '@/services/api'

interface Props {
  modelValue?: boolean
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'insert', variable: string): void
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: false,
})

const emit = defineEmits<Emits>()

interface ModelOption {
  title: string
  value: string
  icon: string
  color: string
}

interface Variable {
  variable: string
  description: string
  field_name: string
}

type VariablesMap = Record<string, Variable[]>

const dialogVisible: ComputedRef<boolean> = computed({
  get: (): boolean => props.modelValue,
  set: (value: boolean): void => emit('update:modelValue', value)
})

const loading: Ref<boolean> = ref(false)
const variables: Ref<VariablesMap> = ref({})
const selectedModel: Ref<string> = ref('Client')
const searchQuery: Ref<string> = ref('')

const modelOptions: ModelOption[] = [
  { title: 'Client', value: 'Client', icon: 'ri-user-line', color: 'primary' },
  { title: 'Policy', value: 'Policy', icon: 'ri-file-shield-line', color: 'success' },
  { title: 'Insurance Company', value: 'InsuranceCompany', icon: 'ri-building-line', color: 'warning' }
]

const filteredVariables: ComputedRef<Variable[]> = computed(() => {
  const modelVars = variables.value[selectedModel.value]
  if (!modelVars) {
    return []
  }
  
  if (!searchQuery.value) {
    return modelVars
  }
  
  const query = searchQuery.value.toLowerCase()
  return modelVars.filter((v: Variable) => 
    v.variable.toLowerCase().includes(query) ||
    v.description.toLowerCase().includes(query) ||
    v.field_name.toLowerCase().includes(query)
  )
})

const loadVariables = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await emailTemplateApi.getAvailableVariables()
    const data = response.data.data
    if (data && typeof data === 'object') {
      variables.value = data as unknown as VariablesMap
    }
  } catch (error) {
    console.error('Error loading variables:', error)
    alert('Error loading available variables')
  } finally {
    loading.value = false
  }
}

const copyVariable = (variable: string): void => {
  navigator.clipboard.writeText(variable)
}

const insertVariable = (variable: string): void => {
  emit('insert', variable)
  // Optionally close dialog after insert
  // dialogVisible.value = false
}

onMounted(() => {
  loadVariables()
})
</script>

<template>
  <VDialog v-model="dialogVisible" max-width="800" scrollable>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between bg-surface">
        <div class="d-flex align-center">
          <VIcon icon="ri-code-s-slash-line" class="me-2" />
          <span>Available Template Variables</span>
        </div>
        <VBtn
          icon
          variant="text"
          @click="dialogVisible = false"
        >
          <VIcon icon="ri-close-line" />
        </VBtn>
      </VCardTitle>
      
      <VCardText class="pa-0">
        <VRow no-gutters>
          <!-- Model Selector Sidebar -->
          <VCol cols="12" md="4" class="border-e">
            <div class="pa-4">
              <div class="text-subtitle-2 mb-3">Select Model</div>
              <VList density="compact">
                <VListItem
                  v-for="model in modelOptions"
                  :key="model.value"
                  :active="selectedModel === model.value"
                  :prepend-icon="model.icon"
                  :title="model.title"
                  :color="model.color"
                  @click="selectedModel = model.value"
                />
              </VList>
              
              <VDivider class="my-4" />
              
              <div class="text-caption text-medium-emphasis">
                Click on a variable to copy it, or use the insert button to add it to your template.
              </div>
            </div>
          </VCol>
          
          <!-- Variables List -->
          <VCol cols="12" md="8">
            <div class="pa-4">
              <!-- Search -->
              <VTextField
                v-model="searchQuery"
                prepend-inner-icon="ri-search-line"
                placeholder="Search variables..."
                variant="outlined"
                density="compact"
                clearable
                class="mb-4"
              />
              
              <!-- Variables -->
              <VProgressLinear v-if="loading" indeterminate class="mb-4" />
              
              <VList v-else density="compact">
                <VListItem
                  v-for="variable in filteredVariables"
                  :key="variable.variable"
                  density="compact"
                  class="mb-1"
                >
                  <VListItemTitle class="d-flex align-center justify-space-between">
                    <code class="text-caption text-primary cursor-pointer" @click="copyVariable(variable.variable)">
                      {{ variable.variable }}
                    </code>
                    <div class="d-flex gap-1">
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="copyVariable(variable.variable)"
                      >
                        <VIcon icon="ri-file-copy-line" size="small" />
                        <VTooltip activator="parent" location="top">Copy</VTooltip>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        color="primary"
                        @click="insertVariable(variable.variable)"
                      >
                        <VIcon icon="ri-add-circle-line" size="small" />
                        <VTooltip activator="parent" location="top">Insert</VTooltip>
                      </VBtn>
                    </div>
                  </VListItemTitle>
                  <VListItemSubtitle class="text-caption">
                    {{ variable.description }}
                  </VListItemSubtitle>
                </VListItem>
              </VList>
              
              <div v-if="!loading && filteredVariables.length === 0" class="text-center text-medium-emphasis py-8">
                <VIcon icon="ri-search-line" size="48" class="mb-2 opacity-50" />
                <div>No variables found matching "{{ searchQuery }}"</div>
              </div>
            </div>
          </VCol>
        </VRow>
      </VCardText>
      
      <VCardActions class="border-t">
        <VSpacer />
        <VBtn @click="dialogVisible = false">Close</VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
code {
  padding: 2px 6px;
  border-radius: 4px;
  background-color: rgba(var(--v-theme-primary), 0.1);
  font-size: 0.875rem;
}

.cursor-pointer {
  cursor: pointer;
}

.cursor-pointer:hover {
  opacity: 0.8;
}
</style>
