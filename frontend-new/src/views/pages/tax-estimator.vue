<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import axios from 'axios'

// ==================== Interfaces ====================

interface Expenses {
  advertising: number
  insurance: number
  interestBankCharges: number
  professionalFees: number
  officeExpenses: number
  supplies: number
  mealsEntertainment: number
  vehicleFuel: number
  vehicleInsurance: number
  vehicleLicense: number
  vehicleMaintenance: number
  vehicleInterest: number
  vehicleLease: number
  vehicleBusinessPercent: number
  homeHeat: number
  homeElectricity: number
  homeInsurance: number
  homeMaintenance: number
  homeMortgageInterest: number
  homePropertyTax: number
  homeRent: number
  homeOther: number
  homeOfficeBusinessPercent: number
  rent: number
  salariesWages: number
  telephoneUtilities: number
  travel: number
  otherExpenses: number
  cca: number
}

interface TaxBracket {
  max: number
  rate: number
}

interface CPPContributions {
  employee: number
  employer: number
  total: number
  deductible: number
}

interface BudgetItem {
  tax_category_value?: string
  monthly?: Array<{ amount: number | string }>
  projected_annual_total?: number | string
}

interface EarningsSummary {
  total?: number
}

interface EarningsResponse {
  summary?: EarningsSummary
}

interface TaxProfile {
  id?: number
  year?: number
  marital_status?: string
  spouse_income?: number
  number_of_children?: number
  children_under_7?: number
  vehicle_business_percent?: number
  home_office_business_percent?: number
  rrsp_contributions?: number
  childcare_expenses?: number
  medical_expenses?: number
  tuition_fees?: number
  other_income?: number
  tax_installments_paid?: number
  advertising?: number
  insurance?: number
  interest_bank_charges?: number
  professional_fees?: number
  office_expenses?: number
  supplies?: number
  meals_entertainment?: number
  rent?: number
  salaries_wages?: number
  telephone_utilities?: number
  travel?: number
  other_expenses?: number
  cca?: number
  vehicle_fuel?: number
  vehicle_license?: number
  vehicle_maintenance?: number
}

// Personal Information
const taxYear: Ref<number> = ref(2025)
const maritalStatus: Ref<string> = ref('single')
const spouseIncome: Ref<number> = ref(0)
const numberOfChildren: Ref<number> = ref(0)
const childrenUnder7: Ref<number> = ref(0)

// Loading state
const loading: Ref<boolean> = ref(false)
const isProjection: Ref<boolean> = ref(false)

// Business Income
const grossRevenue: Ref<number> = ref(0)
const otherIncome: Ref<number> = ref(0)

// Business Expenses
const expenses: Ref<Expenses> = ref({
  advertising: 0,
  insurance: 0,
  interestBankCharges: 0,
  professionalFees: 0,
  officeExpenses: 0,
  supplies: 0,
  mealsEntertainment: 0, // Will be reduced by 50%
  // Vehicle expenses - breakdown
  vehicleFuel: 0,
  vehicleInsurance: 0,
  vehicleLicense: 0,
  vehicleMaintenance: 0,
  vehicleInterest: 0,
  vehicleLease: 0,
  vehicleBusinessPercent: 0,
  // Home office expenses - breakdown
  homeHeat: 0,
  homeElectricity: 0,
  homeInsurance: 0,
  homeMaintenance: 0,
  homeMortgageInterest: 0,
  homePropertyTax: 0,
  homeRent: 0,
  homeOther: 0,
  homeOfficeBusinessPercent: 0,
  rent: 0,
  salariesWages: 0,
  telephoneUtilities: 0,
  travel: 0,
  otherExpenses: 0,
  cca: 0,
})

// Deductions & Credits
const rrspContributions: Ref<number> = ref(0)
const childcareExpenses: Ref<number> = ref(0)
const medicalExpenses: Ref<number> = ref(0)
const tuitionFees: Ref<number> = ref(0)
const taxInstallmentsPaid: Ref<number> = ref(0)

// Save state
const saveStatus: Ref<string> = ref('')
const profileId: Ref<number | null> = ref(null)
const isLoading: Ref<boolean> = ref(false) // Prevent auto-save during initial load

// 2025 Tax Brackets and Rates
const federalBrackets: TaxBracket[] = [
  { max: 55867, rate: 0.15 },
  { max: 111733, rate: 0.205 },
  { max: 173205, rate: 0.26 },
  { max: 246752, rate: 0.29 },
  { max: Infinity, rate: 0.33 }
]

const ontarioBrackets: TaxBracket[] = [
  { max: 51446, rate: 0.0505 },
  { max: 102894, rate: 0.0915 },
  { max: 150000, rate: 0.1116 },
  { max: 220000, rate: 0.1216 },
  { max: Infinity, rate: 0.1316 }
]

// Tax Credits (2025)
const basicPersonalAmount: number = 15705
const spouseAmount: number = 15705
const eligibleDependantAmount: number = 15705
const childcareLimit7: number = 8000
const childcareLimit16: number = 5000
const medicalExpenseThreshold: number = 2635
const federalTaxCreditRate: number = 0.15
const ontarioBasicPersonalAmount: number = 11865

// CPP Constants
const cppExemption: number = 3500
const cppMaxEarnings: number = 68500
const cppRate: number = 0.0595 // Employee portion
const cppEmployerRate: number = 0.0595 // Employer portion

// Computed: Total vehicle expenses
const totalVehicleExpenses: ComputedRef<number> = computed(() => {
  return expenses.value.vehicleFuel +
    expenses.value.vehicleInsurance +
    expenses.value.vehicleLicense +
    expenses.value.vehicleMaintenance +
    expenses.value.vehicleInterest +
    expenses.value.vehicleLease
})

// Computed: Total home office expenses
const totalHomeOfficeExpenses: ComputedRef<number> = computed(() => {
  return expenses.value.homeHeat +
    expenses.value.homeElectricity +
    expenses.value.homeInsurance +
    expenses.value.homeMaintenance +
    expenses.value.homeMortgageInterest +
    expenses.value.homePropertyTax +
    expenses.value.homeRent +
    expenses.value.homeOther
})

// Computed: Net Business Income
const netBusinessIncome: ComputedRef<number> = computed(() => {
  const totalExpenses = 
    expenses.value.advertising +
    expenses.value.insurance +
    expenses.value.interestBankCharges +
    expenses.value.professionalFees +
    expenses.value.officeExpenses +
    expenses.value.supplies +
    (expenses.value.mealsEntertainment * 0.5) + // 50% rule
    (totalVehicleExpenses.value * (expenses.value.vehicleBusinessPercent / 100)) + // Vehicle expenses from budget
    (totalHomeOfficeExpenses.value * (expenses.value.homeOfficeBusinessPercent / 100)) + // Home expenses from budget
    expenses.value.rent +
    expenses.value.salariesWages +
    expenses.value.telephoneUtilities +
    expenses.value.travel +
    expenses.value.otherExpenses +
    expenses.value.cca

  return Math.max(0, grossRevenue.value - totalExpenses)
})

// Computed: CPP Contributions
const cppContributions: ComputedRef<CPPContributions> = computed(() => {
  const pensionableEarnings = Math.max(0, Math.min(netBusinessIncome.value, cppMaxEarnings) - cppExemption)
  const employeePortion = pensionableEarnings * cppRate
  const employerPortion = pensionableEarnings * cppEmployerRate
  return {
    employee: employeePortion,
    employer: employerPortion,
    total: employeePortion + employerPortion,
    deductible: employerPortion // Employer portion is deductible
  }
})

// Computed: Total Income
const totalIncome: ComputedRef<number> = computed(() => {
  return netBusinessIncome.value + otherIncome.value - cppContributions.value.deductible
})

// Computed: Net Income (after RRSP and childcare expenses)
const netIncome: ComputedRef<number> = computed(() => {
  // Childcare expenses are deducted from total income to get net income
  return Math.max(0, totalIncome.value - rrspContributions.value - childcareExpenses.value)
})

// Computed: Taxable Income
const taxableIncome: ComputedRef<number> = computed(() => {
  return netIncome.value
})

// Calculate progressive tax
const calculateProgressiveTax = (income: number, brackets: TaxBracket[]): number => {
  let tax = 0
  let previousMax = 0
  
  for (const bracket of brackets) {
    const taxableInBracket = Math.min(income, bracket.max) - previousMax
    if (taxableInBracket <= 0) break
    tax += taxableInBracket * bracket.rate
    previousMax = bracket.max
    if (income <= bracket.max) break
  }
  
  return tax
}

// Computed: Federal Tax
const federalTax: ComputedRef<number> = computed(() => {
  return calculateProgressiveTax(taxableIncome.value, federalBrackets)
})

// Computed: Ontario Tax
const ontarioTax: ComputedRef<number> = computed(() => {
  return calculateProgressiveTax(taxableIncome.value, ontarioBrackets)
})

// Computed: Federal Non-Refundable Tax Credits
const federalCredits: ComputedRef<number> = computed(() => {
  let credits = basicPersonalAmount

  // Spouse amount
  if (maritalStatus.value === 'married' && spouseIncome.value < basicPersonalAmount) {
    credits += Math.max(0, spouseAmount - spouseIncome.value)
  }

  // Eligible dependant (single parent)
  if (maritalStatus.value === 'single' && numberOfChildren.value > 0) {
    credits += eligibleDependantAmount
  }

  // CPP employee portion credit
  credits += cppContributions.value.employee / federalTaxCreditRate

  // Tuition
  credits += tuitionFees.value

  // Medical expenses (amount over threshold)
  const medicalThreshold = Math.min(netIncome.value * 0.03, medicalExpenseThreshold)
  credits += Math.max(0, medicalExpenses.value - medicalThreshold)

  return credits * federalTaxCreditRate
})

// Computed: Ontario Non-Refundable Tax Credits
const ontarioCredits: ComputedRef<number> = computed(() => {
  let credits = ontarioBasicPersonalAmount * 0.0505 // Lowest bracket rate
  
  // CPP employee portion
  credits += cppContributions.value.employee * 0.0505

  return credits
})

// Computed: Total Tax Payable
const totalTaxPayable: ComputedRef<number> = computed(() => {
  const federal = Math.max(0, federalTax.value - federalCredits.value + cppContributions.value.total)
  const ontario = Math.max(0, ontarioTax.value - ontarioCredits.value)
  return federal + ontario
})

// Computed: Marginal Tax Rate
const marginalTaxRate: ComputedRef<number> = computed(() => {
  let federalRate = 0.15
  let ontarioRate = 0.0505
  
  for (const bracket of federalBrackets) {
    if (taxableIncome.value <= bracket.max) {
      federalRate = bracket.rate
      break
    }
  }
  
  for (const bracket of ontarioBrackets) {
    if (taxableIncome.value <= bracket.max) {
      ontarioRate = bracket.rate
      break
    }
  }
  
  return (federalRate + ontarioRate) * 100
})

// Computed: Effective Tax Rate
const effectiveTaxRate: ComputedRef<number> = computed(() => {
  if (totalIncome.value === 0) return 0
  return (totalTaxPayable.value / totalIncome.value) * 100
})

// Computed: Quarterly Installments
const quarterlyInstallments: ComputedRef<number> = computed(() => {
  if (totalTaxPayable.value > 3000) {
    return totalTaxPayable.value / 4
  }
  return 0
})

// Computed: Balance Due (tax payable minus installments paid)
const balanceDue: ComputedRef<number> = computed(() => {
  return Math.max(0, totalTaxPayable.value - taxInstallmentsPaid.value)
})

// Computed: Refund Expected (if installments exceed tax)
const refundExpected: ComputedRef<number> = computed(() => {
  if (taxInstallmentsPaid.value > totalTaxPayable.value) {
    return taxInstallmentsPaid.value - totalTaxPayable.value
  }
  return 0
})

// Computed: GST/HST Registration Required
const gstHstRequired: ComputedRef<boolean> = computed(() => {
  return grossRevenue.value > 30000
})

// Computed: Estimated HST
const estimatedHST: ComputedRef<number> = computed(() => {
  if (!gstHstRequired.value) return 0
  // Simplified: 13% of revenue minus 13% of expenses
  const totalExpenses = Object.values(expenses.value).reduce((a, b) => a + b, 0)
  return (grossRevenue.value * 0.13) - (totalExpenses * 0.13)
})

// RRSP Contribution Room
const rrspRoom: ComputedRef<number> = computed(() => {
  return Math.min(netBusinessIncome.value * 0.18, 32490)
})

// Tax category mapping to expense fields
// Maps database tax_category values to expense fields
const taxCategoryMapping: Record<string, keyof Expenses> = {
  'advertising': 'advertising',
  'insurance': 'insurance',
  'interest': 'interestBankCharges',
  'professional': 'professionalFees',
  'office': 'officeExpenses',
  'supplies': 'supplies',
  'meals': 'mealsEntertainment',
  'telephone': 'telephoneUtilities',
  'utilities': 'telephoneUtilities',
  'travel': 'travel',
  'rent': 'rent',
  'other': 'otherExpenses',
  // Vehicle categories - individual fields
  'vehicle_fuel': 'vehicleFuel',
  'vehicle_insurance': 'vehicleInsurance',
  'vehicle_license': 'vehicleLicense',
  'vehicle_maintenance': 'vehicleMaintenance',
  'vehicle_interest': 'vehicleInterest',
  'vehicle_lease': 'vehicleLease',
  // Home office categories - individual fields
  'home_heat': 'homeHeat',
  'home_electricity': 'homeElectricity',
  'home_insurance': 'homeInsurance',
  'home_maintenance': 'homeMaintenance',
  'home_mortgage_interest': 'homeMortgageInterest',
  'home_property_tax': 'homePropertyTax',
  'home_rent': 'homeRent',
  'home_other': 'homeOther'
}

// Load earnings data to populate business income (commission)
const loadEarningsData = async (): Promise<void> => {
  try {
    const response = await axios.get<EarningsResponse>('/api/analytics/earnings', {
      params: { fiscal_year: taxYear.value }
    })
    
    if (response.data && response.data.summary) {
      // Use total commission as gross revenue
      grossRevenue.value = Math.round(response.data.summary.total || 0)
    }
  } catch (error) {
    console.error('Error loading earnings data:', error)
  }
}

// Load budget data with monthly breakdown and projection support
const loadBudgetData = async (): Promise<void> => {
  loading.value = true
  isLoading.value = true
  try {
    // Load earnings first
    await loadEarningsData()
    
    // Try to fetch budget projection (uses prior year if current year incomplete)
    const projectionResponse = await axios.get<{ is_projection?: boolean; budgets?: BudgetItem[] }>(`/api/budgets/projection/${taxYear.value}`)
    
    isProjection.value = projectionResponse.data.is_projection || false
    const budgetItems = projectionResponse.data.budgets || []
    
    
    // Save manual vehicle expenses before resetting
    const manualVehicleExpenses = {
      vehicleFuel: expenses.value.vehicleFuel,
      vehicleLicense: expenses.value.vehicleLicense,
      vehicleMaintenance: expenses.value.vehicleMaintenance
    }
    
    // Reset expenses
    Object.keys(expenses.value).forEach(key => {
      if (key !== 'vehicleBusinessPercent' && key !== 'homeOfficeBusinessPercent') {
        expenses.value[key as keyof Expenses] = 0
      }
    })
    
    // Aggregate by tax category using monthly breakdown
    const categoryTotals: Record<string, number> = {}
    budgetItems.forEach((item: BudgetItem) => {
      const taxCat = item.tax_category_value
      if (!taxCat) return
      
      // Sum monthly amounts
      let annualAmount = 0
      if (item.monthly && Array.isArray(item.monthly)) {
        annualAmount = item.monthly.reduce((sum, m) => sum + parseFloat(String(m.amount || 0)), 0)
      } else if (item.projected_annual_total) {
        annualAmount = parseFloat(String(item.projected_annual_total))
      }
      
      if (!categoryTotals[taxCat]) {
        categoryTotals[taxCat] = 0
      }
      categoryTotals[taxCat] += annualAmount
    })
    
    
    // Map to expense fields (including individual vehicle and home categories)
    // but skip manual vehicle expenses
    Object.keys(categoryTotals).forEach(taxCat => {
      const expenseField = taxCategoryMapping[taxCat]
      if (expenseField && expenses.value.hasOwnProperty(expenseField)) {
        // Don't override manual vehicle expenses from budget
        if (expenseField !== 'vehicleFuel' && 
            expenseField !== 'vehicleLicense' && 
            expenseField !== 'vehicleMaintenance') {
          const amount = categoryTotals[taxCat]
          if (amount !== undefined) {
            expenses.value[expenseField] = Math.round(amount)
          }
        }
      }
    })
    
    
    // Load tax profile for business percentages and operating expenses
    await loadTaxProfile()
    
    // If manual vehicle expenses were saved in tax profile, they will be loaded
    // by loadTaxProfile. If not (i.e., they're 0), use the saved values from before reset
    if (expenses.value.vehicleFuel === 0 && manualVehicleExpenses.vehicleFuel > 0) {
      expenses.value.vehicleFuel = manualVehicleExpenses.vehicleFuel
    }
    if (expenses.value.vehicleLicense === 0 && manualVehicleExpenses.vehicleLicense > 0) {
      expenses.value.vehicleLicense = manualVehicleExpenses.vehicleLicense
    }
    if (expenses.value.vehicleMaintenance === 0 && manualVehicleExpenses.vehicleMaintenance > 0) {
      expenses.value.vehicleMaintenance = manualVehicleExpenses.vehicleMaintenance
    }
    
  } catch (error) {
    console.error('Error loading budget data:', error)
  } finally {
    loading.value = false
    setTimeout(() => {
      isLoading.value = false
    }, 500)
  }
}

// Load tax profile
const loadTaxProfile = async (): Promise<void> => {
  try {
    const response = await axios.get<TaxProfile>('/api/tax-profiles', {
      params: { year: taxYear.value }
    })
    
    
    if (response.data && response.data.id) {
      profileId.value = response.data.id
      maritalStatus.value = response.data.marital_status || 'single'
      spouseIncome.value = response.data.spouse_income || 0
      numberOfChildren.value = response.data.number_of_children || 0
      childrenUnder7.value = response.data.children_under_7 || 0
      expenses.value.vehicleBusinessPercent = response.data.vehicle_business_percent || 0
      expenses.value.homeOfficeBusinessPercent = response.data.home_office_business_percent || 0
      rrspContributions.value = response.data.rrsp_contributions || 0
      childcareExpenses.value = response.data.childcare_expenses || 0
      medicalExpenses.value = response.data.medical_expenses || 0
      tuitionFees.value = response.data.tuition_fees || 0
      otherIncome.value = response.data.other_income || 0
      taxInstallmentsPaid.value = response.data.tax_installments_paid || 0
      // Operating expenses
      expenses.value.advertising = response.data.advertising || 0
      expenses.value.insurance = response.data.insurance || 0
      expenses.value.interestBankCharges = response.data.interest_bank_charges || 0
      expenses.value.professionalFees = response.data.professional_fees || 0
      expenses.value.officeExpenses = response.data.office_expenses || 0
      expenses.value.supplies = response.data.supplies || 0
      expenses.value.mealsEntertainment = response.data.meals_entertainment || 0
      expenses.value.rent = response.data.rent || 0
      expenses.value.salariesWages = response.data.salaries_wages || 0
      expenses.value.telephoneUtilities = response.data.telephone_utilities || 0
      expenses.value.travel = response.data.travel || 0
      expenses.value.otherExpenses = response.data.other_expenses || 0
      expenses.value.cca = response.data.cca || 0
      // Manual vehicle expenses
      expenses.value.vehicleFuel = response.data.vehicle_fuel || 0
      expenses.value.vehicleLicense = response.data.vehicle_license || 0
      expenses.value.vehicleMaintenance = response.data.vehicle_maintenance || 0
    }
  } catch (error) {
    console.error('Error loading tax profile:', error)
  }
}

// Save tax profile
const saveTaxProfile = async (): Promise<void> => {
  // Don't save during initial load
  if (isLoading.value) {
    return
  }
  
  saveStatus.value = 'saving'
  try {
    const profileData: TaxProfile = {
      year: taxYear.value,
      marital_status: maritalStatus.value,
      spouse_income: spouseIncome.value,
      number_of_children: numberOfChildren.value,
      children_under_7: childrenUnder7.value,
      vehicle_business_percent: expenses.value.vehicleBusinessPercent,
      home_office_business_percent: expenses.value.homeOfficeBusinessPercent,
      rrsp_contributions: rrspContributions.value,
      childcare_expenses: childcareExpenses.value,
      medical_expenses: medicalExpenses.value,
      tuition_fees: tuitionFees.value,
      other_income: otherIncome.value,
      tax_installments_paid: taxInstallmentsPaid.value,
      // Operating expenses
      advertising: expenses.value.advertising,
      insurance: expenses.value.insurance,
      interest_bank_charges: expenses.value.interestBankCharges,
      professional_fees: expenses.value.professionalFees,
      office_expenses: expenses.value.officeExpenses,
      supplies: expenses.value.supplies,
      meals_entertainment: expenses.value.mealsEntertainment,
      rent: expenses.value.rent,
      salaries_wages: expenses.value.salariesWages,
      telephone_utilities: expenses.value.telephoneUtilities,
      travel: expenses.value.travel,
      other_expenses: expenses.value.otherExpenses,
      cca: expenses.value.cca,
      // Manual vehicle expenses
      vehicle_fuel: expenses.value.vehicleFuel,
      vehicle_license: expenses.value.vehicleLicense,
      vehicle_maintenance: expenses.value.vehicleMaintenance
    }
    
    
    const response = await axios.post<TaxProfile>('/api/tax-profiles', profileData)
    
    
    if (response.data) {
      profileId.value = response.data.id || null
      saveStatus.value = 'saved'
      setTimeout(() => {
        saveStatus.value = ''
      }, 2000)
    }
  } catch (error) {
    console.error('Error saving tax profile:', error)
    saveStatus.value = 'error'
    setTimeout(() => {
      saveStatus.value = ''
    }, 3000)
  }
}

// Watch for year changes to reload budget data
watch(taxYear, () => {
  loadBudgetData()
})

// Auto-save when important fields change
watch([maritalStatus, spouseIncome, numberOfChildren, childrenUnder7, 
       rrspContributions, childcareExpenses, medicalExpenses, tuitionFees, 
       otherIncome, taxInstallmentsPaid,
       () => expenses.value.vehicleBusinessPercent,
       () => expenses.value.homeOfficeBusinessPercent,
       // Operating expenses
       () => expenses.value.advertising,
       () => expenses.value.insurance,
       () => expenses.value.interestBankCharges,
       () => expenses.value.professionalFees,
       () => expenses.value.officeExpenses,
       () => expenses.value.supplies,
       () => expenses.value.mealsEntertainment,
       () => expenses.value.rent,
       () => expenses.value.salariesWages,
       () => expenses.value.telephoneUtilities,
       () => expenses.value.travel,
       () => expenses.value.otherExpenses,
       () => expenses.value.cca,
       // Manual vehicle expenses
       () => expenses.value.vehicleFuel,
       () => expenses.value.vehicleLicense,
       () => expenses.value.vehicleMaintenance], () => {
  // Don't auto-save during initial load or while already saving
  if (!isLoading.value && saveStatus.value !== 'saving') {
    saveTaxProfile()
  }
}, { deep: true })

// Load budget data on mount
onMounted(() => {
  loadBudgetData()
})
</script>

<template>
  <div>
    <VCard class="mb-4">
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:calculator" class="me-2" />
        Tax Estimator
        <VSpacer />
        <VChip 
          v-if="saveStatus === 'saved'" 
          color="success" 
          size="small" 
          class="me-2"
        >
          <VIcon icon="lucide:check" class="me-1" size="small" />
          Saved
        </VChip>
        <VChip 
          v-else-if="saveStatus === 'saving'" 
          color="info" 
          size="small" 
          class="me-2"
        >
          <VIcon icon="lucide:loader-2" class="me-1 rotating" size="small" />
          Saving...
        </VChip>
        <VChip 
          v-else-if="saveStatus === 'error'" 
          color="error" 
          size="small" 
          class="me-2"
        >
          <VIcon icon="lucide:alert-circle" class="me-1" size="small" />
          Error
        </VChip>
        <VSelect
          v-model="taxYear"
          label="Tax Year"
          :items="[2024, 2025, 2026]"
          density="compact"
          style="max-width: 150px"
          class="me-2"
        />
        <VBtn
          color="primary"
          @click="loadBudgetData"
          :loading="loading"
          prepend-icon="lucide:download"
          class="me-2"
        >
          Load from Budget
        </VBtn>
        <VBtn
          color="success"
          @click="saveTaxProfile"
          :loading="saveStatus === 'saving'"
          prepend-icon="lucide:save"
        >
          Save
        </VBtn>
      </VCardTitle>
      <VCardText>
        <VAlert color="warning" variant="tonal" class="mb-4">
          <strong>Disclaimer:</strong> This is an estimation tool for planning purposes only. 
          It provides reasonable guidelines but is not a substitute for professional tax advice. 
          Consult with a licensed accountant or tax professional for accurate tax filing.
        </VAlert>
        <VAlert color="info" variant="tonal" v-if="loading">
          <strong>Loading budget data...</strong>
        </VAlert>
        <VAlert color="warning" variant="tonal" v-if="isProjection" class="mt-2">
          <VIcon icon="lucide:lightbulb" class="me-2" />
          <strong>Projection Mode:</strong> This year's data is projected based on {{ taxYear - 1 }}. 
          Add actual budget items and expenses to see real numbers.
        </VAlert>
      </VCardText>
    </VCard>

    <VRow>
      <!-- Input Section -->
      <VCol cols="12" md="8">
        <!-- Personal Information -->
        <VCard class="mb-4">
          <VCardTitle>Personal Information</VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VSelect
                  v-model="maritalStatus"
                  label="Marital Status"
                  :items="[
                    { title: 'Single', value: 'single' },
                    { title: 'Married/Common-Law', value: 'married' }
                  ]"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="maritalStatus === 'married'">
                <VTextField
                  v-model.number="spouseIncome"
                  label="Spouse Net Income"
                  type="number"
                  prefix="$"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="numberOfChildren"
                  label="Number of Children (under 18)"
                  type="number"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="numberOfChildren > 0">
                <VTextField
                  v-model.number="childrenUnder7"
                  label="Children Under 7"
                  type="number"
                  :max="numberOfChildren"
                />
              </VCol>
            </VRow>
          </VCardText>
        </VCard>

        <!-- Business Income -->
        <VCard class="mb-4">
          <VCardTitle>Business Income</VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="grossRevenue"
                  label="Gross Business Revenue"
                  type="number"
                  prefix="$"
                  hint="Line 8000 - Total sales/commissions/fees"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="otherIncome"
                  label="Other Income"
                  type="number"
                  prefix="$"
                  hint="Interest, dividends, rental income"
                  persistent-hint
                />
              </VCol>
            </VRow>
          </VCardText>
        </VCard>

        <!-- Business Expenses -->
        <VCard class="mb-4">
          <VCardTitle>Business Expenses (T2125)</VCardTitle>
          <VCardText>
            <VExpansionPanels variant="accordion">
              <!-- Operating Expenses -->
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <VIcon icon="lucide:store" class="me-2" />
                  Operating Expenses
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <VRow>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.advertising"
                        label="Advertising & Promotion"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.insurance"
                        label="Business Insurance"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.interestBankCharges"
                        label="Interest & Bank Charges"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.professionalFees"
                        label="Professional Fees"
                        type="number"
                        prefix="$"
                        hint="Legal, accounting, consulting"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.officeExpenses"
                        label="Office Expenses"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.supplies"
                        label="Supplies"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.telephoneUtilities"
                        label="Telephone & Utilities"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.otherExpenses"
                        label="Other Expenses"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                  </VRow>
                </VExpansionPanelText>
              </VExpansionPanel>

              <!-- Meals & Travel -->
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <VIcon icon="lucide:utensils" class="me-2" />
                  Meals & Travel
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <VRow>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.mealsEntertainment"
                        label="Meals & Entertainment"
                        type="number"
                        prefix="$"
                        hint="50% deductible automatically applied"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.travel"
                        label="Travel Expenses"
                        type="number"
                        prefix="$"
                        hint="Airfare, hotels, transportation"
                        persistent-hint
                      />
                    </VCol>
                  </VRow>
                </VExpansionPanelText>
              </VExpansionPanel>

              <!-- Vehicle Expenses -->
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <VIcon icon="lucide:car" class="me-2" />
                  Vehicle Expenses (Motor Vehicle - T2125)
                  <VSpacer />
                  <VChip size="small" color="primary" v-if="totalVehicleExpenses > 0">
                    ${{ totalVehicleExpenses.toLocaleString() }} • {{ expenses.vehicleBusinessPercent }}% business
                  </VChip>
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <VAlert color="info" variant="tonal" density="compact" class="mb-4">
                    Vehicle expenses are tracked in Budget with "Business Vehicle" categories. Fuel, License, and Maintenance can be manually entered below. Other values auto-load from your budget.
                  </VAlert>
                  
                  <VRow>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleFuel"
                        label="Fuel (Manual Entry)"
                        type="number"
                        prefix="$"
                        hint="Enter actual fuel expenses here"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleInsurance"
                        label="Insurance"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleLicense"
                        label="License & Registration (Manual Entry)"
                        type="number"
                        prefix="$"
                        hint="Enter actual license & registration expenses here"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleMaintenance"
                        label="Maintenance & Repairs (Manual Entry)"
                        type="number"
                        prefix="$"
                        hint="Enter actual maintenance & repair expenses here"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleInterest"
                        label="Interest on Vehicle Loan"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleLease"
                        label="Lease Payments"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12">
                      <VDivider class="my-2" />
                      <div class="text-body-large font-weight-bold mb-2">
                        Total Vehicle Expenses: ${{ totalVehicleExpenses.toLocaleString() }}
                      </div>
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.vehicleBusinessPercent"
                        label="Business Use Percentage"
                        type="number"
                        suffix="%"
                        hint="What % of vehicle use is for business?"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12">
                      <VAlert color="success" density="compact" v-if="totalVehicleExpenses > 0 && expenses.vehicleBusinessPercent > 0">
                        Deductible Amount: ${{ ((totalVehicleExpenses * expenses.vehicleBusinessPercent) / 100).toLocaleString() }}
                      </VAlert>
                    </VCol>
                  </VRow>
                </VExpansionPanelText>
              </VExpansionPanel>

              <!-- Home Office -->
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <VIcon icon="lucide:home" class="me-2" />
                  Home Office Expenses (Business Use of Home - T2125)
                  <VSpacer />
                  <VChip size="small" color="primary" v-if="totalHomeOfficeExpenses > 0">
                    ${{ totalHomeOfficeExpenses.toLocaleString() }} • {{ expenses.homeOfficeBusinessPercent }}% business
                  </VChip>
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <VAlert color="info" variant="tonal" density="compact" class="mb-4">
                    Home office expenses are tracked in Budget with "Business Use of Home" categories. Values auto-load from your budget.
                  </VAlert>
                  <VAlert color="warning" variant="tonal" density="compact" class="mb-4">
                    Must be principal place of business OR used exclusively for business to meet clients regularly
                  </VAlert>
                  
                  <VRow>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeHeat"
                        label="Heat"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeElectricity"
                        label="Electricity"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeInsurance"
                        label="Home Insurance"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeMaintenance"
                        label="Maintenance & Repairs"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeMortgageInterest"
                        label="Mortgage Interest"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homePropertyTax"
                        label="Property Tax"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeRent"
                        label="Rent"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeOther"
                        label="Other Home Expenses"
                        type="number"
                        prefix="$"
                        readonly
                        disabled
                      />
                    </VCol>
                    <VCol cols="12">
                      <VDivider class="my-2" />
                      <div class="text-body-large font-weight-bold mb-2">
                        Total Home Office Expenses: ${{ totalHomeOfficeExpenses.toLocaleString() }}
                      </div>
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.homeOfficeBusinessPercent"
                        label="Business Use Percentage"
                        type="number"
                        suffix="%"
                        hint="What % of home is used for business? (e.g., office sqft / total sqft)"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12">
                      <VAlert color="success" density="compact" v-if="totalHomeOfficeExpenses > 0 && expenses.homeOfficeBusinessPercent > 0">
                        Deductible Amount: ${{ ((totalHomeOfficeExpenses * expenses.homeOfficeBusinessPercent) / 100).toLocaleString() }}
                      </VAlert>
                    </VCol>
                  </VRow>
                </VExpansionPanelText>
              </VExpansionPanel>

              <!-- Other -->
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <VIcon icon="lucide:more-horizontal" class="me-2" />
                  Other Deductions
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <VRow>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.rent"
                        label="Business Premises Rent"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.salariesWages"
                        label="Salaries & Wages"
                        type="number"
                        prefix="$"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model.number="expenses.cca"
                        label="Capital Cost Allowance"
                        type="number"
                        prefix="$"
                        hint="Depreciation of assets"
                        persistent-hint
                      />
                    </VCol>
                  </VRow>
                </VExpansionPanelText>
              </VExpansionPanel>
            </VExpansionPanels>
          </VCardText>
        </VCard>

        <!-- Personal Deductions & Credits -->
        <VCard class="mb-4">
          <VCardTitle>Personal Deductions & Credits</VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="rrspContributions"
                  label="RRSP Contributions"
                  type="number"
                  prefix="$"
                  :hint="`Room: $${rrspRoom.toLocaleString()}`"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12" md="6" v-if="numberOfChildren > 0">
                <VTextField
                  v-model.number="childcareExpenses"
                  label="Child Care Expenses"
                  type="number"
                  prefix="$"
                  :hint="`Max: $${((childrenUnder7 * childcareLimit7) + ((numberOfChildren - childrenUnder7) * childcareLimit16)).toLocaleString()}`"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="medicalExpenses"
                  label="Medical Expenses"
                  type="number"
                  prefix="$"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="tuitionFees"
                  label="Tuition Fees"
                  type="number"
                  prefix="$"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="taxInstallmentsPaid"
                  label="Tax Installments Paid"
                  type="number"
                  prefix="$"
                  hint="Total installments paid for this tax year"
                  persistent-hint
                />
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Results Section -->
      <VCol cols="12" md="4">
        <!-- Tax Summary -->
        <VCard class="mb-4">
          <VCardTitle>Tax Summary</VCardTitle>
          <VCardText>
            <div class="d-flex justify-space-between mb-2">
              <span>Gross Revenue:</span>
              <strong>${{ grossRevenue.toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Net Business Income:</span>
              <strong>${{ netBusinessIncome.toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Total Income:</span>
              <strong>${{ totalIncome.toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2 text-body-small" v-if="rrspContributions > 0">
              <span class="ml-4">Less: RRSP Contributions</span>
              <span>-${{ rrspContributions.toLocaleString() }}</span>
            </div>
            <div class="d-flex justify-space-between mb-2 text-body-small" v-if="childcareExpenses > 0">
              <span class="ml-4">Less: Childcare Expenses</span>
              <span>-${{ childcareExpenses.toLocaleString() }}</span>
            </div>
            <div class="d-flex justify-space-between mb-2" v-if="rrspContributions > 0 || childcareExpenses > 0">
              <span>Net Income:</span>
              <strong>${{ (totalIncome - rrspContributions - childcareExpenses).toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Taxable Income:</span>
              <strong>${{ taxableIncome.toLocaleString() }}</strong>
            </div>
            <VDivider class="my-4" />
            <div class="d-flex justify-space-between mb-2 text-body-small">
              <span>Federal Credits:</span>
              <span>-${{ federalCredits.toLocaleString() }}</span>
            </div>
            <div class="d-flex justify-space-between mb-2 text-body-small" v-if="medicalExpenses > 0">
              <span class="ml-4">• Medical expenses</span>
              <span>${{ Math.max(0, medicalExpenses - Math.min(totalIncome * 0.03, medicalExpenseThreshold)).toLocaleString() }} × 15%</span>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Federal Tax:</span>
              <span>${{ (federalTax - federalCredits).toLocaleString() }}</span>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Ontario Tax:</span>
              <span>${{ (ontarioTax - ontarioCredits).toLocaleString() }}</span>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>CPP Contributions:</span>
              <span>${{ cppContributions.total.toLocaleString() }}</span>
            </div>
            <VDivider class="my-4" />
            <div class="d-flex justify-space-between mb-4">
              <strong>Total Tax Payable:</strong>
              <strong class="text-headline-small text-error">${{ totalTaxPayable.toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Effective Tax Rate:</span>
              <strong>{{ effectiveTaxRate.toFixed(2) }}%</strong>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Marginal Tax Rate:</span>
              <strong>{{ marginalTaxRate.toFixed(2) }}%</strong>
            </div>
          </VCardText>
        </VCard>

        <!-- Quarterly Installments -->
        <VCard class="mb-4" v-if="quarterlyInstallments > 0 || taxInstallmentsPaid > 0">
          <VCardTitle>Tax Installments</VCardTitle>
          <VCardText>
            <VAlert color="warning" variant="tonal" density="compact" class="mb-4" v-if="quarterlyInstallments > 0">
              Tax owing exceeds $3,000 - installments required
            </VAlert>
            <div class="d-flex justify-space-between mb-2" v-if="quarterlyInstallments > 0">
              <strong>Per Quarter:</strong>
              <strong class="text-headline-small">${{ quarterlyInstallments.toLocaleString() }}</strong>
            </div>
            <div class="text-body-small mb-4" v-if="quarterlyInstallments > 0">
              Due: March 15, June 15, Sept 15, Dec 15
            </div>
            <VDivider class="my-4" v-if="taxInstallmentsPaid > 0" />
            <div class="d-flex justify-space-between mb-2" v-if="taxInstallmentsPaid > 0">
              <span>Installments Paid:</span>
              <strong>${{ taxInstallmentsPaid.toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2" v-if="balanceDue > 0">
              <strong>Balance Due:</strong>
              <strong class="text-error">${{ balanceDue.toLocaleString() }}</strong>
            </div>
            <div class="d-flex justify-space-between mb-2" v-if="refundExpected > 0">
              <strong>Refund Expected:</strong>
              <strong class="text-success">${{ refundExpected.toLocaleString() }}</strong>
            </div>
          </VCardText>
        </VCard>

        <!-- GST/HST -->
        <VCard class="mb-4" v-if="gstHstRequired">
          <VCardTitle>GST/HST</VCardTitle>
          <VCardText>
            <VAlert color="info" variant="tonal" density="compact" class="mb-4">
              Revenue exceeds $30,000 - GST/HST registration required
            </VAlert>
            <div class="d-flex justify-space-between mb-2">
              <span>Estimated HST Collected:</span>
              <span>${{ (grossRevenue * 0.13).toLocaleString() }}</span>
            </div>
            <div class="d-flex justify-space-between mb-2">
              <span>Estimated ITC:</span>
              <span>${{ ((grossRevenue * 0.13) - estimatedHST).toLocaleString() }}</span>
            </div>
            <VDivider class="my-2" />
            <div class="d-flex justify-space-between">
              <strong>Net HST Remittance:</strong>
              <strong>${{ estimatedHST.toLocaleString() }}</strong>
            </div>
          </VCardText>
        </VCard>

        <!-- Tax Optimization Tips -->
        <VCard>
          <VCardTitle>Optimization Tips</VCardTitle>
          <VCardText>
            <VList density="compact">
              <VListItem v-if="rrspRoom - rrspContributions > 1000">
                <VListItemTitle class="text-wrap">
                  <VIcon icon="lucide:lightbulb" color="warning" size="small" class="me-1" />
                  Additional RRSP contribution of ${{ (rrspRoom - rrspContributions).toLocaleString() }} 
                  could save ~${{ ((rrspRoom - rrspContributions) * marginalTaxRate / 100).toLocaleString() }}
                </VListItemTitle>
              </VListItem>
              <VListItem v-if="totalVehicleExpenses === 0 && grossRevenue > 50000">
                <VListItemTitle class="text-wrap">
                  <VIcon icon="lucide:car" color="info" size="small" class="me-1" />
                  Consider tracking vehicle expenses if you drive for business
                </VListItemTitle>
              </VListItem>
              <VListItem v-if="totalHomeOfficeExpenses === 0">
                <VListItemTitle class="text-wrap">
                  <VIcon icon="lucide:home" color="info" size="small" class="me-1" />
                  If you work from home, consider claiming home office expenses
                </VListItemTitle>
              </VListItem>
              <VListItem>
                <VListItemTitle class="text-wrap">
                  <VIcon icon="lucide:file-text" color="success" size="small" class="me-1" />
                  Keep all receipts and records for 6 years
                </VListItemTitle>
              </VListItem>
            </VList>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

  </div>
</template>

<style scoped>
@keyframes rotate {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.rotating {
  animation: rotate 1s linear infinite;
}
</style>
