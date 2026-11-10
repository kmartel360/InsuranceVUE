<template>
  <div class="h-full flex flex-col overflow-hidden">
    <!-- ── Top bar ──────────────────────────────────────────────────────────── -->
    <div class="flex items-center gap-3 px-4 py-3 border-b border-surface-200 bg-white shrink-0">
      <Button
        icon="pi pi-arrow-left"
        severity="secondary"
        text
        rounded
        size="small"
        @click="router.push({ name: 'admin-component-library' })"
      />
      <div class="flex-1 min-w-0">
        <h2 class="text-xl font-semibold text-surface-900 m-0 truncate">
          {{ isNew ? "New Component" : componentData.name || "Component Editor" }}
        </h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Build fields and preview live</p>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <Button
          :label="previewVisible ? 'Hide Preview' : 'Show Preview'"
          :icon="previewVisible ? 'pi pi-eye-slash' : 'pi pi-eye'"
          severity="secondary"
          size="small"
          @click="previewVisible = !previewVisible"
        />
        <Button
          label="Save"
          icon="pi pi-check"
          severity="success"
          size="small"
          :loading="saving"
          @click="save"
        />
      </div>
    </div>

    <!-- ── Body (editor + preview) ─────────────────────────────────────────── -->
    <div class="flex-1 flex overflow-hidden">
      <!-- Left: editor -->
      <div class="flex-1 overflow-y-auto p-4" :class="previewVisible ? 'max-w-[60%]' : ''">
        <div
          v-if="loadingComponent"
          class="flex items-center gap-2 text-surface-400 py-10 justify-center"
        >
          <ProgressSpinner style="width: 28px; height: 28px" />
          <span class="text-sm">Loading…</span>
        </div>

        <div v-else class="space-y-5 max-w-4xl">
          <!-- Metadata -->
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Name <span class="text-red-500">*</span></label
              >
              <InputText
                v-model="componentData.name"
                class="w-full"
                placeholder="Internal name (for organizing the library)"
              />
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Application Label</label
              >
              <InputText
                v-model="componentData.display_label"
                class="w-full"
                placeholder="Label shown in the form (e.g. Liability Coverage)"
              />
              <p class="text-[10px] text-surface-400 mt-0.5 m-0">
                Shown as the section header in the actual application
              </p>
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Category</label
              >
              <AutoComplete
                v-model="componentData.category"
                :suggestions="categorySuggestions"
                @complete="filterCategories"
                placeholder="e.g. Liability, Property, General"
                class="w-full"
                :pt="{ root: { class: 'w-full' }, input: { class: 'w-full' } }"
              />
            </div>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Code</label
              >
              <InputText v-model="componentData.code" class="w-full" placeholder="auto-generated" />
              <p class="text-[10px] text-surface-400 mt-1 mb-0">
                The real storage key used in Source Field mappings (e.g. "{{
                  componentData.code || "code"
                }}.field_key") — keep it short and meaningful, especially if this component was
                duplicated from another.
              </p>
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Type</label
              >
              <Select
                v-model="componentData.section_type"
                :options="sectionTypes"
                option-label="label"
                option-value="value"
                class="w-full"
              />
            </div>
          </div>

          <div
            v-if="
              ['form', 'form_group', 'checkbox_group', 'textarea'].includes(
                componentData.section_type,
              )
            "
          >
            <label
              for="component-layout"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Layout</label
            >
            <Select
              input-id="component-layout"
              :model-value="componentData.field_schema.layout ?? 'standard'"
              :options="[
                { label: 'Standard', value: 'standard' },
                { label: 'Compact', value: 'compact' },
              ]"
              option-label="label"
              option-value="value"
              class="w-full"
              @update:model-value="componentData.field_schema.layout = $event"
            />
          </div>

          <CompactLayoutSettings
            v-if="
              componentData.field_schema.layout === 'compact' &&
              ['form', 'form_group', 'checkbox_group', 'textarea'].includes(
                componentData.section_type,
              )
            "
            v-model:columns="componentData.field_schema.compactColumns"
            v-model:groups="componentData.field_schema.groups"
            :fields="componentData.field_schema.fields"
          />

          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Description</label
            >
            <Textarea
              v-model="componentData.description"
              class="w-full"
              rows="2"
              auto-resize
              placeholder="Optional description"
            />
          </div>

          <!-- Vueform JSON schema editor -->
          <div v-if="componentData.section_type === 'vueform'">
            <div class="flex items-center justify-between mb-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Vueform Schema</label
              >
              <Button
                label="Convert JS → JSON"
                icon="pi pi-sync"
                size="small"
                severity="secondary"
                v-tooltip.top="
                  'Paste the Schema Object export from the builder, then click to convert JS syntax to JSON'
                "
                @click="convertJsToJson"
              />
            </div>
            <p class="text-xs text-surface-400 m-0 mb-2">
              Paste the <strong>Schema Object</strong> export from
              <a
                href="https://vueform.com/builder"
                target="_blank"
                class="text-primary hover:underline"
                >vueform.com/builder</a
              >, then click Convert. Accepts JS or JSON.
            </p>
            <Textarea
              :model-value="vueformSchemaJson"
              rows="20"
              class="w-full text-xs font-mono!"
              placeholder="{&#10;  schema: {&#10;    first_name: { type: 'text', label: 'First Name' }&#10;  }&#10;}"
              @update:model-value="handleVueformJsonChange"
            />
            <p v-if="vueformJsonError" class="text-xs text-red-500 m-0 mt-1">
              {{ vueformJsonError }}
            </p>
          </div>

          <!-- Field Groups (colored-background panels) -->
          <div v-if="componentData.section_type !== 'vueform'">
            <div class="flex items-center justify-between mb-2">
              <span class="text-sm font-semibold text-surface-700"
                >Field Groups
                <span class="text-xs text-surface-400 font-normal ml-1"
                  >(colored panels)</span
                ></span
              >
              <Button
                label="Add Group"
                icon="pi pi-plus"
                size="small"
                severity="secondary"
                @click="addGroup"
              />
            </div>
            <div
              v-if="(componentData.field_schema.groups ?? []).length"
              class="border border-surface-200 rounded-lg divide-y divide-surface-100 mb-4"
            >
              <div
                v-for="g in componentData.field_schema.groups"
                :key="g.key"
                class="flex items-center gap-2 px-3 py-2"
              >
                <InputText
                  v-model="g.label"
                  class="flex-1 text-xs!"
                  size="small"
                  placeholder="Group label"
                />
                <div class="flex items-center gap-1">
                  <span class="text-[10px] text-surface-400">Background</span>
                  <input
                    type="color"
                    v-model="g.background"
                    class="w-7 h-7 p-0 border border-surface-200 rounded cursor-pointer"
                  />
                </div>
                <div class="flex items-center gap-1">
                  <span class="text-[10px] text-surface-400">Border</span>
                  <input
                    type="color"
                    v-model="g.borderColor"
                    class="w-7 h-7 p-0 border border-surface-200 rounded cursor-pointer"
                  />
                </div>
                <span class="text-[10px] text-surface-300 font-mono">{{ g.key }}</span>
                <Button
                  icon="pi pi-trash"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  @click="removeGroup(g.key)"
                />
              </div>
            </div>
          </div>

          <!-- Fields table -->
          <div v-if="componentData.section_type !== 'vueform'">
            <div class="flex items-center justify-between mb-2">
              <span class="text-sm font-semibold text-surface-700">Fields</span>
              <Button
                label="Add Field"
                icon="pi pi-plus"
                size="small"
                severity="secondary"
                @click="addField"
              />
            </div>

            <div class="border border-surface-200 rounded-lg overflow-hidden">
              <!-- Empty state -->
              <div
                v-if="componentData.field_schema.fields.length === 0"
                class="text-center text-surface-400 py-6 text-xs"
              >
                No fields yet. Click "Add Field" to start.
              </div>

              <!-- Draggable field list -->
              <VueDraggable
                v-else
                v-model="componentData.field_schema.fields"
                handle=".field-drag-handle"
                :animation="150"
                :item-key="(field: any) => field._uid"
                class="flex flex-col divide-y divide-surface-100"
              >
                <div
                  v-for="(field, idx) in componentData.field_schema.fields"
                  :key="(field as any)._uid"
                  class="bg-white"
                >
                  <!-- Main field row -->
                  <div class="flex items-center gap-2 px-2 py-2">
                    <i
                      class="field-drag-handle pi pi-bars text-surface-300 text-sm shrink-0 cursor-grab active:cursor-grabbing"
                    />
                    <div
                      class="flex-1 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-1.5 min-w-0"
                    >
                      <div>
                        <div class="flex items-center gap-1 mb-0.5">
                          <p
                            class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 flex-1"
                          >
                            Label
                          </p>
                          <button
                            class="px-1 text-[10px] font-bold border border-surface-200 rounded text-surface-500 hover:bg-surface-100 leading-4"
                            @mousedown.prevent="wrapLabelTag(field, 'bold')"
                          >
                            B
                          </button>
                          <button
                            class="px-1 text-[10px] italic border border-surface-200 rounded text-surface-500 hover:bg-surface-100 leading-4"
                            @mousedown.prevent="wrapLabelTag(field, 'italic')"
                          >
                            I
                          </button>
                        </div>
                        <div class="relative">
                          <div
                            contenteditable="true"
                            :ref="(el) => initLabelEl(el, field)"
                            class="w-full text-xs border border-surface-200 rounded px-2 py-1.5 min-h-7 focus:outline-none focus:border-primary bg-white cursor-text"
                            @input="
                              (e) => {
                                field.label = (e.target as HTMLElement).innerHTML;
                              }
                            "
                            @blur="autoFillFieldName(field)"
                          />
                          <span
                            v-if="!field.label"
                            class="absolute top-1.5 left-2 text-xs text-surface-300 pointer-events-none select-none"
                            >Label</span
                          >
                        </div>
                      </div>
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Name (key)
                        </p>
                        <span
                          v-if="isLayoutOnly(field.type)"
                          class="text-surface-300 text-xs flex items-center h-8 italic"
                          >— not stored —</span
                        >
                        <template v-else>
                          <InputText
                            v-model="field.name"
                            class="w-full text-xs!"
                            :class="{
                              'p-invalid': field.name && duplicateFieldKeys.has(field.name),
                            }"
                            size="small"
                            placeholder="field_name"
                            @input="
                              (e: Event) => {
                                (field as any).key = (e.target as HTMLInputElement).value;
                              }
                            "
                          />
                          <p
                            v-if="field.name && duplicateFieldKeys.has(field.name)"
                            class="text-[10px] text-red-500 mt-0.5 mb-0"
                          >
                            Duplicate key — will overwrite another field's data.
                          </p>
                        </template>
                      </div>
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Type
                        </p>
                        <Select
                          v-model="field.type"
                          :options="fieldTypes"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                      <div v-if="['checkbox', 'checkbox_group'].includes(field.type)">
                        <label
                          :for="`checkbox-label-${idx}`"
                          class="text-xs text-surface-500 block mb-1"
                          >Label position</label
                        >
                        <Select
                          :input-id="`checkbox-label-${idx}`"
                          :model-value="field.checkboxLabelPosition ?? 'default'"
                          :options="[
                            { label: 'Default', value: 'default' },
                            { label: 'Left', value: 'left' },
                            { label: 'Right', value: 'right' },
                          ]"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                          size="small"
                          @update:model-value="
                            $event === 'default'
                              ? delete field.checkboxLabelPosition
                              : (field.checkboxLabelPosition = $event)
                          "
                        />
                      </div>
                      <div v-else>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Options (CSV)
                        </p>
                        <InputText
                          v-if="['select', 'radio'].includes(field.type)"
                          v-model="(field as FieldDef & { optionsStr?: string }).optionsStr"
                          class="w-full text-xs!"
                          size="small"
                          placeholder="Yes, No"
                        />
                        <span v-else class="text-surface-300 text-xs flex items-center h-8">—</span>
                      </div>
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Width
                        </p>
                        <Select
                          v-model="field.md"
                          :options="widthOptions"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Required
                        </p>
                        <div class="flex items-center h-8">
                          <Checkbox v-model="field.required" :binary="true" />
                        </div>
                      </div>
                    </div>
                    <div class="flex items-center gap-0.5 shrink-0">
                      <Tag
                        v-if="field.conditional"
                        value="Cond."
                        severity="warn"
                        class="cursor-pointer text-[10px]"
                        @click="fieldUi(field).showConditions = !fieldUi(field).showConditions"
                      />
                      <Button
                        v-else
                        icon="pi pi-eye"
                        severity="secondary"
                        text
                        rounded
                        size="small"
                        v-tooltip.top="'Add visibility rule'"
                        @click="addCondition(field)"
                      />
                      <Button
                        icon="pi pi-sliders-h"
                        :severity="fieldUi(field).showAdvanced ? 'primary' : 'secondary'"
                        text
                        rounded
                        size="small"
                        v-tooltip.top="'Advanced options'"
                        @click="fieldUi(field).showAdvanced = !fieldUi(field).showAdvanced"
                      />
                      <Button
                        icon="pi pi-trash"
                        severity="danger"
                        text
                        rounded
                        size="small"
                        @click="removeField(idx)"
                      />
                    </div>
                  </div>

                  <!-- Conditional rule row -->
                  <div
                    v-if="field.conditional && fieldUi(field).showConditions"
                    class="bg-amber-50 border-t border-amber-100 px-8 py-2"
                  >
                    <div class="flex items-center gap-2 flex-wrap">
                      <i class="pi pi-eye-slash text-amber-500 text-xs" />
                      <span class="text-xs font-semibold text-amber-700">Show only when:</span>
                      <Select
                        v-model="field.conditional.field"
                        :options="getFieldsBeforeIndex(idx)"
                        option-label="label"
                        option-value="value"
                        placeholder="Field…"
                        class="text-xs!"
                        size="small"
                        style="width: 160px"
                      />
                      <Select
                        v-model="field.conditional.operator"
                        :options="operatorOptions"
                        option-label="label"
                        option-value="value"
                        class="text-xs!"
                        size="small"
                        style="width: 130px"
                      />
                      <InputText
                        v-if="!['truthy', 'falsy'].includes(field.conditional.operator ?? '')"
                        v-model="field.conditional.value"
                        placeholder="e.g. Yes"
                        class="text-xs!"
                        size="small"
                        style="width: 120px"
                      />
                      <Button
                        icon="pi pi-trash"
                        severity="danger"
                        text
                        rounded
                        size="small"
                        v-tooltip.top="'Remove condition'"
                        @click="removeCondition(field)"
                      />
                    </div>
                  </div>

                  <!-- Advanced options panel -->
                  <div
                    v-if="fieldUi(field).showAdvanced"
                    class="bg-blue-50 border-t border-blue-100 px-8 py-3"
                  >
                    <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 mb-3">
                      <!-- Placeholder -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Placeholder
                        </p>
                        <InputText
                          v-model="field.placeholder"
                          class="w-full text-xs!"
                          size="small"
                          placeholder="e.g. Enter name…"
                        />
                      </div>
                      <!-- Helper text -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Helper Text
                        </p>
                        <InputText
                          v-model="field.helper"
                          class="w-full text-xs!"
                          size="small"
                          placeholder="Caption below field"
                        />
                      </div>
                      <!-- Default value -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Default Value
                        </p>
                        <InputText
                          v-model="(field as any).default"
                          class="w-full text-xs!"
                          size="small"
                          placeholder="e.g. Yes or {{current_date}}"
                        />
                      </div>
                      <!-- Input mask (text/tel only) -->
                      <div v-if="['text', 'tel'].includes(field.type)">
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Input Mask
                        </p>
                        <Select
                          v-model="field.mask"
                          :options="maskOptions"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                      <!-- Read-only -->
                      <div class="flex flex-col justify-between">
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Read-only
                        </p>
                        <div class="flex items-center h-8">
                          <Checkbox v-model="field.readonly" :binary="true" />
                        </div>
                      </div>
                      <!-- sm width -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Width sm (mobile)
                        </p>
                        <Select
                          v-model="field.sm"
                          :options="widthOptionsNullable"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                      <!-- lg width -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Width lg (desktop)
                        </p>
                        <Select
                          v-model="field.lg"
                          :options="widthOptionsNullable"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                      <!-- Offset -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Offset (col-start)
                        </p>
                        <Select
                          v-model="field.offset"
                          :options="offsetOptions"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                      <!-- Group (colored panel) -->
                      <div>
                        <p
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                        >
                          Group (panel)
                        </p>
                        <Select
                          v-model="(field as any).group"
                          :options="groupOptions"
                          option-label="label"
                          option-value="value"
                          class="w-full text-xs!"
                          size="small"
                        />
                      </div>
                    </div>
                    <!-- Divider styling (divider / vdivider only) -->
                    <div
                      v-if="['divider', 'vdivider'].includes(field.type)"
                      class="border-t border-blue-100 pt-2 mb-2"
                    >
                      <div class="flex items-center gap-2 mb-1">
                        <i class="pi pi-minus text-blue-500 text-xs" />
                        <span class="text-xs font-semibold text-blue-700">Line Style</span>
                      </div>
                      <div class="grid grid-cols-3 gap-3">
                        <div>
                          <p
                            class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                          >
                            Color
                          </p>
                          <div class="flex items-center gap-2">
                            <input
                              type="color"
                              v-model="(field as any).color"
                              class="w-7 h-7 p-0 border border-surface-200 rounded cursor-pointer"
                            />
                            <Button
                              icon="pi pi-times"
                              severity="secondary"
                              text
                              rounded
                              size="small"
                              v-tooltip.top="'Use default color'"
                              @click="delete (field as any).color"
                            />
                          </div>
                        </div>
                        <div>
                          <p
                            class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                          >
                            Thickness (px)
                          </p>
                          <InputText
                            v-model.number="(field as any).thickness"
                            type="number"
                            min="1"
                            max="12"
                            class="w-full text-xs!"
                            size="small"
                            placeholder="1"
                          />
                        </div>
                        <div>
                          <p
                            class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                          >
                            Style
                          </p>
                          <Select
                            v-model="(field as any).lineStyle"
                            :options="dashStyleOptions"
                            option-label="label"
                            option-value="value"
                            class="w-full text-xs!"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                    <!-- Formula (calculated fields only) -->
                    <div
                      v-if="field.type === 'calculated'"
                      class="border-t border-blue-100 pt-2 mb-2"
                    >
                      <div class="flex items-center gap-2 mb-1">
                        <i class="pi pi-calculator text-blue-500 text-xs" />
                        <span class="text-xs font-semibold text-blue-700">Formula</span>
                      </div>
                      <InputText
                        v-model="(field as any).formula"
                        class="w-full text-xs! font-mono"
                        size="small"
                        placeholder="e.g. {premium} + {fee} + {tax}"
                      />
                      <p class="text-[10px] text-surface-400 mt-1 mb-0">
                        Use <code>{field_key}</code> tokens. Supports + - * / and parentheses.
                        Result is saved to this field's key.
                      </p>
                      <div
                        v-if="componentData.field_schema.fields?.length"
                        class="flex flex-wrap gap-1 mt-1.5"
                      >
                        <span
                          v-for="f in componentData.field_schema.fields.filter(
                            (f: FieldDef) =>
                              f.key &&
                              f.key !== field.key &&
                              ![
                                'label',
                                'heading',
                                'break',
                                'divider',
                                'vdivider',
                                'calculated',
                              ].includes(f.type),
                          )"
                          :key="f.key"
                          class="text-[10px] bg-blue-100 text-blue-700 px-1.5 py-0.5 rounded cursor-pointer hover:bg-blue-200"
                          @click="
                            (field as any).formula =
                              ((field as any).formula ?? '') + '{' + f.key + '}'
                          "
                          >{{ f.key }}</span
                        >
                      </div>
                    </div>

                    <!-- Required-if -->
                    <div class="border-t border-blue-100 pt-2">
                      <div class="flex items-center gap-2 mb-1">
                        <i class="pi pi-asterisk text-blue-500 text-xs" />
                        <span class="text-xs font-semibold text-blue-700">Required when:</span>
                        <Button
                          v-if="!(field as any).required_if"
                          label="Add"
                          icon="pi pi-plus"
                          severity="secondary"
                          text
                          size="small"
                          @click="
                            (field as any).required_if = {
                              field: '',
                              operator: 'equals',
                              value: '',
                            }
                          "
                        />
                      </div>
                      <div
                        v-if="(field as any).required_if"
                        class="flex items-center gap-2 flex-wrap"
                      >
                        <Select
                          v-model="(field as any).required_if.field"
                          :options="getFieldsBeforeIndex(idx)"
                          option-label="label"
                          option-value="value"
                          placeholder="Field…"
                          class="text-xs!"
                          size="small"
                          style="width: 160px"
                        />
                        <Select
                          v-model="(field as any).required_if.operator"
                          :options="requiredIfOperatorOptions"
                          option-label="label"
                          option-value="value"
                          class="text-xs!"
                          size="small"
                          style="width: 130px"
                        />
                        <InputText
                          v-if="
                            !['truthy', 'falsy'].includes(
                              (field as any).required_if?.operator ?? '',
                            )
                          "
                          v-model="(field as any).required_if.value"
                          placeholder="e.g. Yes"
                          class="text-xs!"
                          size="small"
                          style="width: 120px"
                        />
                        <Button
                          icon="pi pi-trash"
                          severity="danger"
                          text
                          rounded
                          size="small"
                          v-tooltip.top="'Remove required-if'"
                          @click="delete (field as any).required_if"
                        />
                      </div>
                    </div>

                    <!-- Dependent options (select / radio) -->
                    <div
                      v-if="['select', 'radio'].includes(field.type)"
                      class="border-t border-blue-100 pt-2 mt-2"
                    >
                      <div class="flex items-center gap-2 mb-1">
                        <i class="pi pi-list text-blue-500 text-xs" />
                        <span class="text-xs font-semibold text-blue-700">Dependent options:</span>
                        <span class="text-[10px] text-surface-400"
                          >(options change based on another field)</span
                        >
                      </div>
                      <div class="flex items-start gap-3 flex-wrap">
                        <div>
                          <p
                            class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                          >
                            Control field
                          </p>
                          <Select
                            :modelValue="(field as any).dependent_options?.control_field"
                            :options="getFieldsBeforeIndex(idx)"
                            option-label="label"
                            option-value="value"
                            placeholder="Field…"
                            class="text-xs!"
                            size="small"
                            style="width: 160px"
                            @update:modelValue="setDependentControlField(field, $event)"
                          />
                        </div>
                        <div class="flex-1">
                          <p
                            class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5"
                          >
                            Options map (JSON)
                          </p>
                          <Textarea
                            :modelValue="getDependentOptionsJson(field)"
                            rows="4"
                            placeholder='{"Ontario": ["Toronto", "Ottawa"], "Quebec": ["Montreal"]}'
                            class="w-full text-xs font-mono!"
                            @update:modelValue="setDependentOptionsJson(field, $event as string)"
                          />
                          <p class="text-[10px] text-surface-400 m-0 mt-0.5">
                            Keys = option values of control field. Values = array of options
                            (strings or {label, value}).
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </VueDraggable>
            </div>
            <Button
              label="Add Field"
              icon="pi pi-plus"
              size="small"
              severity="secondary"
              class="w-full mt-2"
              @click="addField"
            />
          </div>
        </div>
      </div>

      <!-- Right: live preview pane -->
      <div
        v-if="previewVisible"
        class="w-[40%] min-w-0 shrink-0 border-l border-surface-200 overflow-y-auto bg-surface-50"
      >
        <div
          class="sticky top-0 bg-white border-b border-surface-200 px-4 py-2.5 z-10 flex flex-wrap items-center justify-between gap-2"
        >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Live Preview</span
          >
          <div class="flex gap-1" role="group" aria-label="Preview device">
            <Button
              label="Desktop"
              icon="pi pi-desktop"
              size="small"
              :severity="previewDevice === 'desktop' ? 'primary' : 'secondary'"
              :aria-pressed="previewDevice === 'desktop'"
              @click="previewDevice = 'desktop'"
            />
            <Button
              label="Mobile"
              icon="pi pi-mobile"
              size="small"
              :severity="previewDevice === 'mobile' ? 'primary' : 'secondary'"
              :aria-pressed="previewDevice === 'mobile'"
              @click="previewDevice = 'mobile'"
            />
          </div>
        </div>
        <div class="overflow-x-auto p-5" role="region" aria-label="Component preview" tabindex="0">
          <div
            class="component-preview-canvas"
            :style="{ width: previewDevice === 'desktop' ? '1100px' : '390px' }"
          >
            <!-- Vueform live preview -->
            <div
              v-if="componentData.section_type === 'vueform'"
              class="bg-white rounded-xl border border-surface-200 p-5 shadow-sm"
            >
              <h4
                v-if="componentData.name"
                class="text-base font-semibold text-surface-800 m-0 mb-4"
              >
                {{ componentData.name }}
              </h4>
              <div
                v-if="Object.keys(vueformPreviewSchema).length === 0"
                class="text-center py-6 text-surface-400 border-2 border-dashed border-surface-200 rounded-xl"
              >
                <p class="text-sm m-0">Paste a valid schema to preview</p>
              </div>
              <Vueform v-else :schema="vueformPreviewSchema" />
            </div>
            <!-- Standard field preview -->
            <div
              v-else-if="previewSchema.fields.length === 0"
              class="text-center py-10 text-surface-400 border-2 border-dashed border-surface-200 rounded-xl"
            >
              <i class="pi pi-eye text-3xl mb-3 opacity-40 block" />
              <p class="text-sm m-0">Add fields to see the preview</p>
            </div>
            <div v-else class="bg-white rounded-xl border border-surface-200 p-5 shadow-sm">
              <h4
                v-if="componentData.name"
                class="text-base font-semibold text-surface-800 m-0 mb-4"
              >
                {{ componentData.name }}
              </h4>
              <DynamicForm
                :schema="previewSchema"
                v-model="previewData"
                :preview-device="previewDevice"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import JSON5 from "json5";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import AutoComplete from "primevue/autocomplete";
import Checkbox from "primevue/checkbox";
import Tag from "primevue/tag";
import ProgressSpinner from "primevue/progressspinner";
import { VueDraggable } from "vue-draggable-plus";
import DynamicForm from "@/components/wizard/DynamicForm.vue";
import CompactLayoutSettings from "@/components/wizard/CompactLayoutSettings.vue";
import {
  commercialWizardApi,
  type LibraryComponent,
  type FieldDef,
  type FieldGroupStyle,
} from "@/services/commercialWizardApi";

const router = useRouter();
const route = useRoute();
const toast = useToast();

const componentId = computed(() => route.params.componentId as string | undefined);
const isNew = computed(() => !componentId.value || componentId.value === "new");

// ─── State ───────────────────────────────────────────────────────────────────

const loadingComponent = ref(false);
const saving = ref(false);
const previewVisible = ref(true);
const previewDevice = ref<"desktop" | "mobile">("desktop");
const previewData = ref<Record<string, any>>({});
const vueformSchemaJson = ref("");
const vueformJsonError = ref("");

const componentData = ref<
  LibraryComponent & {
    field_schema: {
      version?: string;
      type?: string;
      fields: (FieldDef & { optionsStr?: string })[];
      groups?: FieldGroupStyle[];
    };
  }
>({
  name: "",
  code: "",
  description: "",
  section_type: "form",
  field_schema: { version: "1.0", fields: [], groups: [] },
} as any);

// ─── Field groups (colored-background panels) ──────────────────────────────

const groupOptions = computed(() => [
  { label: "— None —", value: null },
  ...(componentData.value.field_schema.groups ?? []).map((g) => ({
    label: g.label || g.key,
    value: g.key,
  })),
]);

const addGroup = () => {
  if (!componentData.value.field_schema.groups) componentData.value.field_schema.groups = [];
  componentData.value.field_schema.groups.push({
    key: `group_${genUid()}`,
    label: "New Group",
    background: "#f0f9ff",
    borderColor: "#bae6fd",
  });
};

const removeGroup = (key: string) => {
  componentData.value.field_schema.groups = (componentData.value.field_schema.groups ?? []).filter(
    (g) => g.key !== key,
  );
};

// ─── Preview schema ───────────────────────────────────────────────────────────

const vueformPreviewSchema = computed(() => {
  try {
    const parsed = JSON.parse(vueformSchemaJson.value || "{}");
    return parsed.schema ?? parsed;
  } catch {
    return {};
  }
});

const handleVueformJsonChange = (val: string) => {
  vueformSchemaJson.value = val;
  try {
    componentData.value.field_schema = JSON.parse(val);
    vueformJsonError.value = "";
  } catch {
    vueformJsonError.value = "Invalid JSON — preview will not update until fixed";
  }
};

// Parses the pasted JS object (single quotes, trailing commas etc.) and re-serialises as JSON
const convertJsToJson = () => {
  try {
    const parsed = JSON5.parse(vueformSchemaJson.value) as Record<string, unknown>;
    const asJson = JSON.stringify(parsed, null, 2);
    handleVueformJsonChange(asJson);
  } catch (e) {
    vueformJsonError.value = `Could not parse as JavaScript: ${(e as Error).message}`;
  }
};

// Build a clean schema without UI-only properties for DynamicForm
const previewSchema = computed(() => {
  const fields = componentData.value.field_schema.fields.map((f) => {
    const clean = { ...f } as FieldDef & { optionsStr?: string };
    if (clean.optionsStr) {
      clean.options = clean.optionsStr
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((v) => ({ label: v, value: v }));
    }
    const { optionsStr: _o, ...rest } = clean;
    return rest as FieldDef;
  });
  return {
    ...componentData.value.field_schema,
    type: componentData.value.section_type === "checkbox_group" ? "checkbox_group" : "form_group",
    fields,
  };
});

// ─── Static options ───────────────────────────────────────────────────────────

const sectionTypes = [
  { label: "Form", value: "form" },
  { label: "Form Group", value: "form_group" },
  { label: "Checkbox Group", value: "checkbox_group" },
  { label: "Repeater", value: "repeater" },
  { label: "Table", value: "table" },
  { label: "Vueform", value: "vueform" },
  { label: "Property Locations", value: "property_locations" },
];

const fieldTypes = [
  { label: "Text", value: "text" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
  { label: "Date", value: "date" },
  { label: "Email", value: "email" },
  { label: "Phone", value: "tel" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Switch", value: "switch" },
  { label: "Select", value: "select" },
  { label: "Radio Group", value: "radio" },
  { label: "Textarea", value: "textarea" },
  { label: "Label (Display Only)", value: "label" },
  { label: "Heading", value: "heading" },
  { label: "Calculated", value: "calculated" },
  { label: "Line Break", value: "break" },
  { label: "Divider (—)", value: "divider" },
  { label: "Vertical Divider (|)", value: "vdivider" },
];

const dashStyleOptions = [
  { label: "Solid", value: "solid" },
  { label: "Dashed", value: "dashed" },
  { label: "Dotted", value: "dotted" },
];

const widthOptions = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => ({
  label: `${n}/12`,
  value: n,
}));
const widthOptionsNullable = [{ label: "— (inherit md)", value: null }, ...widthOptions];
const offsetOptions = [
  { label: "None", value: null },
  ...[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => ({ label: `col ${n}`, value: n })),
];
const maskOptions = [
  { label: "None", value: null },
  { label: "Phone: (999) 999-9999", value: "phone" },
  { label: "Postal Code: A9A 9A9", value: "postal" },
];

const operatorOptions = [
  { label: "Equals", value: "equals" },
  { label: "Not Equals", value: "not_equals" },
  { label: "Is True/Yes", value: "truthy" },
  { label: "Is False/No", value: "falsy" },
];

const requiredIfOperatorOptions = [
  { label: "Equals", value: "equals" },
  { label: "Is True/Yes", value: "truthy" },
  { label: "Is False/No", value: "falsy" },
];

// ─── Category autocomplete ────────────────────────────────────────────────────

const allCategories = ref<string[]>([]);
const categorySuggestions = ref<string[]>([]);

// UI-only open/close state per field — kept out of the draggable array to prevent Sortable duplication
const fieldUiState = ref<Record<string, { showConditions?: boolean; showAdvanced?: boolean }>>({});
const fieldUi = (field: FieldDef) => {
  const uid = (field as any)._uid as string;
  if (!fieldUiState.value[uid]) fieldUiState.value[uid] = {};
  return fieldUiState.value[uid];
};

const filterCategories = (e: { query: string }) => {
  const q = e.query.toLowerCase();
  categorySuggestions.value = allCategories.value.filter((c) => c.toLowerCase().includes(q));
};

// ─── Load ─────────────────────────────────────────────────────────────────────

onMounted(async () => {
  // Load existing categories for autocomplete
  try {
    const res = await commercialWizardApi.getComponents();
    allCategories.value = (res.data as any).categories ?? [];
  } catch {
    /* non-fatal */
  }

  if (isNew.value) return;
  loadingComponent.value = true;
  try {
    const res = await commercialWizardApi.getSectionLibraryItem(Number(componentId.value));
    const raw = res.data as LibraryComponent;
    if (!raw.field_schema) raw.field_schema = { fields: [] };
    if (raw.section_type === "vueform") {
      vueformSchemaJson.value = JSON.stringify(raw.field_schema, null, 2);
    }
    (raw.field_schema.fields ?? []).forEach(
      (f: FieldDef & { optionsStr?: string; _uid?: string }) => {
        if (!f._uid) f._uid = genUid();
        if (Array.isArray(f.options)) {
          f.optionsStr = f.options
            .map((o) => (typeof o === "string" ? o : (o.value ?? o.label ?? "")))
            .join(", ");
        }
      },
    );
    componentData.value = raw as any;
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load component.",
      life: 4000,
    });
    router.push({ name: "admin-component-library" });
  } finally {
    loadingComponent.value = false;
  }
});

// ─── Field management ─────────────────────────────────────────────────────────

const genUid = () => Date.now().toString(36) + Math.random().toString(36).slice(2);

const addField = () => {
  (componentData.value.field_schema.fields as any[]).push({
    _uid: genUid(),
    name: "",
    label: "",
    type: "text",
    required: false,
    md: 12,
  });
};

// Track initialized contenteditable elements to avoid resetting cursor on re-render
const initializedLabels = new WeakSet<HTMLElement>();

const initLabelEl = (el: unknown, field: FieldDef) => {
  if (!el) return;
  const e = el as HTMLElement;
  if (!initializedLabels.has(e)) {
    e.innerHTML = field.label ?? "";
    initializedLabels.add(e);
  }
};

// Uses execCommand so the user sees bold/italic rendered, never raw HTML tags
const wrapLabelTag = (field: FieldDef, command: "bold" | "italic") => {
  document.execCommand(command);
  const el = document.activeElement as HTMLElement;
  if (el?.isContentEditable) field.label = el.innerHTML;
};

const removeField = (idx: number) => {
  componentData.value.field_schema.fields.splice(idx, 1);
};

// Types whose key is never used for storage — stays in sync with field_resolver.py's
// _LAYOUT_ONLY_FIELD_TYPES and schemas.py's FormComponentSchema._LAYOUT_ONLY_FIELD_TYPES.
const LAYOUT_ONLY_TYPES = ["label", "heading", "divider", "vdivider", "break"];
const isLayoutOnly = (type?: string) => LAYOUT_ONLY_TYPES.includes(type ?? "");

// Keys shared by more than one non-layout field — these silently overwrite each
// other's saved value under the same coverage_data key.
const duplicateFieldKeys = computed(() => {
  const counts = new Map<string, number>();
  for (const f of componentData.value.field_schema.fields as FieldDef[]) {
    if (!f.name || isLayoutOnly(f.type)) continue;
    counts.set(f.name, (counts.get(f.name) ?? 0) + 1);
  }
  return new Set([...counts.entries()].filter(([, c]) => c > 1).map(([k]) => k));
});

const autoFillFieldName = (field: FieldDef) => {
  if (!field.name && !isLayoutOnly(field.type)) {
    const plain = (field.label ?? "").replace(/<[^>]*>/g, "");
    const slug = plain
      .toLowerCase()
      .replace(/[^a-z0-9]/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_|_$/g, "");
    field.name = slug;
    field.key = slug;
  }
};

const addCondition = (field: FieldDef) => {
  field.conditional = { field: "", operator: "equals", value: "" };
  fieldUi(field).showConditions = true;
};

const removeCondition = (field: FieldDef) => {
  delete field.conditional;
  fieldUi(field).showConditions = false;
};

// ─── Dependent options helpers ─────────────────────────────────────────────

const setDependentControlField = (field: FieldDef, value: string) => {
  const f = field as any;
  if (!f.dependent_options) f.dependent_options = { control_field: "", map: {} };
  f.dependent_options.control_field = value;
};

const getDependentOptionsJson = (field: FieldDef): string => {
  const dep = (field as any).dependent_options;
  if (!dep?.map) return "";
  try {
    return JSON.stringify(dep.map, null, 2);
  } catch {
    return "";
  }
};

const setDependentOptionsJson = (field: FieldDef, raw: string) => {
  const f = field as any;
  if (!f.dependent_options) f.dependent_options = { control_field: "", map: {} };
  try {
    f.dependent_options.map = JSON.parse(raw);
  } catch {
    /* ignore parse errors while typing */
  }
};

// Layout-only fields (label/heading/divider/etc.) have no storage key — they
// must never be offered as a condition's controlling field.
const getFieldsBeforeIndex = (idx: number) =>
  componentData.value.field_schema.fields
    .slice(0, idx)
    .filter((f) => (f.key || f.name) && !isLayoutOnly(f.type))
    .map((f) => {
      const id = f.key || f.name || "";
      return { label: f.label || id, value: id };
    });

// ─── Save ─────────────────────────────────────────────────────────────────────

const save = async () => {
  if (!componentData.value.name?.trim()) {
    toast.add({
      severity: "warn",
      summary: "Required",
      detail: "Component name is required.",
      life: 3000,
    });
    return;
  }

  if (duplicateFieldKeys.value.size > 0) {
    toast.add({
      severity: "warn",
      summary: "Duplicate field keys",
      detail: `These keys are used by more than one field: ${[...duplicateFieldKeys.value].join(", ")}`,
      life: 5000,
    });
    return;
  }

  if (!componentData.value.code) {
    componentData.value.code =
      "commercial_" + componentData.value.name.toLowerCase().replace(/[^a-z0-9]/g, "_");
  }

  const processedFields = componentData.value.field_schema.fields.map((f) => {
    const clean = { ...f } as FieldDef & { optionsStr?: string; _uid?: string };
    if (clean.optionsStr) {
      clean.options = clean.optionsStr
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((v) => ({ label: v, value: v }));
    }
    delete clean.optionsStr;
    // _uid is kept (not stripped) so the backend can detect field-key renames
    // across saves and cascade them into coverage_data / document templates.
    if (isLayoutOnly(clean.type)) {
      // Layout-only fields are never resolvable — don't persist a stray key.
      clean.name = "";
      (clean as any).key = "";
    } else if (clean.name) {
      // Always keep key in sync with name
      (clean as any).key = clean.name;
    }
    if (clean.conditional && !clean.conditional.operator) clean.conditional.operator = "equals";
    return clean as FieldDef;
  });

  const payload: Partial<LibraryComponent> = {
    name: componentData.value.name,
    code: componentData.value.code,
    ...(componentData.value.display_label
      ? { display_label: componentData.value.display_label }
      : {}),
    ...(componentData.value.category ? { category: componentData.value.category } : {}),
    section_type: componentData.value.section_type ?? "form",
    description: componentData.value.description ?? "",
    field_schema:
      componentData.value.section_type === "vueform"
        ? componentData.value.field_schema
        : {
            ...componentData.value.field_schema,
            type:
              componentData.value.section_type === "checkbox_group"
                ? "checkbox_group"
                : "form_group",
            fields: processedFields,
          },
    default_props: componentData.value.default_props ?? {},
    is_active: componentData.value.is_active !== false,
  };

  saving.value = true;
  try {
    if (isNew.value) {
      const res = await commercialWizardApi.createComponent(payload);
      const created = res.data as LibraryComponent;
      toast.add({
        severity: "success",
        summary: "Created",
        detail: "Component created.",
        life: 2500,
      });
      // Navigate to the edit URL so save works as update from now on
      router.replace({
        name: "admin-component-library-edit",
        params: { componentId: String(created.id) },
      });
    } else {
      await commercialWizardApi.updateComponent(componentData.value.id!, payload);
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: "Component updated.",
        life: 2500,
      });
    }
  } catch (err: unknown) {
    const e = err as {
      response?: { data?: { errors?: unknown; message?: string } };
      message?: string;
    };
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: JSON.stringify(e.response?.data?.errors) || e.message || "Unknown error",
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
};
</script>
