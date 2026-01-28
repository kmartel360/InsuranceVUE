<script setup>
import { ref, computed, onMounted } from 'vue'
import { emailTemplateApi } from '@/services/api'
import VariableReference from '@/components/VariableReference.vue'

const loading = ref(false)
const activeTemplate = ref('renewal')
const showPreview = ref(false)
const showNewTemplateDialog = ref(false)
const showVariableReference = ref(false)
const newTemplateName = ref('')
const newTemplateKey = ref('')
const subjectFieldRef = ref(null)
const bodyFieldRef = ref(null)

// Default templates
const defaultTemplates = {
  renewal: {
    name: 'Renewal Reminder',
    subject: 'Your Policy Renewal - Action Required',
    body: `Dear {client_name},

I hope this message finds you well. I wanted to reach out to you regarding your upcoming policy renewal.

Your policy is scheduled to expire soon, and I want to ensure you have continuous coverage without any gaps. I've been reviewing your account and would like to discuss:

• Your current coverage and any changes in your needs
• Potential discounts or savings opportunities
• Updates to your policy details if needed

Could we schedule a brief call this week to go over your renewal? I'm available at your convenience and want to make sure you have the best coverage at the best rate.

Please reply to this email or give me a call at your earliest convenience.

Thank you for your continued trust in our services.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]`
  },
  crossSellAuto: {
    name: 'Cross-Sell Auto Insurance',
    subject: 'Save More by Bundling Your Auto Insurance',
    body: `Dear {client_name},

I hope you're enjoying your current home insurance coverage with us. I wanted to reach out with an opportunity that could save you money.

Did you know that by bundling your auto insurance with your existing home policy, you could save up to 20% on your premiums?

Benefits of bundling with us:
• Multi-policy discount (typically 15-20% savings)
• Single renewal date for easier management
• One point of contact for all your insurance needs
• Streamlined claims process

I'd love to provide you with a no-obligation quote to show you exactly how much you could save. It only takes a few minutes, and there's no pressure to switch.

Would you be interested in a quick quote comparison? Just reply to this email or give me a call.

Thank you for being a valued client!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]`
  },
  crossSellHome: {
    name: 'Cross-Sell Home Insurance',
    subject: 'Protect Your Home - Special Bundle Discount Available',
    body: `Dear {client_name},

Thank you for trusting us with your auto insurance. I wanted to reach out about an important coverage opportunity for your home.

As one of our valued auto insurance clients, you're eligible for a special bundle discount on home insurance:

• Save up to 20% when you add home insurance
• Comprehensive coverage for your most valuable asset
• One convenient payment and renewal date
• Priority service for bundled clients

Home insurance protects you from:
✓ Fire, theft, and natural disasters
✓ Liability claims from injuries on your property
✓ Additional living expenses if your home becomes uninhabitable
✓ Personal property coverage

I'd be happy to prepare a personalized quote based on your specific needs. There's no obligation, and it typically takes just 10 minutes.

Can I send you a quick quote? Just reply with your home address and approximate home value.

Looking forward to helping you protect what matters most!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]`
  },
  commercial: {
    name: 'Commercial Insurance Review',
    subject: 'Review Your Commercial Insurance Coverage',
    body: `Dear {client_name},

I hope your business is thriving! I'm reaching out to ensure your commercial insurance coverage is keeping pace with your business growth.

As your dedicated insurance advisor, I recommend we review your current policies to make sure you have:

• Adequate liability limits as your business grows
• Coverage for any new equipment or property
• Protection for additional employees or locations
• Competitive rates with proper discounts applied

Business insurance landscape changes frequently, and I want to ensure you're getting:
✓ The most comprehensive coverage
✓ The best possible rates
✓ Protection from emerging risks

Would you have 15 minutes this week for a quick policy review? I can often find savings opportunities or coverage gaps that business owners aren't aware of.

Please let me know a convenient time, or feel free to call me directly.

Thank you for trusting us with your business insurance needs!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]`
  },
  referralRequest: {
    name: 'Referral Request',
    subject: 'Quick Favor - Do You Know Anyone Looking for Insurance?',
    body: `Dear {client_name},

I hope you're doing well and are happy with the insurance coverage we've provided for you!

I'm reaching out to ask for a small favor. As you may know, referrals from satisfied clients like you are the backbone of our business and the highest compliment we can receive.

If you know anyone who might benefit from:
• Better rates on their auto or home insurance
• More comprehensive coverage
• Personalized service from a local agent who cares

I would be grateful if you could introduce us. Whether it's:
→ Family members
→ Friends
→ Colleagues
→ Neighbors

I promise to take excellent care of anyone you refer, just as I've taken care of you.

As a thank you for any referrals that result in a new policy, I'm happy to offer [mention any referral bonus/gift card program you have].

If you'd like to refer someone, just reply to this email with their name and contact info, or have them mention your name when they reach out.

Thank you so much for your continued support and trust!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]`
  }
}

const templates = ref({})

const templateList = computed(() => {
  return Object.keys(templates.value).map(key => {
    const template = templates.value[key]
    // Get icon and color from defaults if available
    const defaultIcon = getTemplateIcon(key)
    return {
      value: key,
      title: template.name,
      icon: defaultIcon.icon,
      color: defaultIcon.color
    }
  })
})

const getTemplateIcon = (key) => {
  const iconMap = {
    renewal: { icon: 'ri-notification-2-line', color: 'warning' },
    crossSellAuto: { icon: 'ri-car-line', color: 'primary' },
    crossSellHome: { icon: 'ri-home-2-line', color: 'success' },
    commercial: { icon: 'ri-building-line', color: 'purple' },
    referralRequest: { icon: 'ri-user-star-line', color: 'info' }
  }
  return iconMap[key] || { icon: 'ri-mail-line', color: 'secondary' }
}

const insertVariable = (variable) => {
  // Insert variable at cursor position in the body textarea
  const textarea = bodyFieldRef.value?.$el?.querySelector('textarea')
  if (textarea) {
    const start = textarea.selectionStart
    const end = textarea.selectionEnd
    const template = templates.value[activeTemplate.value]
    const text = template.body
    
    template.body = text.substring(0, start) + variable + text.substring(end)
    
    // Set cursor position after inserted variable
    setTimeout(() => {
      textarea.focus()
      textarea.setSelectionRange(start + variable.length, start + variable.length)
    }, 0)
  }
}

const loadTemplates = async () => {
  loading.value = true
  try {
    const response = await emailTemplateApi.getAll()
    // Convert array to object keyed by template key
    templates.value = {}
    response.data.data.forEach(template => {
      templates.value[template.key] = template
    })
    
    // Set active template to first available if current one doesn't exist
    if (!templates.value[activeTemplate.value]) {
      const keys = Object.keys(templates.value)
      if (keys.length > 0) {
        activeTemplate.value = keys[0]
      }
    }
  } catch (error) {
    console.error('Error loading templates:', error)
    alert('Error loading templates')
  } finally {
    loading.value = false
  }
}

const saveTemplate = async () => {
  loading.value = true
  try {
    const template = templates.value[activeTemplate.value]
    await emailTemplateApi.update(activeTemplate.value, {
      name: template.name,
      subject: template.subject,
      body: template.body
    })
    alert('Template saved successfully!')
  } catch (error) {
    console.error('Error saving template:', error)
    alert('Error saving template: ' + (error.response?.data?.error || error.message))
  } finally {
    loading.value = false
  }
}

const resetTemplate = async () => {
  const template = templates.value[activeTemplate.value]
  if (!template.is_system) {
    alert('Only system templates can be reset to defaults')
    return
  }
  
  if (confirm('Reset this template to default? This cannot be undone.')) {
    loading.value = true
    try {
      const response = await emailTemplateApi.reset(activeTemplate.value)
      templates.value[activeTemplate.value] = response.data
      alert('Template reset successfully!')
    } catch (error) {
      console.error('Error resetting template:', error)
      alert('Error resetting template: ' + (error.response?.data?.error || error.message))
    } finally {
      loading.value = false
    }
  }
}

const resetAllTemplates = async () => {
  if (confirm('Reset ALL system templates to defaults? This cannot be undone.')) {
    loading.value = true
    try {
      const systemTemplates = Object.entries(templates.value)
        .filter(([key, template]) => template.is_system)
        .map(([key]) => key)
      
      for (const key of systemTemplates) {
        await emailTemplateApi.reset(key)
      }
      
      // Reload all templates
      await loadTemplates()
      alert('All system templates reset successfully!')
    } catch (error) {
      console.error('Error resetting templates:', error)
      alert('Error resetting templates: ' + (error.response?.data?.error || error.message))
    } finally {
      loading.value = false
    }
  }
}

const createNewTemplate = async () => {
  if (!newTemplateKey.value || !newTemplateName.value) {
    alert('Please enter both key and name')
    return
  }
  
  // Check if key already exists
  if (templates.value[newTemplateKey.value]) {
    alert('A template with this key already exists')
    return
  }
  
  loading.value = true
  try {
    const response = await emailTemplateApi.create({
      key: newTemplateKey.value,
      name: newTemplateName.value,
      subject: 'New Template Subject',
      body: 'Enter your email template body here.\n\nYou can use variables like {client_name}, {first_name}, etc.'
    })
    
    // Add to templates
    templates.value[response.data.key] = response.data
    
    // Switch to new template
    activeTemplate.value = response.data.key
    
    // Reset dialog
    showNewTemplateDialog.value = false
    newTemplateKey.value = ''
    newTemplateName.value = ''
    
    alert('Template created successfully!')
  } catch (error) {
    console.error('Error creating template:', error)
    alert('Error creating template: ' + (error.response?.data?.error || error.message))
  } finally {
    loading.value = false
  }
}

const deleteTemplate = async () => {
  if (Object.keys(templates.value).length === 1) {
    alert('Cannot delete the last template')
    return
  }
  
  const template = templates.value[activeTemplate.value]
  if (template.is_system) {
    alert('Cannot delete system templates')
    return
  }
  
  if (confirm(`Delete template "${template.name}"? This cannot be undone.`)) {
    loading.value = true
    try {
      await emailTemplateApi.delete(activeTemplate.value)
      
      // Remove from local templates
      delete templates.value[activeTemplate.value]
      
      // Switch to first available template
      activeTemplate.value = Object.keys(templates.value)[0]
      
      alert('Template deleted successfully!')
    } catch (error) {
      console.error('Error deleting template:', error)
      alert('Error deleting template: ' + (error.response?.data?.error || error.message))
    } finally {
      loading.value = false
    }
  }
}

const previewSampleText = ref('')
const previewSubjectText = ref('')

const generatePreview = async () => {
  loading.value = true
  try {
    const response = await emailTemplateApi.preview(activeTemplate.value, {
      use_sample_data: true
    })
    
    previewSubjectText.value = response.data.subject
    previewSampleText.value = response.data.body
    showPreview.value = true
  } catch (error) {
    console.error('Error generating preview:', error)
    alert('Error generating preview: ' + (error.response?.data?.error || error.message))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadTemplates()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div>
          <VIcon icon="ri-mail-settings-line" class="me-2" />
          Email Templates
        </div>
        <div class="d-flex gap-2">
          <VBtn
            color="success"
            variant="outlined"
            prepend-icon="ri-add-line"
            @click="showNewTemplateDialog = true"
          >
            New Template
          </VBtn>
          <VBtn
            color="warning"
            variant="outlined"
            prepend-icon="ri-restart-line"
            @click="resetAllTemplates"
          >
            Reset All
          </VBtn>
          <VBtn
            color="primary"
            prepend-icon="ri-save-line"
            @click="saveTemplate"
            :loading="loading"
          >
            Save Current Template
          </VBtn>
        </div>
      </VCardTitle>
      
      <VCardText>
        <VRow>
          <!-- Template Selection Sidebar -->
          <VCol cols="12" md="3">
            <div class="text-subtitle-2 mb-3">Select Template</div>
            <VList>
              <VListItem
                v-for="template in templateList"
                :key="template.value"
                :active="activeTemplate === template.value"
                :prepend-icon="template.icon"
                :title="template.title"
                :color="template.color"
                @click="activeTemplate = template.value"
              />
            </VList>
            
            <VDivider class="my-4" />
            
            <div class="d-flex align-center justify-space-between mb-3">
              <div class="text-subtitle-2">Available Variables</div>
            </div>
            
            <VBtn
              block
              color="primary"
              variant="outlined"
              prepend-icon="ri-code-s-slash-line"
              @click="showVariableReference = true"
            >
              View All Variables
            </VBtn>
            
            <div class="text-caption text-medium-emphasis mt-3">
              Click to see all available variables from Client, Policy, and Insurance Company models.
            </div>
          </VCol>
          
          <!-- Template Editor -->
          <VCol cols="12" md="9">
            <VCard v-if="templates[activeTemplate]" flat border>
              <VCardTitle class="d-flex align-center justify-space-between">
                <div>{{ templates[activeTemplate].name }}</div>
                <div class="d-flex gap-2">
                  <VBtn
                    v-if="!templates[activeTemplate].is_system"
                    color="error"
                    variant="outlined"
                    size="small"
                    prepend-icon="ri-delete-bin-line"
                    @click="deleteTemplate"
                  >
                    Delete
                  </VBtn>
                  <VBtn
                    color="info"
                    variant="outlined"
                    prepend-icon="ri-eye-line"
                    @click="generatePreview"
                  >
                    Preview
                  </VBtn>
                  <VBtn
                    v-if="templates[activeTemplate].is_system"
                    color="warning"
                    variant="outlined"
                    prepend-icon="ri-restart-line"
                    @click="resetTemplate"
                  >
                    Reset
                  </VBtn>
                  <VBtn
                    color="primary"
                    prepend-icon="ri-save-line"
                    @click="saveTemplate"
                    :loading="loading"
                  >
                    Save
                  </VBtn>
                </div>
              </VCardTitle>
              
              <VCardText>
                <VTextField
                  ref="subjectFieldRef"
                  v-model="templates[activeTemplate].subject"
                  label="Email Subject"
                  variant="outlined"
                  class="mb-4"
                />
                
                <div class="d-flex align-center justify-space-between mb-2">
                  <label class="text-body-2 text-medium-emphasis">Email Body</label>
                  <VBtn
                    size="small"
                    variant="outlined"
                    prepend-icon="ri-code-s-slash-line"
                    @click="showVariableReference = true"
                  >
                    Insert Variable
                  </VBtn>
                </div>
                
                <VTextarea
                  ref="bodyFieldRef"
                  v-model="templates[activeTemplate].body"
                  variant="outlined"
                  rows="20"
                  hint="Use variables like {client_name}, {first_name}, etc. to personalize emails. Click 'Insert Variable' to see all available options."
                  persistent-hint
                />
              </VCardText>
            </VCard>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>
    
    <!-- Preview Dialog -->
    <VDialog v-model="showPreview" max-width="800">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div>
            <VIcon icon="ri-eye-line" class="me-2" />
            Preview with Sample Data
          </div>
          <VBtn
            icon
            variant="text"
            @click="showPreview = false"
          >
            <VIcon icon="ri-close-line" />
          </VBtn>
        </VCardTitle>
        
        <VCardText>
          <div class="mb-4">
            <div class="text-subtitle-2 mb-2">Subject:</div>
            <div class="pa-3 bg-surface-variant rounded">
              {{ previewSubjectText }}
            </div>
          </div>
          
          <div>
            <div class="text-subtitle-2 mb-2">Body:</div>
            <div class="pa-3 bg-surface-variant rounded" style="white-space: pre-wrap; font-family: monospace;">{{ previewSampleText }}</div>
          </div>
        </VCardText>
        
        <VCardActions>
          <VSpacer />
          <VBtn @click="showPreview = false">Close</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
    
    <!-- New Template Dialog -->
    <VDialog v-model="showNewTemplateDialog" max-width="600">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div>
            <VIcon icon="ri-add-line" class="me-2" />
            Create New Template
          </div>
          <VBtn
            icon
            variant="text"
            @click="showNewTemplateDialog = false"
          >
            <VIcon icon="ri-close-line" />
          </VBtn>
        </VCardTitle>
        
        <VCardText>
          <VTextField
            v-model="newTemplateKey"
            label="Template Key"
            placeholder="e.g., customTemplate1"
            hint="Unique identifier (no spaces, use camelCase)"
            persistent-hint
            class="mb-4"
          />
          
          <VTextField
            v-model="newTemplateName"
            label="Template Name"
            placeholder="e.g., Custom Follow-Up Email"
            hint="Display name for the template"
            persistent-hint
          />
        </VCardText>
        
        <VCardActions>
          <VSpacer />
          <VBtn
            @click="showNewTemplateDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="success"
            @click="createNewTemplate"
          >
            Create
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
    
    <!-- Variable Reference Dialog -->
    <VariableReference
      v-model="showVariableReference"
      @insert="insertVariable"
    />
  </div>
</template>
