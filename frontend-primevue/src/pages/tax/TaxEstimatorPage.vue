<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { policyRewriteAnalyticsApi } from "@/services/policyRewriteAnalyticsApi";
import {
  taxProfileApi,
  budgetProjectionApi,
  type TaxProfile,
  type BudgetProjectionItem,
} from "@/services/budgetApi";

// ─── Interfaces ───────────────────────────────────────────────────────────────

interface Expenses {
  advertising: number;
  insurance: number;
  interestBankCharges: number;
  professionalFees: number;
  officeExpenses: number;
  supplies: number;
  mealsEntertainment: number;
  vehicleFuel: number;
  vehicleInsurance: number;
  vehicleLicense: number;
  vehicleMaintenance: number;
  vehicleInterest: number;
  vehicleLease: number;
  vehicleBusinessPercent: number;
  homeHeat: number;
  homeElectricity: number;
  homeInsurance: number;
  homeMaintenance: number;
  homeMortgageInterest: number;
  homePropertyTax: number;
  homeRent: number;
  homeOther: number;
  homeOfficeBusinessPercent: number;
  rent: number;
  salariesWages: number;
  telephoneUtilities: number;
  travel: number;
  otherExpenses: number;
  cca: number;
}

interface TaxBracket {
  max: number;
  rate: number;
}

// ─── State ────────────────────────────────────────────────────────────────────

const taxYear = ref(2025);
const maritalStatus = ref("single");
const spouseIncome = ref(0);
const numberOfChildren = ref(0);
const childrenUnder7 = ref(0);
// Gates EI premium calculation — self-employed individuals are EI-exempt by
// default. This is UI-only state (not persisted to the tax profile).
const employmentType = ref<"self-employed" | "employee">("self-employed");
const loading = ref(false);
const isProjection = ref(false);
const grossRevenue = ref(0);
const earningsError = ref("");
const otherIncome = ref(0);

const expenses = ref<Expenses>({
  advertising: 0,
  insurance: 0,
  interestBankCharges: 0,
  professionalFees: 0,
  officeExpenses: 0,
  supplies: 0,
  mealsEntertainment: 0,
  vehicleFuel: 0,
  vehicleInsurance: 0,
  vehicleLicense: 0,
  vehicleMaintenance: 0,
  vehicleInterest: 0,
  vehicleLease: 0,
  vehicleBusinessPercent: 0,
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
});

const rrspContributions = ref(0);
const childcareExpenses = ref(0);
const medicalExpenses = ref(0);
const tuitionFees = ref(0);
const taxInstallmentsPaid = ref(0);

const saveStatus = ref<"" | "saving" | "saved" | "error">("");
const profileId = ref<number | null>(null);
const isLoading = ref(false);

// ─── Tax Constants by Year (CRA federal + Ontario, indexed annually) ──────────
// Sources: canada.ca indexation-adjustment tables, CPP/EI contribution-rate
// tables. federalBpa* implement the federal Basic Personal Amount phase-out
// for net income between federalBpaPhaseStart (29% bracket) and
// federalBpaPhaseEnd (33% bracket). federalTaxCreditRate is the lowest federal
// bracket rate (used to convert non-refundable credit amounts into $ tax
// relief) — 2025 uses the CRA's blended 14.5% rate from the mid-year cut.

interface YearTaxConstants {
  federalBrackets: TaxBracket[];
  ontarioBrackets: TaxBracket[];
  federalBpaMax: number;
  federalBpaMin: number;
  federalBpaPhaseStart: number;
  federalBpaPhaseEnd: number;
  federalTaxCreditRate: number;
  ontarioBasicPersonalAmount: number;
  ontarioTaxCreditRate: number;
  medicalExpenseThreshold: number;
  cppExemption: number;
  cppMaxEarnings: number;
  cppRate: number;
  cpp2MaxEarnings: number;
  cpp2Rate: number;
  eiMaxInsurableEarnings: number;
  eiRate: number;
  ontarioSurtaxThreshold1: number;
  ontarioSurtaxThreshold2: number;
  rrspDollarLimit: number;
}

// Ontario surtax rates are fixed in the Income Tax Act and have not changed —
// only the thresholds they apply above are indexed annually (see per-year
// ontarioSurtaxThreshold1/2 above).
const ONTARIO_SURTAX_RATE_1 = 0.2;
const ONTARIO_SURTAX_RATE_2 = 0.36;

const childcareLimit7 = 8000;
const childcareLimit16 = 5000;

const TAX_CONSTANTS_BY_YEAR: Record<number, YearTaxConstants> = {
  2024: {
    federalBrackets: [
      { max: 55867, rate: 0.15 },
      { max: 111733, rate: 0.205 },
      { max: 173205, rate: 0.26 },
      { max: 246752, rate: 0.29 },
      { max: Infinity, rate: 0.33 },
    ],
    ontarioBrackets: [
      { max: 51446, rate: 0.0505 },
      { max: 102894, rate: 0.0915 },
      { max: 150000, rate: 0.1116 },
      { max: 220000, rate: 0.1216 },
      { max: Infinity, rate: 0.1316 },
    ],
    federalBpaMax: 15705,
    federalBpaMin: 14156,
    federalBpaPhaseStart: 173205,
    federalBpaPhaseEnd: 246752,
    federalTaxCreditRate: 0.15,
    ontarioBasicPersonalAmount: 12399,
    ontarioTaxCreditRate: 0.0505,
    medicalExpenseThreshold: 2759,
    cppExemption: 3500,
    cppMaxEarnings: 68500,
    cppRate: 0.0595,
    cpp2MaxEarnings: 73200,
    cpp2Rate: 0.04,
    eiMaxInsurableEarnings: 63200,
    eiRate: 0.0166,
    ontarioSurtaxThreshold1: 5554,
    ontarioSurtaxThreshold2: 7108,
    rrspDollarLimit: 31560,
  },
  2025: {
    federalBrackets: [
      { max: 57375, rate: 0.145 },
      { max: 114750, rate: 0.205 },
      { max: 177882, rate: 0.26 },
      { max: 253414, rate: 0.29 },
      { max: Infinity, rate: 0.33 },
    ],
    ontarioBrackets: [
      { max: 52886, rate: 0.0505 },
      { max: 105775, rate: 0.0915 },
      { max: 150000, rate: 0.1116 },
      { max: 220000, rate: 0.1216 },
      { max: Infinity, rate: 0.1316 },
    ],
    federalBpaMax: 16129,
    federalBpaMin: 14538,
    federalBpaPhaseStart: 177882,
    federalBpaPhaseEnd: 253414,
    federalTaxCreditRate: 0.145,
    ontarioBasicPersonalAmount: 12747,
    ontarioTaxCreditRate: 0.0505,
    medicalExpenseThreshold: 2834,
    cppExemption: 3500,
    cppMaxEarnings: 71300,
    cppRate: 0.0595,
    cpp2MaxEarnings: 81200,
    cpp2Rate: 0.04,
    eiMaxInsurableEarnings: 65700,
    eiRate: 0.0164,
    ontarioSurtaxThreshold1: 5710,
    ontarioSurtaxThreshold2: 7307,
    rrspDollarLimit: 32490,
  },
  2026: {
    federalBrackets: [
      { max: 58523, rate: 0.14 },
      { max: 117045, rate: 0.205 },
      { max: 181440, rate: 0.26 },
      { max: 258482, rate: 0.29 },
      { max: Infinity, rate: 0.33 },
    ],
    ontarioBrackets: [
      { max: 53891, rate: 0.0505 },
      { max: 107785, rate: 0.0915 },
      { max: 150000, rate: 0.1116 },
      { max: 220000, rate: 0.1216 },
      { max: Infinity, rate: 0.1316 },
    ],
    federalBpaMax: 16452,
    federalBpaMin: 14829,
    federalBpaPhaseStart: 181440,
    federalBpaPhaseEnd: 258482,
    federalTaxCreditRate: 0.14,
    ontarioBasicPersonalAmount: 12989,
    ontarioTaxCreditRate: 0.0505,
    medicalExpenseThreshold: 2890,
    cppExemption: 3500,
    cppMaxEarnings: 74600,
    cppRate: 0.0595,
    cpp2MaxEarnings: 85000,
    cpp2Rate: 0.04,
    eiMaxInsurableEarnings: 68900,
    eiRate: 0.0163,
    ontarioSurtaxThreshold1: 5818,
    ontarioSurtaxThreshold2: 7446,
    rrspDollarLimit: 33810,
  },
};

const taxConstants = computed(
  () => TAX_CONSTANTS_BY_YEAR[taxYear.value] ?? TAX_CONSTANTS_BY_YEAR[2026],
);

// ─── Tax Category Mapping ─────────────────────────────────────────────────────

const taxCategoryMapping: Record<string, keyof Expenses> = {
  advertising: "advertising",
  insurance: "insurance",
  interest: "interestBankCharges",
  professional: "professionalFees",
  office: "officeExpenses",
  supplies: "supplies",
  meals: "mealsEntertainment",
  telephone: "telephoneUtilities",
  utilities: "telephoneUtilities",
  travel: "travel",
  rent: "rent",
  other: "otherExpenses",
  vehicle_fuel: "vehicleFuel",
  vehicle_insurance: "vehicleInsurance",
  vehicle_license: "vehicleLicense",
  vehicle_maintenance: "vehicleMaintenance",
  vehicle_interest: "vehicleInterest",
  vehicle_lease: "vehicleLease",
  home_heat: "homeHeat",
  home_electricity: "homeElectricity",
  home_insurance: "homeInsurance",
  home_maintenance: "homeMaintenance",
  home_mortgage_interest: "homeMortgageInterest",
  home_property_tax: "homePropertyTax",
  home_rent: "homeRent",
  home_other: "homeOther",
};

// ─── Computed ─────────────────────────────────────────────────────────────────

const totalVehicleExpenses = computed(() => {
  const e = expenses.value;
  return (
    e.vehicleFuel +
    e.vehicleInsurance +
    e.vehicleLicense +
    e.vehicleMaintenance +
    e.vehicleInterest +
    e.vehicleLease
  );
});

const totalHomeOfficeExpenses = computed(() => {
  const e = expenses.value;
  return (
    e.homeHeat +
    e.homeElectricity +
    e.homeInsurance +
    e.homeMaintenance +
    e.homeMortgageInterest +
    e.homePropertyTax +
    e.homeRent +
    e.homeOther
  );
});

const netBusinessIncome = computed(() => {
  const e = expenses.value;
  const vehicleDeductible = (totalVehicleExpenses.value * e.vehicleBusinessPercent) / 100;
  const homeOfficeDeductible = (totalHomeOfficeExpenses.value * e.homeOfficeBusinessPercent) / 100;
  const mealsDeductible = e.mealsEntertainment * 0.5;

  const totalDeductions =
    e.advertising +
    e.insurance +
    e.interestBankCharges +
    e.professionalFees +
    e.officeExpenses +
    e.supplies +
    mealsDeductible +
    e.rent +
    e.salariesWages +
    e.telephoneUtilities +
    e.travel +
    e.otherExpenses +
    e.cca +
    vehicleDeductible +
    homeOfficeDeductible;

  return Math.max(0, grossRevenue.value - totalDeductions);
});

const cppContributions = computed(() => {
  const c = taxConstants.value;
  const netIncome = netBusinessIncome.value;
  const cppableEarnings = Math.max(0, Math.min(netIncome, c.cppMaxEarnings) - c.cppExemption);
  const employee = Math.round(cppableEarnings * c.cppRate);
  const employer = Math.round(cppableEarnings * c.cppRate);
  return {
    employee,
    employer,
    total: employee + employer,
    deductible: employer,
  };
});

// Second additional CPP contribution (CPP2), in effect since 2024, on earnings
// between the YMPE (cppMaxEarnings) and the higher YAMPE (cpp2MaxEarnings).
// Self-employed individuals remit both the "employee" and "employer" portions,
// mirroring the base CPP treatment above (employer-equivalent half deductible,
// employee-equivalent half a non-refundable credit).
const cpp2Contributions = computed(() => {
  const c = taxConstants.value;
  const netIncome = netBusinessIncome.value;
  const cpp2ableEarnings = Math.max(0, Math.min(netIncome, c.cpp2MaxEarnings) - c.cppMaxEarnings);
  const employee = Math.round(cpp2ableEarnings * c.cpp2Rate);
  const employer = Math.round(cpp2ableEarnings * c.cpp2Rate);
  return {
    employee,
    employer,
    total: employee + employer,
    deductible: employer,
  };
});

// EI premium — only applies when not self-employed (self-employed individuals
// are EI-exempt unless they've separately opted into the special-benefits-only
// program, which isn't modeled here). Premiums are withheld at source by an
// employer, so they are treated as a federal non-refundable credit only (see
// federalCredits below) rather than an amount owing on totalTaxPayable.
const eiPremium = computed(() => {
  if (employmentType.value === "self-employed") return 0;
  const c = taxConstants.value;
  const insurableEarnings = Math.min(netBusinessIncome.value, c.eiMaxInsurableEarnings);
  return Math.round(insurableEarnings * c.eiRate);
});

const totalIncome = computed(
  () =>
    netBusinessIncome.value +
    otherIncome.value -
    cppContributions.value.deductible -
    cpp2Contributions.value.deductible,
);

const netIncome = computed(
  () => totalIncome.value - rrspContributions.value - childcareExpenses.value,
);

const taxableIncome = computed(() => Math.max(0, netIncome.value));

function calculateProgressiveTax(income: number, brackets: TaxBracket[]): number {
  let tax = 0;
  let prev = 0;
  for (const bracket of brackets) {
    if (income <= prev) break;
    const taxable = Math.min(income, bracket.max) - prev;
    tax += taxable * bracket.rate;
    prev = bracket.max;
  }
  return Math.round(tax);
}

const federalTax = computed(() =>
  calculateProgressiveTax(taxableIncome.value, taxConstants.value.federalBrackets),
);
const ontarioTax = computed(() =>
  calculateProgressiveTax(taxableIncome.value, taxConstants.value.ontarioBrackets),
);

// Federal Basic Personal Amount, phased down from the max to the min for net
// income between the 29% and 33% bracket thresholds (CRA enhanced BPA rules).
const federalBasicPersonalAmount = computed(() => {
  const c = taxConstants.value;
  const income = netIncome.value;
  if (income <= c.federalBpaPhaseStart) return c.federalBpaMax;
  if (income >= c.federalBpaPhaseEnd) return c.federalBpaMin;
  const frac = (income - c.federalBpaPhaseStart) / (c.federalBpaPhaseEnd - c.federalBpaPhaseStart);
  return Math.round(c.federalBpaMax - frac * (c.federalBpaMax - c.federalBpaMin));
});

const federalCredits = computed(() => {
  const c = taxConstants.value;
  const bpa = federalBasicPersonalAmount.value;
  // Spouse/eligible-dependant amounts are indexed but do not receive the BPA
  // high-income enhancement, so they use the max BPA rather than the phased value.
  let credits = bpa;
  if (maritalStatus.value === "married" && spouseIncome.value < c.federalBpaMax) {
    credits += c.federalBpaMax - spouseIncome.value;
  }
  if (maritalStatus.value === "single" && numberOfChildren.value > 0) {
    credits += c.federalBpaMax;
  }
  credits += cppContributions.value.employee;
  credits += cpp2Contributions.value.employee;
  credits += eiPremium.value;
  credits += tuitionFees.value;
  const medAboveThreshold = Math.max(
    0,
    medicalExpenses.value - Math.min(totalIncome.value * 0.03, c.medicalExpenseThreshold),
  );
  credits += medAboveThreshold;
  return Math.round(credits * c.federalTaxCreditRate);
});

const ontarioCredits = computed(() => {
  const c = taxConstants.value;
  const basic = c.ontarioBasicPersonalAmount * c.ontarioTaxCreditRate;
  const cpp = cppContributions.value.employee * c.ontarioTaxCreditRate;
  return Math.round(basic + cpp);
});

// Ontario surtax — 20% on Ontario basic tax (after credits) above threshold 1,
// plus an additional 36% above threshold 2 (the two tiers stack).
const ontarioSurtax = computed(() => {
  const c = taxConstants.value;
  const basicOntarioTax = Math.max(0, ontarioTax.value - ontarioCredits.value);
  const tier1 = Math.max(0, basicOntarioTax - c.ontarioSurtaxThreshold1) * ONTARIO_SURTAX_RATE_1;
  const tier2 = Math.max(0, basicOntarioTax - c.ontarioSurtaxThreshold2) * ONTARIO_SURTAX_RATE_2;
  return Math.round(tier1 + tier2);
});

// Ontario Health Premium — a fixed, non-indexed 5-tier schedule (unchanged
// across tax years) capped at $900/year. Not part of YearTaxConstants since it
// doesn't vary by year.
function calculateOntarioHealthPremium(income: number): number {
  if (income <= 20000) return 0;
  if (income <= 36000) return Math.min(300, Math.round((income - 20000) * 0.06));
  if (income <= 48000) return Math.min(450, 300 + Math.round((income - 36000) * 0.06));
  if (income <= 72000) return Math.min(600, 450 + Math.round((income - 48000) * 0.25));
  if (income <= 200000) return Math.min(750, 600 + Math.round((income - 72000) * 0.25));
  return Math.min(900, 750 + Math.round((income - 200000) * 0.25));
}

const ontarioHealthPremium = computed(() => calculateOntarioHealthPremium(taxableIncome.value));

const totalTaxPayable = computed(() => {
  const federal = Math.max(
    0,
    federalTax.value -
      federalCredits.value +
      cppContributions.value.total +
      cpp2Contributions.value.total,
  );
  const ontarioBasic = Math.max(0, ontarioTax.value - ontarioCredits.value);
  const ontario = ontarioBasic + ontarioSurtax.value + ontarioHealthPremium.value;
  return federal + ontario;
});

const marginalTaxRate = computed(() => {
  const c = taxConstants.value;
  const income = taxableIncome.value;
  const federalRate = c.federalBrackets.find((b) => income <= b.max)?.rate ?? 0.33;
  const ontarioRate = c.ontarioBrackets.find((b) => income <= b.max)?.rate ?? 0.1316;
  return (federalRate + ontarioRate) * 100;
});

const effectiveTaxRate = computed(() => {
  if (totalIncome.value <= 0) return 0;
  return (totalTaxPayable.value / totalIncome.value) * 100;
});

const quarterlyInstallments = computed(() =>
  totalTaxPayable.value > 3000 ? Math.round(totalTaxPayable.value / 4) : 0,
);

const balanceDue = computed(() => Math.max(0, totalTaxPayable.value - taxInstallmentsPaid.value));

const refundExpected = computed(() =>
  Math.max(0, taxInstallmentsPaid.value - totalTaxPayable.value),
);

const gstHstRequired = computed(() => grossRevenue.value > 30000);

const estimatedHST = computed(() => {
  const netHST = (grossRevenue.value - netBusinessIncome.value) * 0.13;
  return Math.max(0, Math.round(netHST));
});

const rrspRoom = computed(() =>
  Math.min(Math.round(netBusinessIncome.value * 0.18), taxConstants.value.rrspDollarLimit),
);

const childcareMax = computed(
  () =>
    childrenUnder7.value * childcareLimit7 +
    (numberOfChildren.value - childrenUnder7.value) * childcareLimit16,
);

// ─── Data Loading ──────────────────────────────────────────────────────────────

const loadEarningsData = async (): Promise<void> => {
  earningsError.value = "";
  try {
    const earnings = await policyRewriteAnalyticsApi.getEarnings(taxYear.value);
    grossRevenue.value = earnings.summary.total;
  } catch {
    earningsError.value =
      "Commission income could not be refreshed. Review revenue before using this estimate.";
  }
};

const loadTaxProfile = async (): Promise<void> => {
  try {
    const response = await taxProfileApi.get(taxYear.value);
    const d = response.data;
    if (d?.id) {
      profileId.value = d.id ?? null;
      maritalStatus.value = d.marital_status ?? "single";
      spouseIncome.value = d.spouse_income ?? 0;
      numberOfChildren.value = d.number_of_children ?? 0;
      childrenUnder7.value = d.children_under_7 ?? 0;
      expenses.value.vehicleBusinessPercent = d.vehicle_business_percent ?? 0;
      expenses.value.homeOfficeBusinessPercent = d.home_office_business_percent ?? 0;
      rrspContributions.value = d.rrsp_contributions ?? 0;
      childcareExpenses.value = d.childcare_expenses ?? 0;
      medicalExpenses.value = d.medical_expenses ?? 0;
      tuitionFees.value = d.tuition_fees ?? 0;
      otherIncome.value = d.other_income ?? 0;
      taxInstallmentsPaid.value = d.tax_installments_paid ?? 0;
      expenses.value.advertising = d.advertising ?? 0;
      expenses.value.insurance = d.insurance ?? 0;
      expenses.value.interestBankCharges = d.interest_bank_charges ?? 0;
      expenses.value.professionalFees = d.professional_fees ?? 0;
      expenses.value.officeExpenses = d.office_expenses ?? 0;
      expenses.value.supplies = d.supplies ?? 0;
      expenses.value.mealsEntertainment = d.meals_entertainment ?? 0;
      expenses.value.rent = d.rent ?? 0;
      expenses.value.salariesWages = d.salaries_wages ?? 0;
      expenses.value.telephoneUtilities = d.telephone_utilities ?? 0;
      expenses.value.travel = d.travel ?? 0;
      expenses.value.otherExpenses = d.other_expenses ?? 0;
      expenses.value.cca = d.cca ?? 0;
      expenses.value.vehicleFuel = d.vehicle_fuel ?? 0;
      expenses.value.vehicleLicense = d.vehicle_license ?? 0;
      expenses.value.vehicleMaintenance = d.vehicle_maintenance ?? 0;
    }
  } catch {
    // no profile yet; skip silently
  }
};

const loadBudgetData = async (): Promise<void> => {
  loading.value = true;
  isLoading.value = true;
  try {
    await loadEarningsData();

    const projResponse = await budgetProjectionApi.get(taxYear.value);
    isProjection.value = projResponse.data.is_projection ?? false;
    const budgetItems: BudgetProjectionItem[] = projResponse.data.budgets ?? [];

    const manualVehicle = {
      vehicleFuel: expenses.value.vehicleFuel,
      vehicleLicense: expenses.value.vehicleLicense,
      vehicleMaintenance: expenses.value.vehicleMaintenance,
    };

    // Reset non-percentage expense fields
    const skipKeys = new Set<keyof Expenses>([
      "vehicleBusinessPercent",
      "homeOfficeBusinessPercent",
    ]);
    (Object.keys(expenses.value) as (keyof Expenses)[]).forEach((k) => {
      if (!skipKeys.has(k)) expenses.value[k] = 0;
    });

    const categoryTotals: Record<string, number> = {};
    budgetItems.forEach((item) => {
      const taxCat = item.tax_category_value;
      if (!taxCat) return;
      let annualAmount = 0;
      if (Array.isArray(item.monthly)) {
        annualAmount = item.monthly.reduce((sum, m) => sum + parseFloat(String(m.amount ?? 0)), 0);
      } else if (item.projected_annual_total) {
        annualAmount = parseFloat(String(item.projected_annual_total));
      }
      categoryTotals[taxCat] = (categoryTotals[taxCat] ?? 0) + annualAmount;
    });

    const manualKeys = new Set<keyof Expenses>([
      "vehicleFuel",
      "vehicleLicense",
      "vehicleMaintenance",
    ]);
    Object.keys(categoryTotals).forEach((taxCat) => {
      const field = taxCategoryMapping[taxCat];
      if (field && !manualKeys.has(field)) {
        const amt = categoryTotals[taxCat];
        if (amt !== undefined) expenses.value[field] = Math.round(amt);
      }
    });

    await loadTaxProfile();

    // Restore manual vehicle expenses if profile had none
    if (expenses.value.vehicleFuel === 0 && manualVehicle.vehicleFuel > 0)
      expenses.value.vehicleFuel = manualVehicle.vehicleFuel;
    if (expenses.value.vehicleLicense === 0 && manualVehicle.vehicleLicense > 0)
      expenses.value.vehicleLicense = manualVehicle.vehicleLicense;
    if (expenses.value.vehicleMaintenance === 0 && manualVehicle.vehicleMaintenance > 0)
      expenses.value.vehicleMaintenance = manualVehicle.vehicleMaintenance;
  } catch (err) {
    console.error("Error loading budget data:", err);
  } finally {
    loading.value = false;
    setTimeout(() => {
      isLoading.value = false;
    }, 500);
  }
};

const saveTaxProfile = async (): Promise<void> => {
  if (isLoading.value) return;
  saveStatus.value = "saving";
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
      vehicle_fuel: expenses.value.vehicleFuel,
      vehicle_license: expenses.value.vehicleLicense,
      vehicle_maintenance: expenses.value.vehicleMaintenance,
    };
    const response = await taxProfileApi.save(profileData);
    if (response.data) {
      profileId.value = response.data.id ?? null;
      saveStatus.value = "saved";
      setTimeout(() => {
        saveStatus.value = "";
      }, 2000);
    }
  } catch (err) {
    console.error("Error saving tax profile:", err);
    saveStatus.value = "error";
    setTimeout(() => {
      saveStatus.value = "";
    }, 3000);
  }
};

// ─── Watchers ─────────────────────────────────────────────────────────────────

watch(taxYear, () => {
  loadBudgetData();
});

watch(
  () => ({
    maritalStatus: maritalStatus.value,
    spouseIncome: spouseIncome.value,
    numberOfChildren: numberOfChildren.value,
    childrenUnder7: childrenUnder7.value,
    rrspContributions: rrspContributions.value,
    childcareExpenses: childcareExpenses.value,
    medicalExpenses: medicalExpenses.value,
    tuitionFees: tuitionFees.value,
    otherIncome: otherIncome.value,
    taxInstallmentsPaid: taxInstallmentsPaid.value,
    expenses: { ...expenses.value },
  }),
  () => {
    if (!isLoading.value && saveStatus.value !== "saving") {
      saveTaxProfile();
    }
  },
  { deep: true },
);

onMounted(() => {
  loadBudgetData();
});

// ─── Helpers ──────────────────────────────────────────────────────────────────

const fmt = (n: number) => n.toLocaleString("en-CA", { maximumFractionDigits: 0 });
const fmtPct = (n: number) => n.toFixed(2);

const yearOptions = [2024, 2025, 2026];

const maritalStatusOptions = [
  { label: "Single", value: "single" },
  { label: "Married / Common-Law", value: "married" },
];

const employmentTypeOptions = [
  { label: "Self-Employed (EI exempt)", value: "self-employed" },
  { label: "Not Self-Employed (EI applies)", value: "employee" },
];
</script>

<template>
  <div class="flex flex-col gap-4">
    <!-- ── Header ─────────────────────────────────────────────────────────── -->
    <section class="im-panel overflow-hidden">
      <div class="im-panel-header flex-wrap">
        <div class="flex flex-wrap items-center gap-2">
          <i class="pi pi-calculator text-sm text-surface-400" />
          <h3 class="m-0 text-sm font-semibold tracking-tight text-surface-900">Tax Estimator</h3>
          <span class="text-xs text-surface-500 tabular-nums">&middot; Ontario &middot; {{ taxYear }}</span>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <!-- Save status -->
          <span
            v-if="saveStatus === 'saved'"
            class="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 dark:text-emerald-400"
          >
            <i class="pi pi-check text-[11px]" />
            Saved
          </span>
          <span
            v-else-if="saveStatus === 'saving'"
            class="inline-flex items-center gap-1 text-xs font-semibold text-surface-600"
          >
            <i class="pi pi-spin pi-spinner text-[11px]" />
            Saving…
          </span>
          <span
            v-else-if="saveStatus === 'error'"
            class="inline-flex items-center gap-1 text-xs font-semibold text-red-600"
          >
            <i class="pi pi-exclamation-circle text-[11px]" />
            Save error
          </span>

          <Select v-model="taxYear" :options="yearOptions" size="small" class="w-24" />
          <Button
            label="Load from Budget"
            icon="pi pi-download"
            severity="secondary"
            outlined
            size="small"
            :loading="loading"
            @click="loadBudgetData"
          />
          <Button
            label="Save"
            icon="pi pi-save"
            size="small"
            :loading="saveStatus === 'saving'"
            @click="saveTaxProfile"
          />
        </div>
      </div>

      <div class="p-4 space-y-2.5">
        <Message v-if="earningsError" severity="warn" :closable="false">
          {{ earningsError }}
        </Message>
        <div class="im-alert-bar">
          <span>
            <strong class="font-semibold">Disclaimer:</strong> This is an estimation tool for
            planning purposes only — not a substitute for professional tax advice. Consult a
            licensed accountant for accurate tax filing.
          </span>
        </div>
        <Message v-if="loading" severity="info" :closable="false">
          <strong>Loading budget data…</strong>
        </Message>
        <Message v-if="isProjection" severity="warn" :closable="false">
          <strong>Projection Mode:</strong> This year's data is projected based on
          {{ taxYear - 1 }}. Add actual budget items and expenses to see real numbers.
        </Message>
      </div>
    </section>

    <!-- ── Main Grid ──────────────────────────────────────────────────────── -->
    <div class="grid grid-cols-12 gap-4">
      <!-- ── Left: Input Panels ─────────────────────────────────────────── -->
      <div class="col-span-12 lg:col-span-8 flex flex-col gap-4">
        <!-- Personal Information -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Personal Information
            </h3>
          </div>
          <div class="p-4">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Marital Status</label
                >
                <Select
                  v-model="maritalStatus"
                  :options="maritalStatusOptions"
                  option-label="label"
                  option-value="value"
                  fluid
                />
              </div>
              <div v-if="maritalStatus === 'married'">
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Spouse Net Income</label
                >
                <InputNumber v-model="spouseIncome" prefix="$" :min="0" fluid />
              </div>
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Children Under 18</label
                >
                <InputNumber v-model="numberOfChildren" :min="0" :max="20" fluid />
              </div>
              <div v-if="numberOfChildren > 0">
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Children Under 7</label
                >
                <InputNumber v-model="childrenUnder7" :min="0" :max="numberOfChildren" fluid />
              </div>
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Employment Type (EI)</label
                >
                <Select
                  v-model="employmentType"
                  :options="employmentTypeOptions"
                  option-label="label"
                  option-value="value"
                  fluid
                />
              </div>
            </div>
          </div>
        </section>

        <!-- Business Income -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Business Income
            </h3>
          </div>
          <div class="p-4">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Gross Business Revenue</label
                >
                <InputNumber v-model="grossRevenue" prefix="$" :min="0" fluid />
                <p class="text-xs text-surface-500 mt-1">
                  Line 8000 — Total sales / commissions / fees
                </p>
              </div>
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Other Income</label
                >
                <InputNumber v-model="otherIncome" prefix="$" :min="0" fluid />
                <p class="text-xs text-surface-500 mt-1">Interest, dividends, rental income</p>
              </div>
            </div>
          </div>
        </section>

        <!-- Business Expenses (T2125) -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Business Expenses (T2125)
            </h3>
          </div>
          <div class="p-4">
            <Accordion>
              <!-- Operating Expenses -->
              <AccordionPanel value="operating">
                <AccordionHeader>
                  <div class="flex items-center gap-2">
                    <i class="pi pi-shop" />
                    <span>Operating Expenses</span>
                  </div>
                </AccordionHeader>
                <AccordionContent>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Advertising &amp; Promotion</label
                      >
                      <InputNumber v-model="expenses.advertising" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Business Insurance</label
                      >
                      <InputNumber v-model="expenses.insurance" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Interest &amp; Bank Charges</label
                      >
                      <InputNumber
                        v-model="expenses.interestBankCharges"
                        prefix="$"
                        :min="0"
                        fluid
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Professional Fees</label
                      >
                      <InputNumber v-model="expenses.professionalFees" prefix="$" :min="0" fluid />
                      <p class="text-xs text-surface-500 mt-1">Legal, accounting, consulting</p>
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Office Expenses</label
                      >
                      <InputNumber v-model="expenses.officeExpenses" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Supplies</label
                      >
                      <InputNumber v-model="expenses.supplies" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Telephone &amp; Utilities</label
                      >
                      <InputNumber
                        v-model="expenses.telephoneUtilities"
                        prefix="$"
                        :min="0"
                        fluid
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Other Expenses</label
                      >
                      <InputNumber v-model="expenses.otherExpenses" prefix="$" :min="0" fluid />
                    </div>
                  </div>
                </AccordionContent>
              </AccordionPanel>

              <!-- Meals & Travel -->
              <AccordionPanel value="meals">
                <AccordionHeader>
                  <div class="flex items-center gap-2">
                    <i class="pi pi-car" />
                    <span>Meals &amp; Travel</span>
                  </div>
                </AccordionHeader>
                <AccordionContent>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Meals &amp; Entertainment</label
                      >
                      <InputNumber
                        v-model="expenses.mealsEntertainment"
                        prefix="$"
                        :min="0"
                        fluid
                      />
                      <p class="text-xs text-surface-500 mt-1">
                        50% deductible — applied automatically
                      </p>
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Travel Expenses</label
                      >
                      <InputNumber v-model="expenses.travel" prefix="$" :min="0" fluid />
                      <p class="text-xs text-surface-500 mt-1">Airfare, hotels, transportation</p>
                    </div>
                  </div>
                </AccordionContent>
              </AccordionPanel>

              <!-- Vehicle Expenses -->
              <AccordionPanel value="vehicle">
                <AccordionHeader>
                  <div class="flex items-center justify-between w-full pr-4">
                    <div class="flex items-center gap-2">
                      <i class="pi pi-car" />
                      <span>Vehicle Expenses (Motor Vehicle — T2125)</span>
                    </div>
                    <span
                      v-if="totalVehicleExpenses > 0"
                      class="text-xs font-semibold text-primary"
                    >
                      ${{ fmt(totalVehicleExpenses) }} · {{ expenses.vehicleBusinessPercent }}%
                      business
                    </span>
                  </div>
                </AccordionHeader>
                <AccordionContent>
                  <Message severity="info" :closable="false" class="mb-3 mt-2">
                    Vehicle expenses are tracked in Budget with "Business Vehicle" categories. Fuel,
                    License, and Maintenance can be manually entered below. Other values auto-load
                    from your budget.
                  </Message>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Fuel (Manual Entry)</label
                      >
                      <InputNumber v-model="expenses.vehicleFuel" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Insurance</label
                      >
                      <InputNumber
                        v-model="expenses.vehicleInsurance"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >License &amp; Registration (Manual Entry)</label
                      >
                      <InputNumber v-model="expenses.vehicleLicense" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Maintenance &amp; Repairs (Manual Entry)</label
                      >
                      <InputNumber
                        v-model="expenses.vehicleMaintenance"
                        prefix="$"
                        :min="0"
                        fluid
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Interest on Vehicle Loan</label
                      >
                      <InputNumber
                        v-model="expenses.vehicleInterest"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Lease Payments</label
                      >
                      <InputNumber
                        v-model="expenses.vehicleLease"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                  </div>
                  <Divider />
                  <p class="text-sm font-semibold text-surface-700 mb-3">
                    Total Vehicle Expenses:
                    <span class="text-surface-900">${{ fmt(totalVehicleExpenses) }}</span>
                  </p>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Business Use Percentage</label
                      >
                      <InputNumber
                        v-model="expenses.vehicleBusinessPercent"
                        suffix="%"
                        :min="0"
                        :max="100"
                        fluid
                      />
                      <p class="text-xs text-surface-500 mt-1">
                        What % of vehicle use is for business?
                      </p>
                    </div>
                  </div>
                  <Message
                    v-if="totalVehicleExpenses > 0 && expenses.vehicleBusinessPercent > 0"
                    severity="success"
                    :closable="false"
                    class="mt-3"
                  >
                    Deductible Amount: ${{
                      fmt(
                        Math.round((totalVehicleExpenses * expenses.vehicleBusinessPercent) / 100),
                      )
                    }}
                  </Message>
                </AccordionContent>
              </AccordionPanel>

              <!-- Home Office -->
              <AccordionPanel value="home">
                <AccordionHeader>
                  <div class="flex items-center justify-between w-full pr-4">
                    <div class="flex items-center gap-2">
                      <i class="pi pi-home" />
                      <span>Home Office Expenses (Business Use of Home — T2125)</span>
                    </div>
                    <span
                      v-if="totalHomeOfficeExpenses > 0"
                      class="text-xs font-semibold text-primary"
                    >
                      ${{ fmt(totalHomeOfficeExpenses) }} ·
                      {{ expenses.homeOfficeBusinessPercent }}% business
                    </span>
                  </div>
                </AccordionHeader>
                <AccordionContent>
                  <Message severity="info" :closable="false" class="mb-3 mt-2">
                    Home office expenses are tracked in Budget with "Business Use of Home"
                    categories. Values auto-load from your budget.
                  </Message>
                  <Message severity="warn" :closable="false" class="mb-3">
                    Must be principal place of business OR used exclusively for business to meet
                    clients regularly.
                  </Message>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Heat</label
                      >
                      <InputNumber
                        v-model="expenses.homeHeat"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Electricity</label
                      >
                      <InputNumber
                        v-model="expenses.homeElectricity"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Home Insurance</label
                      >
                      <InputNumber
                        v-model="expenses.homeInsurance"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Maintenance &amp; Repairs</label
                      >
                      <InputNumber
                        v-model="expenses.homeMaintenance"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Mortgage Interest</label
                      >
                      <InputNumber
                        v-model="expenses.homeMortgageInterest"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Property Tax</label
                      >
                      <InputNumber
                        v-model="expenses.homePropertyTax"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Rent</label
                      >
                      <InputNumber
                        v-model="expenses.homeRent"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Other Home Expenses</label
                      >
                      <InputNumber
                        v-model="expenses.homeOther"
                        prefix="$"
                        :min="0"
                        fluid
                        :disabled="true"
                      />
                    </div>
                  </div>
                  <Divider />
                  <p class="text-sm font-semibold text-surface-700 mb-3">
                    Total Home Office Expenses:
                    <span class="text-surface-900">${{ fmt(totalHomeOfficeExpenses) }}</span>
                  </p>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Business Use Percentage</label
                      >
                      <InputNumber
                        v-model="expenses.homeOfficeBusinessPercent"
                        suffix="%"
                        :min="0"
                        :max="100"
                        fluid
                      />
                      <p class="text-xs text-surface-500 mt-1">
                        Office sq ft ÷ total home sq ft × 100
                      </p>
                    </div>
                  </div>
                  <Message
                    v-if="totalHomeOfficeExpenses > 0 && expenses.homeOfficeBusinessPercent > 0"
                    severity="success"
                    :closable="false"
                    class="mt-3"
                  >
                    Deductible Amount: ${{
                      fmt(
                        Math.round(
                          (totalHomeOfficeExpenses * expenses.homeOfficeBusinessPercent) / 100,
                        ),
                      )
                    }}
                  </Message>
                </AccordionContent>
              </AccordionPanel>

              <!-- Other Deductions -->
              <AccordionPanel value="other">
                <AccordionHeader>
                  <div class="flex items-center gap-2">
                    <i class="pi pi-ellipsis-h" />
                    <span>Other Deductions</span>
                  </div>
                </AccordionHeader>
                <AccordionContent>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Business Premises Rent</label
                      >
                      <InputNumber v-model="expenses.rent" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Salaries &amp; Wages</label
                      >
                      <InputNumber v-model="expenses.salariesWages" prefix="$" :min="0" fluid />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Capital Cost Allowance</label
                      >
                      <InputNumber v-model="expenses.cca" prefix="$" :min="0" fluid />
                      <p class="text-xs text-surface-500 mt-1">Depreciation of assets</p>
                    </div>
                  </div>
                </AccordionContent>
              </AccordionPanel>
            </Accordion>
          </div>
        </section>

        <!-- Personal Deductions & Credits -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Personal Deductions &amp; Credits
            </h3>
          </div>
          <div class="p-4">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >RRSP Contributions</label
                >
                <InputNumber v-model="rrspContributions" prefix="$" :min="0" fluid />
                <p class="text-xs text-surface-500 mt-1 tabular-nums">Room: ${{ fmt(rrspRoom) }}</p>
              </div>
              <div v-if="numberOfChildren > 0">
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Child Care Expenses</label
                >
                <InputNumber v-model="childcareExpenses" prefix="$" :min="0" fluid />
                <p class="text-xs text-surface-500 mt-1 tabular-nums">Max: ${{ fmt(childcareMax) }}</p>
              </div>
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Medical Expenses</label
                >
                <InputNumber v-model="medicalExpenses" prefix="$" :min="0" fluid />
              </div>
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Tuition Fees</label
                >
                <InputNumber v-model="tuitionFees" prefix="$" :min="0" fluid />
              </div>
              <div>
                <label
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Tax Installments Paid</label
                >
                <InputNumber v-model="taxInstallmentsPaid" prefix="$" :min="0" fluid />
                <p class="text-xs text-surface-500 mt-1">
                  Total installments paid for this tax year
                </p>
              </div>
            </div>
          </div>
        </section>
      </div>

      <!-- ── Right: Results ─────────────────────────────────────────────── -->
      <div class="col-span-12 lg:col-span-4 flex flex-col gap-4">
        <!-- Tax Summary -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Tax Summary
            </h3>
          </div>
          <div class="p-4">
            <div class="flex flex-col gap-2 text-sm tabular-nums">
              <div class="flex justify-between">
                <span class="text-surface-700">Gross Revenue</span>
                <span class="font-semibold text-surface-900">${{ fmt(grossRevenue) }}</span>
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">Net Business Income</span>
                <span class="font-semibold text-surface-900">${{ fmt(netBusinessIncome) }}</span>
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">Total Income</span>
                <span class="font-semibold text-surface-900">${{ fmt(totalIncome) }}</span>
              </div>
              <div
                v-if="rrspContributions > 0"
                class="flex justify-between pl-4 text-surface-500 text-xs"
              >
                <span>Less: RRSP Contributions</span>
                <span>−${{ fmt(rrspContributions) }}</span>
              </div>
              <div
                v-if="childcareExpenses > 0"
                class="flex justify-between pl-4 text-surface-500 text-xs"
              >
                <span>Less: Childcare Expenses</span>
                <span>−${{ fmt(childcareExpenses) }}</span>
              </div>
              <div
                v-if="rrspContributions > 0 || childcareExpenses > 0"
                class="flex justify-between"
              >
                <span class="text-surface-700">Net Income</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(totalIncome - rrspContributions - childcareExpenses) }}</span
                >
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">Taxable Income</span>
                <span class="font-semibold text-surface-900">${{ fmt(taxableIncome) }}</span>
              </div>

              <Divider class="my-1" />

              <div class="flex justify-between text-xs text-surface-500">
                <span>Federal Credits</span>
                <span>−${{ fmt(federalCredits) }}</span>
              </div>
              <div
                v-if="medicalExpenses > 0"
                class="flex justify-between pl-4 text-xs text-surface-500"
              >
                <span>• Medical expenses</span>
                <span
                  >${{
                    fmt(
                      Math.max(
                        0,
                        medicalExpenses -
                          Math.min(totalIncome * 0.03, taxConstants.medicalExpenseThreshold),
                      ),
                    )
                  }}
                  × {{ (taxConstants.federalTaxCreditRate * 100).toFixed(1) }}%</span
                >
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">Federal Tax</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(federalTax - federalCredits) }}</span
                >
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">Ontario Tax</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(ontarioTax - ontarioCredits) }}</span
                >
              </div>
              <div
                v-if="ontarioSurtax > 0"
                class="flex justify-between pl-4 text-xs text-surface-500"
              >
                <span>• Ontario Surtax</span>
                <span>${{ fmt(ontarioSurtax) }}</span>
              </div>
              <div v-if="ontarioHealthPremium > 0" class="flex justify-between">
                <span class="text-surface-700">Ontario Health Premium</span>
                <span class="font-semibold text-surface-900">${{ fmt(ontarioHealthPremium) }}</span>
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">CPP Contributions</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(cppContributions.total) }}</span
                >
              </div>
              <div v-if="cpp2Contributions.total > 0" class="flex justify-between">
                <span class="text-surface-700">CPP2 Contributions</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(cpp2Contributions.total) }}</span
                >
              </div>
              <div v-if="employmentType === 'employee'" class="flex justify-between">
                <span class="text-surface-700">EI Premium</span>
                <span class="font-semibold text-surface-900">${{ fmt(eiPremium) }}</span>
              </div>

              <Divider class="my-1" />

              <div class="flex justify-between items-center">
                <span class="font-semibold text-surface-900">Total Tax Payable</span>
                <span class="text-2xl font-bold tracking-tight text-red-600"
                  >${{ fmt(totalTaxPayable) }}</span
                >
              </div>
              <div class="flex justify-between text-sm mt-1">
                <span class="text-surface-700">Effective Tax Rate</span>
                <span class="font-semibold text-surface-900">{{ fmtPct(effectiveTaxRate) }}%</span>
              </div>
              <div class="flex justify-between text-sm">
                <span class="text-surface-700">Marginal Tax Rate</span>
                <span class="font-semibold text-surface-900">{{ fmtPct(marginalTaxRate) }}%</span>
              </div>
            </div>
          </div>
        </section>

        <!-- Quarterly Installments -->
        <section
          v-if="quarterlyInstallments > 0 || taxInstallmentsPaid > 0"
          class="im-panel overflow-hidden"
        >
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Tax Installments
            </h3>
          </div>
          <div class="p-4">
            <div v-if="quarterlyInstallments > 0" class="im-alert-bar mb-3">
              <span>Tax owing exceeds $3,000 &mdash; quarterly installments required</span>
            </div>
            <div class="flex flex-col gap-2 text-sm tabular-nums">
              <div v-if="quarterlyInstallments > 0" class="flex justify-between items-center">
                <span class="font-semibold text-surface-900">Per Quarter</span>
                <span class="text-2xl font-bold tracking-tight text-surface-900"
                  >${{ fmt(quarterlyInstallments) }}</span
                >
              </div>
              <p v-if="quarterlyInstallments > 0" class="m-0 text-xs text-surface-500">
                Due: March 15, June 15, Sept 15, Dec 15
              </p>
              <template v-if="taxInstallmentsPaid > 0">
                <Divider class="my-1" />
                <div class="flex justify-between">
                  <span class="text-surface-700">Installments Paid</span>
                  <span class="font-semibold text-surface-900"
                    >${{ fmt(taxInstallmentsPaid) }}</span
                  >
                </div>
                <div v-if="balanceDue > 0" class="flex justify-between">
                  <span class="font-semibold text-surface-900">Balance Due</span>
                  <span class="text-lg font-bold text-red-600">${{ fmt(balanceDue) }}</span>
                </div>
                <div v-if="refundExpected > 0" class="flex justify-between">
                  <span class="font-semibold text-surface-900">Refund Expected</span>
                  <span class="text-lg font-bold text-emerald-700">${{ fmt(refundExpected) }}</span>
                </div>
              </template>
            </div>
          </div>
        </section>

        <!-- GST/HST -->
        <section v-if="gstHstRequired" class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              GST / HST
            </h3>
          </div>
          <div class="p-4">
            <div class="im-alert-bar mb-3">
              <span>Revenue exceeds $30,000 &mdash; GST/HST registration required</span>
            </div>
            <div class="flex flex-col gap-2 text-sm tabular-nums">
              <div class="flex justify-between">
                <span class="text-surface-700">Estimated HST Collected</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(Math.round(grossRevenue * 0.13)) }}</span
                >
              </div>
              <div class="flex justify-between">
                <span class="text-surface-700">Estimated ITC</span>
                <span class="font-semibold text-surface-900"
                  >${{ fmt(Math.round(grossRevenue * 0.13) - estimatedHST) }}</span
                >
              </div>
              <Divider class="my-1" />
              <div class="flex justify-between">
                <span class="font-semibold text-surface-900">Net HST Remittance</span>
                <span class="font-semibold text-surface-900">${{ fmt(estimatedHST) }}</span>
              </div>
            </div>
          </div>
        </section>

        <!-- Optimization Tips -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Optimization Tips
            </h3>
          </div>
          <div class="p-4">
            <ul class="flex flex-col gap-3 list-none p-0 m-0">
              <li
                v-if="rrspRoom - rrspContributions > 1000"
                class="text-sm text-surface-700 flex gap-2 items-start"
              >
                <i class="pi pi-lightbulb text-amber-600 mt-0.5 shrink-0" />
                <span class="tabular-nums">
                  Additional RRSP contribution of
                  <strong>${{ fmt(rrspRoom - rrspContributions) }}</strong> could save ~<strong
                    >${{
                      fmt(Math.round(((rrspRoom - rrspContributions) * marginalTaxRate) / 100))
                    }}</strong
                  >
                </span>
              </li>
              <li
                v-if="totalVehicleExpenses === 0 && grossRevenue > 50000"
                class="text-sm text-surface-700 flex gap-2 items-start"
              >
                <i class="pi pi-car text-navy-600 dark:text-surface-300 mt-0.5 shrink-0" />
                <span>Consider tracking vehicle expenses if you drive for business</span>
              </li>
              <li
                v-if="totalHomeOfficeExpenses === 0"
                class="text-sm text-surface-700 flex gap-2 items-start"
              >
                <i class="pi pi-home text-navy-600 dark:text-surface-300 mt-0.5 shrink-0" />
                <span>If you work from home, consider claiming home office expenses</span>
              </li>
              <li class="text-sm text-surface-700 flex gap-2 items-start">
                <i class="pi pi-file text-emerald-600 mt-0.5 shrink-0" />
                <span>Keep all receipts and records for 6 years</span>
              </li>
            </ul>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
