<template>
  <div>
    <h3 class="text-headline-medium mb-4">{{ stepConfig.name }}</h3>
    <p class="text-body-large mb-6 text-grey-darken-1">{{ stepConfig.description }}</p>

    <div v-if="loading" class="d-flex justify-center pa-4">
      <v-progress-circular indeterminate color="primary" />
    </div>

    <div v-else-if="sections.length === 0" class="pa-4 text-center text-grey-darken-1 border-dashed rounded pa-8">
      <v-icon size="large" color="grey" class="mb-2">lucide:files</v-icon>
      <div>No forms in this step.</div>
      <div v-if="isBuilderMode" class="text-body-small mt-2">
        Drag forms from the library on the right to add them here.
      </div>
    </div>

    <!-- Content Area (Split based on Mode) -->
    <div v-else>
      
      <!-- Builder Mode: Draggable List -->
      <VueDraggable 
        v-if="isBuilderMode" 
        v-model="sections" 
        handle=".drag-handle"
        @end="onReorder"
        class="d-flex flex-column gap-2"
      >
        <div
          v-for="section in sections"
          :key="section.id"
          class="mb-2"
        >
         <v-expansion-panels> 
          <v-expansion-panel>
          <v-expansion-panel-title>
            <div class="d-flex align-center w-100">
              <!-- Drag Handle -->
              <v-icon class="drag-handle mr-2 cursor-move" color="grey">lucide:grip-vertical</v-icon>
              
              <v-icon start color="primary">{{ section.icon || 'lucide:files' }}</v-icon>
              <span class="font-weight-medium">{{ section.name }}</span>
              <v-spacer />
              <div class="d-flex align-center mr-2">
                <v-btn
                  icon="lucide:pencil"
                  size="x-small"
                  variant="text"
                  color="secondary"
                  class="mr-1"
                  @click.stop="$emit('edit-section', section)"
                  title="Edit Form"
                />
                <v-btn
                  icon="lucide:trash-2"
                  size="x-small"
                  variant="text"
                  color="error"
                  @click.stop="$emit('remove-section', section)"
                  title="Remove from Step"
                />
              </div>
              <v-chip size="x-small" class="ml-2" variant="outlined">
                  Order: {{ section.order_position }}
              </v-chip>
            </div>
          </v-expansion-panel-title>

          <v-expansion-panel-text>
            <div class="py-2">
              <p v-if="section.description" class="text-body-small mb-4">{{ section.description }}</p>
              
              <!-- Hardcoded Coverage Component -->
              <div v-if="section.section_type === 'hardcoded_coverage'" class="pa-4 text-center">
                <v-icon size="64" color="primary" class="mb-2">{{ section.icon }}</v-icon>
                <div class="text-body-large font-weight-medium">{{ section.name }}</div>
                <div class="text-body-small text-grey mt-2">
                  Hardcoded component with {{ section.field_schema?.subsection_fields ? Object.keys(section.field_schema.subsection_fields).length : 0 }} subsections
                </div>
                <v-chip size="small" color="primary" variant="tonal" class="mt-2">
                  Preview not available in builder
                </v-chip>
              </div>
              
              <DynamicForm
                v-else-if="section.section_type === 'form'"
                :schema="section.field_schema"
                :model-value="modelValue"
                @update:model-value="$emit('update:modelValue', $event)"
              />

              <div class="text-body-small text-grey text-center mt-2 pa-2 bg-grey-lighten-4 rounded">
                  Form Preview
              </div>
            </div>
          </v-expansion-panel-text>
         </v-expansion-panel>
         </v-expansion-panels>
        </div>
      </VueDraggable>

      <!-- Client/Preview Mode: Flat Render (Matching Step1Business.vue style) -->
      <div v-else class="v-row">
         <template v-for="(section, index) in sections" :key="section.id">
            
            <!-- Divider between sections (like Broker Declaration) -->
            <v-col cols="12" v-if="index > 0">
                <v-divider class="my-4" />
            </v-col>

            <!-- Header -->
            <v-col cols="12" v-if="section.name">
                <h3 class="text-headline-small mb-4 font-weight-regular text-black">
                    {{ section.name }}
                </h3>
                <p v-if="section.description" class="text-body-medium mb-4 text-grey-darken-1">{{ section.description }}</p>
            </v-col>
            
            <!-- Content (Render only if schema exists) -->
            <v-col cols="12" class="pt-0" v-if="section.field_schema || section.section_type === 'hardcoded_coverage'">
                 <!-- Hardcoded Coverage Component -->
                 <Step7Coverage
                    v-if="section.section_type === 'hardcoded_coverage'"
                    :model-value="modelValue"
                    :enabled-coverages="enabledCoverages"
                    @update:model-value="$emit('update:modelValue', $event)"
                 />
                 
                 <!-- Standard Forms -->
                 <DynamicForm
                    v-else-if="['form', 'form_group', 'textarea', 'checkbox_group'].includes(section.section_type)"
                    :schema="section.field_schema"
                    :model-value="modelValue"
                    @update:model-value="$emit('update:modelValue', $event)"
                 />
                 
                 <!-- Repeater/Table -->
                 <DynamicRepeater
                    v-else-if="['repeater', 'table'].includes(section.section_type)"
                    :schema="section.field_schema"
                    :model-value="modelValue[section.code] || []"
                    @update:model-value="val => {
                        $emit('update:modelValue', { ...modelValue, [section.code]: val })
                    }"
                 />

                 <v-alert v-else type="info" variant="tonal">
                    Unsupported Section Type: {{ section.section_type }}
                 </v-alert>
            </v-col>
         </template>
      </div>

    </div>
  </div>
</template>

<script setup lang="ts">

import { ref, watch, onMounted, defineAsyncComponent } from 'vue'
import { VueDraggable } from 'vue-draggable-plus'
import DynamicForm from '@/components/DynamicForm.vue'
import DynamicRepeater from '@/components/DynamicRepeater.vue'
import { templateManagementService } from '@/services/templateManagementService'

// Hardcoded Components
const Step7Coverage = defineAsyncComponent(() => import('./Step7Coverage.vue'))

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  },
  stepConfig: {
    type: Object,
    required: true
  },
  isBuilderMode: {
    type: Boolean,
    default: false
  },
  // In builder mode, we might pass sections directly to avoid refetching
  initialSections: {
    type: Array,
    default: null
  },
  // Enabled coverage sections for Step7Coverage
  enabledCoverages: {
    type: Array,
    default: null  // null means show all (backward compatibility)
  }
})

const emit = defineEmits(['update:modelValue', 'remove-section', 'edit-section'])

const sections = ref<any[]>([])
const loading = ref(false)

const onReorder = async () => {
    // Update local order display immediately
    sections.value.forEach((s: any, idx: number) => {
        s.order_position = idx + 1
    })

    // Save to backend
    if (props.stepConfig.id) {
        try {
            await Promise.all(sections.value.map((s: any) => 
                templateManagementService.linkComponent(props.stepConfig.id, s.id, {
                    order_position: s.order_position,
                    is_required: s.is_required
                } as any)
            ))
        } catch (e) {
            console.error("Failed to save order", e)
        }
    }
}

const loadSections = async () => {
  let rawSections = []
  
  // If provided directly (Builder Mode optimization), use them
  if (props.initialSections) {
    rawSections = props.initialSections
  } else if (props.stepConfig.id) {
     // ... (Load from API logic)
     loading.value = true
     try {
        const component = await templateManagementService.getSection(props.stepConfig.id)
        const linkedSections = (component as any).components || [] 
        const links = (component as any).component_links || []
        
        rawSections = linkedSections.map((sect: any) => {
          const link = links.find((l: any) => l.section_id === sect.id)
          return {
            ...sect,
            order_position: link ? link.order_position : 999,
            is_required: link ? link.is_required : false
          }
        })
     } catch (err) {
        console.error(err)
     } finally {
        loading.value = false
     }
  }

  // Parse and Sort
  sections.value = (rawSections as any[]).map((s: any) => {
      // Ensure schema is an object if it came as string
      let schema = s.field_schema
      if (typeof schema === 'string') {
          try {
              schema = JSON.parse(schema)
          } catch (e) {
              console.error("Failed to parse schema for section", s.name, e)
              schema = { fields: [] }
          }
      }
      return { ...s, field_schema: schema }
  }).sort((a: any, b: any) => a.order_position - b.order_position)
}

watch(() => props.stepConfig.id, loadSections)
watch(() => props.initialSections, (newVal) => {
    if (newVal) sections.value = newVal
}, { deep: true })

onMounted(loadSections)
</script>
