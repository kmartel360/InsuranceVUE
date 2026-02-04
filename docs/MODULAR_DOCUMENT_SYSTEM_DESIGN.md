# Modular Document Generation System - Design Document

**Created**: February 3, 2026  
**Status**: Design Phase  
**Goal**: Transform hardcoded template system into flexible, component-based document generation

---

## Executive Summary

Replace the current hardcoded template approach with a **pick-and-choose component system** where:
- ✅ Templates can be uploaded dynamically
- ✅ Components/sections are reusable across application types
- ✅ Coverage sections are optional and configurable
- ✅ Tags/placeholders work automatically
- ✅ No code changes needed for new application types
- ✅ Current implementation remains intact during development

---

## Current System Analysis

### Current Architecture
```
Hardcoded Approach:
┌─────────────────────────────────────────────────────┐
│ ApplicationWizard.vue                                │
│  - Hardcoded 8 steps                                 │
│  - Step1Business, Step2Operations, etc.             │
│  - Specific to "contractor_with_location" type      │
└─────────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────────┐
│ CommercialApplicationGenerator (Python)              │
│  - if application_type == 'contractor_with_location' │
│  - Hardcoded method: _build_contractor_with_...()   │
│  - 477 lines of document building code              │
│  - Fixed template path                               │
└─────────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────────┐
│ Fixed Template File                                  │
│  - APPLICATION - Contractors (With...) TEMPLATE.docx │
│  - Fixed placeholders                                │
└─────────────────────────────────────────────────────┘
```

### Problems with Current Approach
1. **Rigid**: Each application type needs custom code (477 lines per type)
2. **Not Reusable**: "Operations" section duplicated across types
3. **Template Locked**: Can't swap templates without code changes
4. **Maintenance Burden**: New application type = new Step components + Python build method
5. **No Flexibility**: Can't skip sections or choose coverages dynamically

---

## New System Design

### Conceptual Architecture (Hierarchical Structure)
```
Application Type (Top Level)
│
├─ Component: "Operations & Revenue" (Wizard Step)
│   ├─ Section: Revenue Breakdown Table (10 rows)
│   ├─ Section: Subcontracting Details Form
│   ├─ Section: Experience Fields
│   └─ Section: Safety Program Questionnaire
│
├─ Component: "Coverage Schedule" (Wizard Step)
│   ├─ Section: Property Coverage Form
│   │   ├─ Field: Limit Selector (currency)
│   │   ├─ Field: Deductible Selector
│   │   └─ Field: Perils Checklist
│   ├─ Section: Liability Coverage Form
│   │   ├─ Field: CGL Limit Selector
│   │   ├─ Field: Additional Insureds Table
│   │   └─ Field: Endorsement Checklist
│   └─ Section: Crime Coverage Form
│       ├─ Field: Coverage Type Selector
│       └─ Field: Limit Selector
│
└─ Component: "Location & Premises" (Wizard Step)
    ├─ Section: Address Form
    ├─ Section: Building Details Form
    ├─ Section: Protection Systems Checklist
    └─ Section: Building Updates Timeline

Section Reusability Example:
┌──────────────────────────────────────────────────┐
│ Section: "Address Form"                           │
│  - Used in: Business Info, Location, Parties     │
│  - Fields: street, city, province, postal        │
│  - Renders: Standard address input form          │
│  - Template: {{<prefix>_address_*}}               │
└──────────────────────────────────────────────────┘

Data Flow:
Application Type → Components (Steps) → Sections → Fields → Template Placeholders
```

---

## Database Schema Changes

### New Tables

#### 1. `document_templates`
Stores uploadable Word templates.

```sql
CREATE TABLE document_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    category VARCHAR(100),  -- 'commercial_application', 'certificate', 'letter'
    file_path VARCHAR(500) NOT NULL,
    file_size INTEGER,
    mime_type VARCHAR(100),
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    
    -- Template metadata
    placeholder_count INTEGER,  -- Auto-detected placeholder count
    placeholders JSON,  -- List of all {{placeholders}} found in template
    
    -- Audit
    uploaded_by VARCHAR(100),
    uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    -- For versioning templates
    parent_template_id INTEGER,
    FOREIGN KEY (parent_template_id) REFERENCES document_templates(id)
);

CREATE INDEX idx_doc_templates_category ON document_templates(category);
CREATE INDEX idx_doc_templates_active ON document_templates(is_active);
```

#### 2. `application_types`
Defines each commercial application type configuration.

```sql
CREATE TABLE application_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code VARCHAR(100) UNIQUE NOT NULL,  -- 'contractor_with_location'
    name VARCHAR(200) NOT NULL,  -- 'Contractors (With Business Location)'
    description TEXT,
    
    -- Template reference
    template_id INTEGER,
    FOREIGN KEY (template_id) REFERENCES document_templates(id),
    
    -- Component configuration (JSON array of component codes)
    enabled_components JSON NOT NULL,  -- ["business_info", "operations", "location"]
    required_components JSON,  -- ["business_info"] - must be completed
    optional_components JSON,  -- ["high_hazard", "xcu"] - can skip
    
    -- Coverage configuration
    available_coverages JSON,  -- ["property", "liability", "crime", "cyber"]
    default_coverages JSON,  -- ["property", "liability"] - pre-selected
    
    -- UI configuration
    step_order JSON,  -- Custom step ordering if needed
    wizard_config JSON,  -- Custom wizard settings
    
    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_app_types_code ON application_types(code);
CREATE INDEX idx_app_types_active ON application_types(is_active);
```

#### 3. `application_components`
Master library of wizard step components (high-level containers).

```sql
CREATE TABLE application_components (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code VARCHAR(100) UNIQUE NOT NULL,  -- 'operations'
    name VARCHAR(200) NOT NULL,  -- 'Operations & Revenue'
    description TEXT,
    category VARCHAR(100),  -- 'core', 'coverage', 'exposure'
    
    -- Section composition (this component is made up of which sections?)
    section_ids JSON,  -- [1, 2, 3] - references section_library.id
    section_order JSON,  -- Custom ordering if needed
    
    -- Template placeholder mapping (aggregate of all sections)
    placeholder_map JSON,
    
    -- Dependencies
    depends_on_components JSON,
    
    -- UI
    icon VARCHAR(50),
    order_priority INTEGER DEFAULT 100,
    
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_app_components_code ON application_components(code);
CREATE INDEX idx_app_components_category ON application_components(category);
```

#### 4. `section_library`
**Granular, reusable form sections** (the building blocks).

```sql
CREATE TABLE section_library (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code VARCHAR(100) UNIQUE NOT NULL,  -- 'revenue_breakdown_table'
    name VARCHAR(200) NOT NULL,  -- 'Revenue Breakdown Table'
    description TEXT,
    section_type VARCHAR(50),  -- 'form', 'table', 'repeater', 'conditional'
    
    -- Vue component reference
    vue_component_name VARCHAR(200),  -- 'RevenueBreakdownTable' or 'GenericForm'
    
    -- Field schema (defines the data structure)
    field_schema JSON NOT NULL,  -- Fields, validation, props
    
    -- Template placeholder mapping
    placeholder_map JSON,  -- Maps section fields to {{template_tags}}
    
    -- Reusability tracking
    usage_count INTEGER DEFAULT 0,  -- How many components use this?
    used_in_components JSON,  -- ["operations", "financial_summary"]
    
    -- UI config
    icon VARCHAR(50),
    default_props JSON,  -- Default section props
    
    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_sections_code ON section_library(code);
CREATE INDEX idx_sections_type ON section_library(section_type);
```

#### 5. `coverage_types`
Defines available coverage sections (composed of components).

```sql
CREATE TABLE coverage_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code VARCHAR(100) UNIQUE NOT NULL,  -- 'property', 'liability', 'cyber'
    name VARCHAR(200) NOT NULL,  -- 'Property Coverage'
    description TEXT,
    category VARCHAR(100),  -- 'property', 'liability', 'crime'
    
    -- Section composition
    section_ids JSON,  -- [15, 16, 17] - property limit, deductible, perils
    section_order JSON,
    
    -- Template placeholder mapping
    placeholder_map JSON,
    
    -- Business rules
    is_standalone BOOLEAN DEFAULT FALSE,
    requires_coverages JSON,
    conflicts_with JSON,
    
    -- UI
    icon VARCHAR(50),
    order_priority INTEGER DEFAULT 100,
    
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_coverage_types_code ON coverage_types(code);
CREATE INDEX idx_coverage_types_category ON coverage_types(category);
```

#### 6. `component_sections` (Junction Table)
Links components to their section building blocks.

```sql
CREATE TABLE component_sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id INTEGER NOT NULL,
    section_id INTEGER NOT NULL,
    order_position INTEGER DEFAULT 0,
    is_required BOOLEAN DEFAULT FALSE,
    conditional_logic JSON,  -- Show section if condition met
    
    FOREIGN KEY (component_id) REFERENCES application_components(id) ON DELETE CASCADE,
    FOREIGN KEY (section_id) REFERENCES section_library(id),
    UNIQUE(component_id, section_id)
);

CREATE INDEX idx_comp_section_component ON component_sections(component_id);
CREATE INDEX idx_comp_section_section ON component_sections(section_id);
```

### Modified Tables

#### Update `commercial_applications`
```sql
-- Add new columns
ALTER TABLE commercial_applications 
ADD COLUMN application_type_id INTEGER;

ALTER TABLE commercial_applications 
ADD COLUMN template_id INTEGER;

ALTER TABLE commercial_applications 
ADD COLUMN enabled_components JSON;  -- Components user actually filled

ALTER TABLE commercial_applications 
ADD COLUMN enabled_coverages JSON;  -- Coverages user selected

-- Foreign keys
ALTER TABLE commercial_applications 
ADD FOREIGN KEY (application_type_id) REFERENCES application_types(id);

ALTER TABLE commercial_applications 
ADD FOREIGN KEY (template_id) REFERENCES document_templates(id);

-- Keep legacy application_type VARCHAR for backward compatibility
-- But prefer application_type_id going forward
```

---

## Component Architecture

### Component Hierarchy

```
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 1: Application Type                                   │
│  - Defines which components (steps) are included             │
│  - "Contractors (With Location)"                             │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 2: Components (Wizard Steps)                          │
│  - High-level wizard steps                                   │
│  - "Operations & Revenue", "Coverage Schedule"               │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 3: Sections (Building Blocks)                         │
│  - Reusable form sections                                    │
│  - RevenueBreakdownTable, PropertyCoverageForm               │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 4: Fields (Base Elements)                             │
│  - Individual form fields                                    │
│  - Text inputs, selects, checkboxes, currency fields         │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 5: Vuetify Base Components                            │
│  - v-text-field, v-select, v-checkbox, etc.                  │
└─────────────────────────────────────────────────────────────┘
```

### Frontend Components

#### 1. **DynamicWizard.vue** (New)
Master wizard that dynamically builds steps based on application type config.

```vue
<template>
  <v-container>
    <!-- Dynamic Stepper -->
    <v-stepper v-model="currentStep">
      <v-stepper-header>
        <v-stepper-item
          v-for="component in enabledComponents"
          :key="component.code"
          :title="component.name"
          :value="component.order"
        />
      </v-stepper-header>

      <!-- Dynamic Step Content -->
      <v-window v-model="currentStep">
        <v-window-item
          v-for="component in enabledComponents"
          :key="component.code"
        >
          <!-- Render component with all its sections -->
          <ComponentRenderer
            :component="component"
            :sections="getComponentSections(component.id)"
            v-model="formData[component.code]"
          />
        </v-window-item>
      </v-window>
    </v-stepper>

    <!-- Section Picker -->
    <SectionPicker
      :available-sections="optionalSections"
      :enabled-sections="enabledSections"
      @add-section="addSection"
      @remove-section="removeSection"
    />

    <!-- Coverage Selector -->
    <CoverageSelector
      :available-coverages="availableCoverages"
      v-model="selectedCoverages"
    />
  </v-container>
</template>

<script setup>
const getSectionComponents = async (sectionId) => {
  // Fetch components for this section
  const response = await api.get(`/application-sections/${sectionId}/components`)
  return response.data
}
</script>
```

#### 2. **SectionRenderer.vue** (New)
Container that renders a section's components.

```vue
<template>
  <div class="section-renderer">
    <h2 class="text-h5 mb-6">{{ section.name }}</h2>
    
    <!-- Render each component in this section -->
    <div
      v-for="(compConfig, index) in sectionComponents"
      :key="compConfig.component_id"
      class="component-wrapper mb-6"
    >
      <!-- Render the actual component -->
      <component
        :is="getComponentName(compConfig.component_code)"
        v-model="localData[compConfig.component_code]"
        :schema="compConfig.field_schema"
        :props="compConfig.default_props"
        v-if="shouldShowComponent(compConfig)"
      />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
// Import actual component library
import RevenueBreakdownTable from './components/RevenueBreakdownTable.vue'
import SubcontractingDetails from './components/SubcontractingDetails.vue'
import AddressForm from './components/AddressForm.vue'
import PropertyCoverageForm from './components/PropertyCoverageForm.vue'

const componentMap = {
  'revenue_breakdown_table': RevenueBreakdownTable,
  'subcontracting_details': SubcontractingDetails,
  'address_form': AddressForm,
  'property_coverage_form': PropertyCoverageForm,
  // ... all other components
}

const getComponentName = (code) => {
  return componentMap[code] || 'GenericForm'
}

const shouldShowComponent = (compConfig) => {
  if (!compConfig.conditional_logic) return true
  // Evaluate conditional logic
  return evaluateCondition(compConfig.conditional_logic, localData.value)
}
</script>
```

#### 3. **Component Library Examples**

##### RevenueBreakdownTable.vue
```vue
<template>
  <v-card>
    <v-card-title>Revenue Breakdown</v-card-title>
    <v-card-text>
      <v-table>
        <thead>
          <tr>
            <th>Operation</th>
            <th>Gross Annual Revenue</th>
            <th>% of Total</th>
## Example: Component Reusability

### "Limit Selector" Component Usage

```
Component: LimitSelector.vue
├─ Used in Property Coverage
│   ├─ Building Limit
│   ├─ Equipment Limit
│   └─ Stock Limit
├─ Used in Liability Coverage
│   ├─ CGL Limit
│   ├─ Products/Completed Ops Aggregate
│   └─ Umbrella Limit
├─ Used in Crime Coverage
│   ├─ Comprehensive 3D Limit
│   └─ Social Engineering Limit
└─ Used in Cyber Coverage
    └─ Cyber Limit

Props passed differently:
  <LimitSelector label="Building Limit" :min="0" :max="10000000" />
  <LimitSelector label="CGL Limit" :min="1000000" :max="5000000" />
  <LimitSelector label="Cyber Limit" :min="50000" :max="2000000" />
```

### "Revenue Breakdown Table" Component Usage

```
Component: RevenueBreakdownTable.vue
├─ Used in Operations Section (10 rows)
├─ Used in Financial Summary Section (5 rows, totals shown)
└─ Used in Business Analysis Section (with percentage bars)

Props customization:
  <RevenueBreakdownTable :rows="10" :show-totals="false" />
  <RevenueBreakdownTable :rows="5" :show-totals="true" :calculate-percentage="true" />
```

---

## Backend Architecture
        </thead>
        <tbody>
          <tr v-for="(row, index) in localData.rows" :key="index">
            <td>
              <v-text-field
                v-model="row.operation"
                density="compact"
                hide-details
              />
            </td>
            <td>
              <CurrencyField
                v-model="row.revenue"
                density="compact"
                hide-details
              />
            </td>
            <td>{{ calculatePercentage(row.revenue) }}%</td>
          </tr>
        </tbody>
      </v-table>
      <v-btn @click="addRow" prepend-icon="mdi-plus">Add Row</v-btn>
    </v-card-text>
  </v-card>
</template>

<script setup>
// Reusable table component with 10 revenue rows
// Used in: Operations, Financial Summary, Business Analysis
</script>
```

##### PropertyCoverageForm.vue
```vue
<template>
  <v-card>
    <v-card-title>Property Coverage</v-card-title>
    <v-card-text>
      <!-- Composed of smaller components -->
      <LimitSelector
        v-model="localData.building_limit"
        label="Building Limit"
        :min="0"
        :max="10000000"
      />
      
      <LimitSelector
        v-model="localData.equipment_limit"
        label="Equipment Limit"
        :min="0"
        :max="5000000"
      />
      
      <DeductibleSelector
        v-model="localData.deductible"
        :options="[1000, 2500, 5000, 10000]"
      />
      
      <PerilsChecklist
        v-model="localData.perils"
        :available="['Fire', 'Wind', 'Water', 'Theft']"
      />
    </v-card-text>
  </v-card>
</template>

<script setup>
// Property coverage form composed of atomic components
// Each sub-component (LimitSelector, DeductibleSelector) is also reusable
</script>
```

##### LimitSelector.vue (Atomic Component)
```vue
<template>
  <CurrencyField
    v-model="localValue"
    :label="label"
    :min="min"
    :max="max"
    :rules="[
      v => v >= min || `Minimum is ${formatCurrency(min)}`,
      v => v <= max || `Maximum is ${formatCurrency(max)}`
    ]"
  />
</template>

<script setup>
// Ultra-reusable currency limit selector
// Used in: Property, Liability, Crime, Cyber, Umbrella
// Props: label, min, max, default
</script>
```

##### SubcontractingDetails.vue
```vue
<template>
  <v-card>
    <v-card-title>Work Sub-Contracted to Others</v-card-title>
    <v-card-text>
      <v-row>
        <v-col cols="12" md="6">
          <v-text-field
            v-model="localData.percentage"
            label="Percentage Subcontracted"
            type="number"
            suffix="%"
            :rules="[rules.range(0, 100)]"
          />
        </v-col>
        
        <v-col cols="12" md="6">
          <v-switch
            v-model="localData.certificates_required"
            label="Certificates Required?"
          />
        </v-col>
        
        <v-col cols="12" v-if="localData.certificates_required">
          <v-switch
            v-model="localData.policy_limits_verified"
            label="Policy Limits Verified?"
          />
        </v-col>
        
        <v-col cols="12">
          <v-textarea
            v-model="localData.trades_subcontracted"
            label="Trades/Operations Subcontracted"
            rows="3"
          />
        </v-col>
      </v-row>
    </v-card-text>
  </v-card>
</template>

<script setup>
// Reusable subcontracting component
// Used in: Operations, Contractor Details, Risk Assessment
</script>
```

#### 3. **ComponentPicker.vue** (New)
UI for adding/removing optional components.

```vue
<template>
  <v-card class="mt-4">
    <v-card-title>
      <v-icon>mdi-puzzle-plus</v-icon>
      Additional Components
    </v-card-title>
    <v-card-text>
      <v-chip-group column>
        <v-chip
          v-for="component in availableComponents"
          :key="component.code"
          :color="isEnabled(component) ? 'primary' : 'default'"
          @click="toggleComponent(component)"
        >
          <v-icon start>{{ section.icon }}</v-icon>
          {{ section.name }}
        </v-chip>
      </v-chip-group>
    </v-card-text>
  </v-card>
</template>
```

#### 4. **CoverageSelector.vue** (New)
UI for selecting coverage types.

```vue
<template>
  <v-card>
    <v-card-title>Coverage Selection</v-card-title>
    <v-card-text>
      <v-expansion-panels multiple v-model="expandedPanels">
        <v-expansion-panel
          v-for="coverage in availableCoverages"
          :key="coverage.code"
        >
          <v-expansion-panel-title>
            <v-checkbox
              v-model="selectedCoverages"
              :value="coverage.code"
              :label="coverage.name"
              hide-details
              @click.stop
            />
          </v-expansion-panel-title>
          <v-expansion-panel-text>
            <!-- Coverage-specific fields rendered here -->
            <GenericSection
              v-if="isCoverageSelected(coverage.code)"
              v-model="formData.coverages[coverage.code]"
              :schema="coverage.field_schema"
            />
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>
    </v-card-text>
  </v-card>
</template>
```

---

## Backend Architecture

### New Python Modules

#### 1. **app/services/template_engine.py** (New)
Core template processing engine.

```python
class TemplateEngine:
    """
    Dynamic template processor that:
    1. Loads Word templates from database
    2. Extracts all {{placeholders}}
    3. Maps form data to placeholders
    4. Generates final document
    """
    
    def __init__(self, template_id: int):
        self.template = DocumentTemplate.query.get(template_id)
        self.placeholders = self.template.placeholders or []
    
    def extract_placeholders(self, doc_path: str) -> list:
        """Scan Word doc and find all {{placeholder}} tags."""
        doc = Document(doc_path)
        placeholders = set()
        
        # Scan paragraphs
        for para in doc.paragraphs:
            matches = re.findall(r'\{\{([a-zA-Z0-9_\.]+)\}\}', para.text)
            placeholders.update(matches)
        
        # Scan tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    matches = re.findall(r'\{\{([a-zA-Z0-9_\.]+)\}\}', cell.text)
                    placeholders.update(matches)
        
        return sorted(placeholders)
    
    def map_data_to_placeholders(self, form_data: dict) -> dict:
        """
        Map form data to template placeholders.
        Supports nested paths: 'broker_info.name' -> form_data['broker_info']['name']
        """
        mapped = {}
        for placeholder in self.placeholders:
            value = self._get_nested_value(form_data, placeholder)
            mapped[placeholder] = value or '[Not Provided]'
        return mapped
    
    def _get_nested_value(self, data: dict, path: str):
        """Get value from nested dict using dot notation."""
        keys = path.split('.')
        value = data
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
        return value
    
    def fill_template(self, form_data: dict, output_path: str):
        """Generate document by filling template with data."""
        doc = Document(self.template.file_path)
        mapping = self.map_data_to_placeholders(form_data)
        
        # Replace in paragraphs
        for para in doc.paragraphs:
            for placeholder, value in mapping.items():
                if f'{{{{{placeholder}}}}}' in para.text:
                    para.text = para.text.replace(
                        f'{{{{{placeholder}}}}}',
                        str(value)
                    )
        
        # Replace in tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for placeholder, value in mapping.items():
                        if f'{{{{{placeholder}}}}}' in cell.text:
                            cell.text = cell.text.replace(
                                f'{{{{{placeholder}}}}}',
                                str(value)
                            )
        
        doc.save(output_path)
        return output_path
```

#### 2. **app/services/section_processor.py** (New)
Processes section data and validates against schema.

```python
class SectionProcessor:
    """
    Validates and processes section form data.
    """
    
    def __init__(self, section_code: str):
        self.section = ApplicationSection.query.filter_by(code=section_code).first()
        if not self.section:
            raise ValueError(f"Section '{section_code}' not found")
    
    def validate_data(self, data: dict) -> tuple[bool, list]:
        """Validate form data against section schema."""
        schema = self.section.field_schema
        errors = []
        
        # Check required fields
        for field in schema.get('fields', []):
            if field.get('required') and field['name'] not in data:

@api_bp.route('/application-sections/<int:section_id>/components', methods=['GET'])
def get_section_components(section_id):
    """Get all components for a section with their configuration."""
    section = ApplicationSection.query.get_or_404(section_id)
    
    # Get components linked to this section
    component_links = SectionComponent.query.filter_by(
        section_id=section_id
    ).order_by(SectionComponent.order_position).all()
    
    result = []
    for link in component_links:
        component = ComponentLibrary.query.get(link.component_id)
        result.append({
            'component_id': component.id,
            'component_code': component.code,
            'component_name': component.name,
            'vue_component_name': component.vue_component_name,
            'field_schema': component.field_schema,
            'default_props': component.default_props,
            'order_position': link.order_position,
            'is_required': link.is_required,
            'conditional_logic': link.conditional_logic
        })
    
    return jsonify(result)

@api_bp.route('/component-library', methods=['GET'])
def list_components():
    """List all available components in the library."""
    component_type = request.args.get('type')
    
    query = ComponentLibrary.query.filter_by(is_active=True)
    if component_type:
        query = query.filter_by(component_type=component_type)
    
    components = query.all()
    return jsonify([c.to_dict() for c in components])

@api_bp.route('/component-library/<int:id>/usage', methods=['GET'])
def get_component_usage(id):
    """Get where a component is used across sections."""
    component = ComponentLibrary.query.get_or_404(id)
    
    # Find all sections using this component
    links = SectionComponent.query.filter_by(component_id=id).all()
    sections = [ApplicationSection.query.get(link.section_id) for link in links]
     (With Granular Components)

```
Step 1: User selects application type
→ GET /application-types/contractor_with_location
← Returns: { 
    code: "contractor_with_location",
    template_id: 42,
    enabled_sections: [
      { id: 1, code: "operations", name: "Operations & Revenue" },
      { id: 2, code: "coverage", name: "Coverage Schedule" }
    ]
  }

Step 2: Frontend fetches components for each section
→ GET /application-sections/1/components (Operations)
← Returns: [
    {
      component_id: 5,
      component_code: "revenue_breakdown_table",
      vue_component_name: "RevenueBreakdownTable",
      field_schema: { rows: 10, ... },
      order_position: 1
    },
    {
      component_id: 6,
      component_code: "subcontracting_details",
      vue_component_name: "SubcontractingDetails",
      field_schema: { ... },
      order_position: 2
    }
  ]

→ GET /application-sections/2/components (Coverage)
← Returns: [
    {
      component_id: 15,
      component_code: "property_coverage_form",
      vue_component_name: "PropertyCoverageForm",
      field_schema: { ... },
      order_position: 1
    },
    {
      component_id: 16,
      component_code: "liability_coverage_form",
      vue_component_name: "LiabilityCoverageForm",
      field_schema: { ... },
      order_position: 2
    }
  ]

Step 3: Frontend renders DynamicWizard
- Step 1: Operations
  └─ SectionRenderer
      ├─ RevenueBreakdownTable (component)
      │   ├─ 10 rows of operation/revenue inputs
      │   └─ Percentage calculations
      └─ SubcontractingDetails (component)
          ├─ Percentage field
          ├─ Certificate switches
          └─ Trades textarea

- Step 2: Coverage  
  └─ SectionRenderer
      ├─ PropertyCoverageForm (component)
      │   ├─ LimitSelector (building) (atomic)
      │   ├─ LimitSelector (equipment) (atomic)
      │   └─ DeductibleSelector (atomic)
      └─ LiabilityCoverageForm (component)
          ├─ LimitSelector (CGL) (atomic)
          └─ EndorsementChecklist (atomic)

Step 4: User fills form and clicks "Generate"
→ POST /commercial-applications/:id/generate

Step 5: Backend processes
- Loads application with form_data structure:
  {
    operations: {
      revenue_breakdown_table: { rows: [...] },
      subcontracting_details: { percentage: 25, ... }
    },
    coverage: {
      property_coverage_form: {
        building_limit: 500000,
        equipment_limit: 100000,
        deductible: 5000
      },
      liability_coverage_form: { ... }
    }
  }
- Maps nested data to template placeholders
- Generates documenttTemplate.query.filter_by(is_active=True).all()
    return jsonify([t.to_dict() for t in templates])

@api_bp.route('/document-templates', methods=['POST'])
def upload_template():
    """
    Upload new Word template.
    Auto-extracts placeholders.
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    data = request.form
    
    # Save file
    filename = secure_filename(file.filename)
    file_path = os.path.join(app.config['TEMPLATE_UPLOAD_FOLDER'], filename)
    file.save(file_path)
    
    # Extract placeholders
    engine = TemplateEngine(None)
    placeholders = engine.extract_placeholders(file_path)
    
    # Create record
    template = DocumentTemplate(
        name=data.get('name', filename),
        description=data.get('description'),
        category=data.get('category'),
        file_path=file_path,
        file_size=os.path.getsize(file_path),
        mime_type=file.content_type,
        placeholder_count=len(placeholders),
        placeholders=placeholders,
        uploaded_by=data.get('uploaded_by')
    )
    
    db.session.add(template)
    db.session.commit()
    
    return jsonify(template.to_dict()), 201

@api_bp.route('/application-types', methods=['GET'])
def list_application_types():
    """List all application type configurations."""
    types = ApplicationType.query.filter_by(is_active=True).all()
    return jsonify([t.to_dict(include_sections=True) for t in types])

@api_bp.route('/application-sections', methods=['GET'])
def list_sections():
    """List all available sections."""
    sections = ApplicationSection.query.filter_by(is_active=True).all()
    return jsonify([s.to_dict() for s in sections])
```

---

## Data Flow Example

### Creating a New Application

```
Step 1: User selects application type
→ GET /application-types
← Returns: { 
    code: "contractor_with_location",
    template_id: 42,
    enabled_sections: ["business_info", "operations", "location"],
    available_coverages: ["property", "liability", "crime"]
  }

Admin UI → Application Types → New

1. Basic Info:
   - Name: "Contractors (No Business Location)"
   - Code: "contractor_no_location"
   - Description: "For contractors without fixed business premises"

2. Select Template:
   - Upload new template OR
   - Use existing: "APPLICATION - Contractors (No Business Location).docx"

3. Configure Sections (Drag to reorder):
   ☑ Business Information
       ├─ Broker Info Form
       ├─ Insured Details Form
       └─ Policy Info Form
   
   ☑ Operations & Revenue
       ├─ Revenue Breakdown Table (10 rows)
       ├─ Subcontracting Details
       ├─ Experience Fields
       └─ Employee Information
   
   ☐ Location & Premises (UNCHECKED - This is skipped!)
       ├─ Address Form
       ├─ Building Details
       └─ Protection Systems
   
   ☑ Insurance History
       ├─ Current Policies Table
       ├─ Claims History Table
       └─ Declination Questions
   
   ☑ Coverage Schedule
       ├─ Property Coverage Form
       ├─ Liability Coverage Form
       ├─ Crime Coverage Form (optional)
       └─ Cyber Coverage Form (optional)

4. Available Coverages:
   ☑ Property (default)
   ☑ Liability (default)
   ☐ Crime (optional)
   ☐ Cyber (optional)

5. Save → Done!

Result:
- New application type immediately available
- Wizard renders with only selected sections
- Each section shows its configured components
- Template engine maps to correct placeholders
- ZERO code changes needed!
```

---

## Component Composition Examples

### Example 1: "Operations & Revenue" Section

```
Section Configuration:
{
  "code": "operations",
  "name": "Operations & Revenue",
  "components": [
    {
      "component_id": 5,
      "code": "revenue_breakdown_table",
      "order": 1,
      "required": true
    },
    {
      "component_id": 6,
      "code": "subcontracting_details",
      "order": 2,
      "required": false
    },
    {
      "component_id": 7,
      "code": "experience_fields",
      "order": 3,
      "required": true
    },
    {
      "component_id": 8,
      "code": "employee_information",
      "order": 4,
      "required": true,
      "conditional_logic": {
        "show_if": "operations.has_employees === true"
      }
    }
  ]
}
```

### Example 2: "Property Coverage" Component

```
Component Configuration:
{
  "code": "property_coverage_form",
  "name": "Property Coverage",
  "component_type": "form",
  "vue_component_name": "PropertyCoverageForm",
  "composed_of": [
    {
      "component_id": 25,
      "code": "limit_selector",
      "props": { "label": "Building Limit", "min": 0, "max": 10000000 }
    },
    {
      "component_id": 25,  // Same component, different props!
      "code": "limit_selector",
      "props": { "label": "Equipment Limit", "min": 0, "max": 5000000 }
    },
    {
      "component_id": 26,
      "code": "deductible_selector",
      "props": { "options": [1000, 2500, 5000, 10000] }
    },
    {
      "component_id": 27,
      "code": "perils_checklist",
      "props": { "available": ["Fire", "Wind", "Water", "Theft"] }
    }
  ]
}
Step 5: User fills form and clicks "Generate"
→ POST /commercial-applications/:id/generate
  Body: { uploaded_by: "user@example.com" }

Step 6: Backend processes
- Loads application (with form_data)
- Loads template (from application.template_id)
- TemplateEngine extracts placeholders
- Maps form_data to placeholders
- Fills template
- Saves document
- Returns download link
```

---

## Migration Strategy

### Phase 1: Database Setup (Week 1)
1. Create new tables (migrations)
2. Seed data:
   - Upload existing templates to `document_templates`
   - Create `application_types` for existing types
   - Define sections in `application_sections`
   - Define coverages in `coverage_types`

### Phase 2: Backend Implementation (Week 2-3)
1. Implement `TemplateEngine`
2. Implement `SectionProcessor`
3. Create API endpoints for template/section management
4. Update `CommercialApplicationGenerator` to use new engine
5. Add backward compatibility layer (keeps old code working)

### Phase 3: Frontend Implementation (Week 4-5)
1. Create `DynamicWizard.vue`
2. Create `GenericSection.vue`
3. Create `SectionPicker.vue` and `CoverageSelector.vue`
4. Create admin UI for template management
5. Add feature flag: `USE_MODULAR_SYSTEM` (default: false)

### Phase 4: Testing & Validation (Week 6)
1. Test with existing "Contractors (With Location)" type
2. Parallel testing: old wizard vs new wizard
3. Verify generated documents match exactly
4. Test section add/remove functionality
5. Test coverage selection

### Phase 5: Migration & Deprecation (Week 7+)
1. Enable `USE_MODULAR_SYSTEM` for new applications
2. Migrate existing applications (convert `application_type` string to `application_type_id`)
3. Create "Contractors (No Location)" using new system (no code!)
4. Deprecate old wizard components
5. Remove old generator methods

---

## Admin UI Screens

### 1. Template Library
- Upload new Word templates
- View placeholder list for each template
- Edit template metadata
- Versioning support

### 2. Application Type Manager
- Create new application types
- Select template
- Choose enabled sections (drag-and-drop ordering)
- Configure coverage options
- Preview wizard flow

### 3. Section Library
- View all available sections
- Edit section field schemas (JSON editor)
- Test section rendering
- Manage placeholder mappings

### 4. Coverage Library
- Manage coverage types
- Configure dependencies/conflicts
- Edit field schemas

---

## Example: Creating "Contractors (No Location)" - Zero Code!

### Old Way (Current System)
```
1. Create Step5Premises.vue with v-if="applicationType !== 'contractor_no_location'"
2. Add 477 lines to document_generator.py: _build_contractor_no_location_doc()
3. Update ApplicationWizard.vue to handle new type
4. Test all edge cases
5. Deploy code changes
```

### New Way (Modular System)
```
1. Admin UI → Application Types → New
2. Name: "Contractors (No Business Location)"
3. Code: "contractor_no_location"
4. Select Template: (upload or choose existing)
5. Enabled Sections:
   ☑ Business Information
   ☑ Operations & Revenue
   ☐ Location & Premises (UNCHECKED!)
   ☑ Insurance History
   ☑ Coverage Schedule
6. Available Coverages: (same as "With Location")
7. Save
8. Done! No code deployment needed.
```

---

## Benefits

### For Developers
- ✅ No hardcoded build methods (477 lines → 0 lines per type)
- ✅ Reusable components across all applications
- ✅ Faster development (new types in minutes, not days)
- ✅ Easier testing (test sections independently)
- ✅ Better maintainability

### For Users
- ✅ Flexible section selection (skip irrelevant sections)
- ✅ Dynamic coverage options
- ✅ Consistent UX across all application types
- ✅ Faster form completion

### For Business
- ✅ Rapid application type addition (no developer needed!)
- ✅ Template updates without code changes
- ✅ Better adaptability to changing forms
- ✅ Reduced development costs

---

## Technical Considerations

### Template Placeholder Conventions
```
Standard format: {{section.field}}
Examples:
  {{broker_info.name}}
  {{insured_info.address}}
  {{coverage.property.building_limit}}
  {{operations.revenue_breakdown.0.operation}}  # Array index

Special placeholders:
  {{_today}}  → Current date
  {{_app_id}} → Application ID
  {{_client_name}} → Client name
```

### Field Schema Format (JSON)
```json
{
  "fields": [
    {
      "name": "broker_name",
      "type": "text",
      "label": "Broker Name",
      "required": true,
      "cols": 12,
      "md": 6,
      "validation": {
        "minLength": 2,
        "maxLength": 100
      },
      "props": {
        "placeholder": "Enter broker name"
      }
    },
    {
      "name": "province",
      "type": "select",
      "label": "Province",
      "required": true,
      "options": [
        {"value": "ON", "text": "Ontario"},
        {"value": "BC", "text": "British Columbia"}
      ]
    }
  ]
}
```

### Backward Compatibility
- Keep `application_type` VARCHAR field (legacy support)
- Add `application_type_id` INTEGER (new system)
- Old applications work with old generator
- New applications use modular system
- Feature flag controls which system is active

---

## Success Metrics

### Development Efficiency
- **Before**: 2-3 weeks to add new application type (coding + testing)
- **After**: 30 minutes (admin UI configuration only)

### Code Maintainability
- **Before**: 477 lines × N application types
- **After**: 0 lines per type (all in data)

### Template Flexibility
- **Before**: Developer must update code to change template
- **After**: Admin uploads new template, done

### Section Reusability
- **Before**: "Operations" section duplicated 5 times
- **After**: 1 "Operations" section, used everywhere

---

## Next Steps

1. **Review & Approval**: Get stakeholder buy-in on design
2. **Database Migration**: Create schema (Phase 1)
3. **Backend POC**: Build TemplateEngine with one section
4. **Frontend POC**: Build DynamicWizard for one application type
5. **Parallel Testing**: Run old + new system side-by-side
6. **Full Migration**: Complete all phases
7. **Deprecation**: Remove old hardcoded system

---

## Questions to Consider

1. **Template versioning**: How do we handle template updates for existing applications?
2. **Complex logic**: What about sections with complex business logic (e.g., XCU exposure)?
3. **Validation**: How do we handle cross-section validation rules?
4. **Performance**: Will fetching section configs on every page load impact performance?
5. **Admin access**: Who can upload templates and configure application types?

---

## Conclusion

This modular system transforms the commercial application wizard from a **hardcoded, rigid** solution into a **flexible, data-driven** platform. By separating **structure** (sections, coverages) from **content** (form data) and **presentation** (templates), we enable:

- **Zero-code application type creation**
- **Dynamic section and coverage selection**
- **Template uploads without deployments**
- **Maximum reusability and maintainability**

The current implementation remains intact during development, ensuring business continuity while we build the future.

---

**Document Version**: 1.0  
**Last Updated**: February 3, 2026  
**Next Review**: After stakeholder feedback
