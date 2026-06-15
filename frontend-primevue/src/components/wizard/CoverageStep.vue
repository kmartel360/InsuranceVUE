<template>
  <div class="flex flex-col gap-4">
    <Accordion multiple :value="openPanels">
      <!-- ── 1. PROPERTY COVERAGE ─────────────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('property')" value="property">
        <AccordionHeader class="font-semibold">1. Property Coverage</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <!-- Coverage options -->
            <div class="col-span-12">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Coverage Options
              </p>
            </div>
            <div
              v-for="opt in propertyOptions"
              :key="opt.key"
              class="col-span-12 sm:col-span-6 md:col-span-4"
            >
              <div class="flex items-center gap-2">
                <Checkbox :inputId="opt.key" v-model="local[opt.key]" binary />
                <label :for="opt.key" class="text-sm text-surface-700 cursor-pointer">{{
                  opt.label
                }}</label>
              </div>
            </div>

            <!-- Building -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Building
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox inputId="building_coverage" v-model="local.building_coverage" binary />
              <label for="building_coverage" class="text-sm text-surface-700 cursor-pointer"
                >Include Building Coverage</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Building Deductible" v-model="local.building_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Co-insurance %</label
              >
              <InputText
                v-model="local.building_coinsurance"
                class="w-full"
                placeholder="e.g. 80%"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Building Limit" v-model="local.building_limit" />
            </div>

            <!-- Contents -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Contents
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox inputId="contents_coverage" v-model="local.contents_coverage" binary />
              <label for="contents_coverage" class="text-sm text-surface-700 cursor-pointer"
                >Include Contents Coverage</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Contents Deductible" v-model="local.contents_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Equipment Limit" v-model="local.equipment_limit" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Tenant's Improvements Limit"
                v-model="local.tenants_improvements_limit"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Stock ACV Limit" v-model="local.stock_acv_limit" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Customer's Goods Limit" v-model="local.customers_goods_limit" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Contents Total" v-model="local.contents_total" />
            </div>

            <!-- Condo -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Condo Coverage
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox inputId="condo_coverage" v-model="local.condo_coverage" binary />
              <label for="condo_coverage" class="text-sm text-surface-700 cursor-pointer"
                >Include Condo Coverage</label
              >
            </div>
            <template v-if="local.condo_coverage">
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Unit A Deductible" v-model="local.condo_a_deductible" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Unit A Limit" v-model="local.condo_a_limit" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Unit B Deductible" v-model="local.condo_b_deductible" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Unit B Limit" v-model="local.condo_b_limit" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Unit C Deductible" v-model="local.condo_c_deductible" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Unit C Limit" v-model="local.condo_c_limit" />
              </div>
            </template>

            <!-- EDP -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Electronic Data Processing (EDP)
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox inputId="edp_coverage" v-model="local.edp_coverage" binary />
              <label for="edp_coverage" class="text-sm text-surface-700 cursor-pointer"
                >Include EDP Coverage</label
              >
            </div>
            <template v-if="local.edp_coverage">
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField label="EDP Deductible" v-model="local.edp_deductible" />
              </div>
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField label="EDP Limit" v-model="local.edp_limit" />
              </div>
              <div class="col-span-12 flex items-center gap-2">
                <Checkbox
                  inputId="off_premises_laptops"
                  v-model="local.off_premises_laptops"
                  binary
                />
                <label for="off_premises_laptops" class="text-sm text-surface-700 cursor-pointer"
                  >Off-Premises Laptops</label
                >
              </div>
              <template v-if="local.off_premises_laptops">
                <div class="col-span-12 sm:col-span-4">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Number of Laptops</label
                  >
                  <InputNumber
                    v-model="local.number_of_laptops"
                    class="w-full"
                    inputClass="w-full"
                    :min="0"
                    :useGrouping="false"
                  />
                </div>
                <div class="col-span-12 sm:col-span-4">
                  <CurrencyField label="Laptop Value" v-model="local.laptop_value" />
                </div>
              </template>
            </template>

            <!-- Sign Floater -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Sign Floater
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox inputId="sign_floater" v-model="local.sign_floater" binary />
              <label for="sign_floater" class="text-sm text-surface-700 cursor-pointer"
                >Include Sign Floater</label
              >
            </div>
            <template v-if="local.sign_floater">
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField
                  label="Sign Floater Deductible"
                  v-model="local.sign_floater_deductible"
                />
              </div>
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField label="Sign Floater Limit" v-model="local.sign_floater_limit" />
              </div>
            </template>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 2. MULTI-PERIL COVERAGE ─────────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('multi_peril')" value="multi_peril">
        <AccordionHeader class="font-semibold">2. Multi-Peril Coverage</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <!-- Contractor's Equipment Floater -->
            <div class="col-span-12">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Contractor's Equipment Floater (CEF)
              </p>
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2 mt-1">
              <Checkbox inputId="cef_coverage" v-model="local.cef_coverage" binary />
              <label for="cef_coverage" class="text-sm text-surface-700 cursor-pointer"
                >Include CEF Coverage</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox inputId="cef_rc" v-model="local.cef_rc" binary />
              <label for="cef_rc" class="text-sm text-surface-700 cursor-pointer"
                >Replacement Cost (RC)</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="CEF Deductible" v-model="local.cef_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="CEF Limit" v-model="local.cef_limit" />
            </div>
            <div class="col-span-12 sm:col-span-4"></div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="rented_borrowed_equipment"
                v-model="local.rented_borrowed_equipment"
                binary
              />
              <label for="rented_borrowed_equipment" class="text-sm text-surface-700 cursor-pointer"
                >Rented/Borrowed Equipment</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <CurrencyField
                label="Rented/Borrowed Equipment Limit"
                v-model="local.rented_borrowed_equipment_limit"
              />
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="rental_charge_reimbursement"
                v-model="local.rental_charge_reimbursement"
                binary
              />
              <label
                for="rental_charge_reimbursement"
                class="text-sm text-surface-700 cursor-pointer"
                >Rental Charge Reimbursement</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <CurrencyField
                label="Rental Charge Reimbursement Limit"
                v-model="local.rental_charge_reimbursement_limit"
              />
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="contractors_loss_income"
                v-model="local.contractors_loss_income"
                binary
              />
              <label for="contractors_loss_income" class="text-sm text-surface-700 cursor-pointer"
                >Contractor's Loss of Income</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <CurrencyField
                label="Contractor's Loss of Income Limit"
                v-model="local.contractors_loss_income_limit"
              />
            </div>
            <div class="col-span-12 flex items-center gap-2">
              <Checkbox
                inputId="permission_rent_loan"
                v-model="local.permission_rent_loan"
                binary
              />
              <label for="permission_rent_loan" class="text-sm text-surface-700 cursor-pointer"
                >Permission to Rent or Loan Equipment</label
              >
            </div>

            <!-- Tool Floater -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Tool Floater
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox inputId="tool_floater" v-model="local.tool_floater" binary />
              <label for="tool_floater" class="text-sm text-surface-700 cursor-pointer"
                >Include Tool Floater</label
              >
            </div>
            <template v-if="local.tool_floater">
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField
                  label="Under $1,500 Deductible"
                  v-model="local.tf_under_deductible"
                />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Under $1,500 Limit" v-model="local.tf_under_limit" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Over $1,500 Deductible" v-model="local.tf_over_deductible" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Over $1,500 Limit" v-model="local.tf_over_limit" />
              </div>
            </template>

            <!-- Installation Floater -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Installation Floater
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
              <Checkbox
                inputId="installation_floater"
                v-model="local.installation_floater"
                binary
              />
              <label for="installation_floater" class="text-sm text-surface-700 cursor-pointer"
                >Include Installation Floater</label
              >
            </div>
            <template v-if="local.installation_floater">
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField
                  label="Project Deductible"
                  v-model="local.installation_project_deductible"
                />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Project Limit" v-model="local.installation_project_limit" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Transit Limit" v-model="local.installation_transit_limit" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Other Limit" v-model="local.installation_other_limit" />
              </div>
            </template>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 3. BUSINESS INTERRUPTION ────────────────────────────────── -->
      <AccordionPanel
        v-if="isCoverageEnabled('business_interruption')"
        value="business_interruption"
      >
        <AccordionHeader class="font-semibold">3. Business Interruption</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <!-- ALS -->
            <div class="col-span-12">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Actual Loss Sustained (ALS)
              </p>
              <p class="text-sm text-surface-500 mb-3">
                No predetermined limit; insurer pays actual financial loss for specified period.
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="als_profits" v-model="local.als_profits" binary />
              <label for="als_profits" class="text-sm text-surface-700 cursor-pointer"
                >ALS — Gross Profits</label
              >
            </div>
            <template v-if="local.als_profits">
              <div class="col-span-12 sm:col-span-8 flex gap-6">
                <div v-for="m in ['12', '18', '24']" :key="m" class="flex items-center gap-2">
                  <RadioButton :inputId="`als_${m}`" v-model="alsMonths" :value="m" />
                  <label :for="`als_${m}`" class="text-sm text-surface-700 cursor-pointer"
                    >{{ m }} Months</label
                  >
                </div>
              </div>
              <div class="col-span-12 flex items-center gap-2">
                <Checkbox
                  inputId="als_include_ordinary_payroll"
                  v-model="local.als_include_ordinary_payroll"
                  binary
                />
                <label
                  for="als_include_ordinary_payroll"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Include Ordinary Payroll</label
                >
              </div>
              <div v-if="!local.als_include_ordinary_payroll" class="col-span-12 flex gap-4">
                <div class="flex items-center gap-2">
                  <Checkbox
                    inputId="als_payroll_90_days"
                    v-model="local.als_payroll_90_days"
                    binary
                  />
                  <label for="als_payroll_90_days" class="text-sm text-surface-700 cursor-pointer"
                    >90 Days Payroll</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    inputId="als_payroll_180_days"
                    v-model="local.als_payroll_180_days"
                    binary
                  />
                  <label for="als_payroll_180_days" class="text-sm text-surface-700 cursor-pointer"
                    >180 Days Payroll</label
                  >
                </div>
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="als_off_premises_utilities"
                  v-model="local.als_off_premises_utilities"
                  binary
                />
                <label
                  for="als_off_premises_utilities"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Off-Premises Utilities</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Off-Premises Utilities Limit"
                  v-model="local.als_off_premises_utilities_limit"
                />
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="als_contingent_recipient"
                  v-model="local.als_contingent_recipient"
                  binary
                />
                <label
                  for="als_contingent_recipient"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Contingent BI — Recipient</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Contingent Recipient Limit"
                  v-model="local.als_contingent_recipient_limit"
                />
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="als_contingent_contributing"
                  v-model="local.als_contingent_contributing"
                  binary
                />
                <label
                  for="als_contingent_contributing"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Contingent BI — Contributing</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Contingent Contributing Limit"
                  v-model="local.als_contingent_contributing_limit"
                />
              </div>
            </template>

            <!-- Specified Limit -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Specified Limit
              </p>
              <p class="text-sm text-surface-500 mb-3">
                A predetermined maximum amount is set at policy inception.
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="specified_profits" v-model="local.specified_profits" binary />
              <label for="specified_profits" class="text-sm text-surface-700 cursor-pointer"
                >Specified — Gross Profits</label
              >
            </div>
            <template v-if="local.specified_profits">
              <div class="col-span-12 sm:col-span-8 flex gap-6">
                <div v-for="m in ['12', '18', '24']" :key="m" class="flex items-center gap-2">
                  <RadioButton :inputId="`specified_${m}`" v-model="specifiedMonths" :value="m" />
                  <label :for="`specified_${m}`" class="text-sm text-surface-700 cursor-pointer"
                    >{{ m }} Months</label
                  >
                </div>
              </div>
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField label="Specified Limit" v-model="local.specified_limit" />
              </div>
              <div class="col-span-12 flex items-center gap-2">
                <Checkbox
                  inputId="specified_include_ordinary_payroll"
                  v-model="local.specified_include_ordinary_payroll"
                  binary
                />
                <label
                  for="specified_include_ordinary_payroll"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Include Ordinary Payroll</label
                >
              </div>
              <div
                v-if="!local.specified_include_ordinary_payroll"
                class="col-span-12 grid grid-cols-12 gap-4"
              >
                <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                  <Checkbox
                    inputId="specified_payroll_90_days"
                    v-model="local.specified_payroll_90_days"
                    binary
                  />
                  <label
                    for="specified_payroll_90_days"
                    class="text-sm text-surface-700 cursor-pointer"
                    >90 Days Payroll</label
                  >
                </div>
                <div class="col-span-12 sm:col-span-6">
                  <CurrencyField
                    label="90-Day Payroll Limit"
                    v-model="local.specified_payroll_90_days_limit"
                  />
                </div>
                <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                  <Checkbox
                    inputId="specified_payroll_180_days"
                    v-model="local.specified_payroll_180_days"
                    binary
                  />
                  <label
                    for="specified_payroll_180_days"
                    class="text-sm text-surface-700 cursor-pointer"
                    >180 Days Payroll</label
                  >
                </div>
                <div class="col-span-12 sm:col-span-6">
                  <CurrencyField
                    label="180-Day Payroll Limit"
                    v-model="local.specified_payroll_180_days_limit"
                  />
                </div>
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="specified_off_premises_utilities"
                  v-model="local.specified_off_premises_utilities"
                  binary
                />
                <label
                  for="specified_off_premises_utilities"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Off-Premises Utilities</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Off-Premises Utilities Limit"
                  v-model="local.specified_off_premises_utilities_limit"
                />
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="specified_contingent_contributing"
                  v-model="local.specified_contingent_contributing"
                  binary
                />
                <label
                  for="specified_contingent_contributing"
                  class="text-sm text-surface-700 cursor-pointer"
                  >Contingent Contributing</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Contingent Contributing Limit"
                  v-model="local.specified_contingent_contributing_limit"
                />
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="specified_gross_rent"
                  v-model="local.specified_gross_rent"
                  binary
                />
                <label for="specified_gross_rent" class="text-sm text-surface-700 cursor-pointer"
                  >Gross Rent</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Gross Rent Limit"
                  v-model="local.specified_gross_rent_limit"
                />
              </div>
              <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
                <Checkbox
                  inputId="specified_extra_expense"
                  v-model="local.specified_extra_expense"
                  binary
                />
                <label for="specified_extra_expense" class="text-sm text-surface-700 cursor-pointer"
                  >Extra Expense</label
                >
              </div>
              <div class="col-span-12 sm:col-span-6">
                <CurrencyField
                  label="Extra Expense Limit"
                  v-model="local.specified_extra_expense_limit"
                />
              </div>
            </template>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 4. EQUIPMENT BREAKDOWN ──────────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('equipment_breakdown')" value="equipment_breakdown">
        <AccordionHeader class="font-semibold">4. Equipment Breakdown</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="eb_quote_broadest"
                v-model="local.equipment_breakdown_quote_broadest"
                binary
              />
              <label for="eb_quote_broadest" class="text-sm text-surface-700 cursor-pointer"
                >Quote Broadest Form Available</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="eb_production_machinery"
                v-model="local.equipment_breakdown_production_machinery"
                binary
              />
              <label for="eb_production_machinery" class="text-sm text-surface-700 cursor-pointer"
                >Include Production Machinery</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="eb_bi_follow_forms"
                v-model="local.equipment_breakdown_bi_follow_forms"
                binary
              />
              <label for="eb_bi_follow_forms" class="text-sm text-surface-700 cursor-pointer"
                >BI — Follow Property Form</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Equipment Breakdown Deductible"
                v-model="local.equipment_breakdown_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Equipment Breakdown Limit"
                v-model="local.equipment_breakdown_limit"
              />
            </div>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 5. CRIME COVERAGE ───────────────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('crime')" value="crime">
        <AccordionHeader class="font-semibold">5. Crime Coverage</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <div class="col-span-12">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Form Type
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox
                inputId="crime_comprehensive_3d"
                v-model="local.crime_comprehensive_3d"
                binary
              />
              <label for="crime_comprehensive_3d" class="text-sm text-surface-700 cursor-pointer"
                >Comprehensive 3D</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="crime_form_a" v-model="local.crime_form_a" binary />
              <label for="crime_form_a" class="text-sm text-surface-700 cursor-pointer"
                >Form A — Blanket Coverage</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="crime_form_b" v-model="local.crime_form_b" binary />
              <label for="crime_form_b" class="text-sm text-surface-700 cursor-pointer"
                >Form B — Scheduled Coverage</label
              >
            </div>
            <div class="col-span-12 flex items-center gap-2">
              <Checkbox
                inputId="crime_third_party_client"
                v-model="local.crime_third_party_client"
                binary
              />
              <label for="crime_third_party_client" class="text-sm text-surface-700 cursor-pointer"
                >Third Party / Client Extension</label
              >
            </div>

            <!-- Section 1 -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Section #1 — Employee Dishonesty
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 1 Deductible"
                v-model="local.crime_section_1_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 1 Limit (Employee Dishonesty)"
                v-model="local.crime_section_1_employee_dishonesty"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Third Party/Client Extension"
                v-model="local.crime_third_party_client_extension"
              />
            </div>

            <!-- Section 2 -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Section #2 — Loss Inside the Premises
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 2 Deductible"
                v-model="local.crime_section_2_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Section 2 Limit" v-model="local.crime_section_2_loss_inside" />
            </div>

            <!-- Section 3 -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Section #3 — Loss Outside the Premises
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 3 Deductible"
                v-model="local.crime_section_3_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Section 3 Limit" v-model="local.crime_section_3_loss_outside" />
            </div>

            <!-- Section 4 -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Section #4 — Money Orders & Counterfeit Currency
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 4 Deductible"
                v-model="local.crime_section_4_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Section 4 Limit" v-model="local.crime_section_4_money_orders" />
            </div>

            <!-- Section 5 -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Section #5 — Depositor's Forgery
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 5 Deductible"
                v-model="local.crime_section_5_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Section 5 Limit"
                v-model="local.crime_section_5_depositors_forgery"
              />
            </div>

            <!-- Social Engineering -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                Social Engineering Fraud
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Social Engineering Deductible"
                v-model="local.crime_social_engineering_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Social Engineering Limit"
                v-model="local.crime_social_engineering_fraud"
              />
            </div>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 6. LIABILITY COVERAGE ──────────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('liability')" value="liability">
        <AccordionHeader class="font-semibold">6. Liability Coverage</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <!-- CGL -->
            <div class="col-span-12">
              <p class="text-sm font-semibold text-surface-800 mb-1">
                Commercial General Liability (Occurrence Form)
              </p>
              <p class="text-sm text-surface-500 mb-3">
                Covers negligence causing bodily injury or property damage to third parties.
              </p>
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox inputId="cgl_occurrence_form" v-model="local.cgl_occurrence_form" binary />
              <label for="cgl_occurrence_form" class="text-sm text-surface-700 cursor-pointer"
                >CGL Occurrence Form</label
              >
            </div>
            <div class="col-span-12 sm:col-span-3 flex items-center gap-2">
              <Checkbox
                inputId="property_damage_only"
                v-model="local.property_damage_only"
                binary
              />
              <label for="property_damage_only" class="text-sm text-surface-700 cursor-pointer"
                >Property Damage Only</label
              >
            </div>
            <div class="col-span-12 sm:col-span-3 flex items-center gap-2">
              <Checkbox inputId="combined_pd_bi" v-model="local.combined_pd_bi" binary />
              <label for="combined_pd_bi" class="text-sm text-surface-700 cursor-pointer"
                >Combined PD &amp; BI</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="CGL Deductible" v-model="local.cgl_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="CGL Limit" v-model="local.cgl_limit" />
            </div>

            <!-- Tenant's Legal Liability -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Tenant's Legal Liability
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Square Footage Occupied</label
              >
              <InputNumber
                v-model="local.tenants_legal_sq_footage"
                class="w-full"
                inputClass="w-full"
                suffix=" sq ft"
                :useGrouping="true"
                :minFractionDigits="0"
                :maxFractionDigits="0"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField
                label="Tenant's Legal Deductible"
                v-model="local.tenants_legal_deductible"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Tenant's Legal Limit" v-model="local.tenants_legal_limit" />
            </div>

            <!-- Extensions to request -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Extensions to Request
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="notice_30_days" v-model="local.notice_30_days" binary />
              <label for="notice_30_days" class="text-sm text-surface-700 cursor-pointer"
                >30 Days Notice of Cancellation</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="notice_60_days" v-model="local.notice_60_days" binary />
              <label for="notice_60_days" class="text-sm text-surface-700 cursor-pointer"
                >60 Days Notice of Cancellation</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="hold_harmless_clause"
                v-model="local.hold_harmless_clause"
                binary
              />
              <label for="hold_harmless_clause" class="text-sm text-surface-700 cursor-pointer"
                >Hold Harmless Clause — In favour of</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Entity Name</label
              >
              <InputText v-model="local.hold_harmless_in_favour_of" class="w-full" />
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="waiver_of_subrogation"
                v-model="local.waiver_of_subrogation"
                binary
              />
              <label for="waiver_of_subrogation" class="text-sm text-surface-700 cursor-pointer"
                >Waiver of Subrogation — In favour of</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Entity Name</label
              >
              <InputText v-model="local.waiver_subrogation_in_favour_of" class="w-full" />
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox
                inputId="employers_bodily_injury"
                v-model="local.employers_bodily_injury"
                binary
              />
              <label for="employers_bodily_injury" class="text-sm text-surface-700 cursor-pointer"
                >Employers' Bodily Injury</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox
                inputId="voluntary_compensation"
                v-model="local.voluntary_compensation"
                binary
              />
              <label for="voluntary_compensation" class="text-sm text-surface-700 cursor-pointer"
                >Voluntary Compensation for Employees</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox
                inputId="employee_benefits_eo"
                v-model="local.employee_benefits_eo"
                binary
              />
              <label for="employee_benefits_eo" class="text-sm text-surface-700 cursor-pointer"
                >Employee Benefits E&amp;O</label
              >
            </div>

            <!-- Crane -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Crane/Hoist Operators Liability (Rigger's/Hook Liability)
              </p>
            </div>
            <div class="col-span-12 flex items-center gap-2">
              <Checkbox
                inputId="crane_hoist_liability"
                v-model="local.crane_hoist_liability"
                binary
              />
              <label for="crane_hoist_liability" class="text-sm text-surface-700 cursor-pointer"
                >Include Crane/Hoist Operators Liability</label
              >
            </div>
            <template v-if="local.crane_hoist_liability">
              <div class="col-span-12 sm:col-span-3">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Expected Jobs / Year</label
                >
                <InputNumber
                  v-model="local.crane_expected_jobs"
                  class="w-full"
                  inputClass="w-full"
                  :useGrouping="false"
                  :minFractionDigits="0"
                />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Average Lift" v-model="local.crane_average_lift" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Maximum Lift" v-model="local.crane_maximum_lift" />
              </div>
              <div class="col-span-12 sm:col-span-3">
                <CurrencyField label="Required Limit" v-model="local.crane_required_limit" />
              </div>
            </template>

            <!-- Additional extensions -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Additional Extensions
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="xcu_removal" v-model="local.xcu_removal" binary />
              <label for="xcu_removal" class="text-sm text-surface-700 cursor-pointer"
                >XCU Removal (Explosion, Collapse, Underground)</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="XCU Deductible" v-model="local.xcu_removal_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="XCU Limit" v-model="local.xcu_removal_limit" />
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox inputId="rip_and_tear" v-model="local.rip_and_tear" binary />
              <label for="rip_and_tear" class="text-sm text-surface-700 cursor-pointer"
                >Rip &amp; Tear</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="broad_form_completed_ops"
                v-model="local.broad_form_completed_ops"
                binary
              />
              <label for="broad_form_completed_ops" class="text-sm text-surface-700 cursor-pointer"
                >Broad Form Completed Operations</label
              >
            </div>
            <div class="col-span-12 flex items-center gap-2">
              <Checkbox inputId="limited_pollution" v-model="local.limited_pollution" binary />
              <label for="limited_pollution" class="text-sm text-surface-700 cursor-pointer"
                >Limited Pollution Liability / Sudden &amp; Accidental</label
              >
            </div>

            <!-- Non-Owned Auto -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Non-Owned Automobile (SPF 6)
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="non_owned_auto" v-model="local.non_owned_auto" binary />
              <label for="non_owned_auto" class="text-sm text-surface-700 cursor-pointer"
                >Non-Owned Automobile Liability</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="NOA Deductible" v-model="local.noa_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="NOA Limit" v-model="local.noa_limit" />
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="sef94" v-model="local.sef94" binary />
              <label for="sef94" class="text-sm text-surface-700 cursor-pointer"
                >SEF #94 — Hired Autos (All Perils)</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="SEF94 Deductible" v-model="local.sef94_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="SEF94 Limit" v-model="local.sef94_limit" />
            </div>

            <!-- Contractor's Pollution -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Contractor's Pollution Liability (CPL)
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox
                inputId="contractors_pollution"
                v-model="local.contractors_pollution"
                binary
              />
              <label for="contractors_pollution" class="text-sm text-surface-700 cursor-pointer"
                >Contractor's Pollution Liability (Separate Application)</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="CPL Deductible" v-model="local.cpl_deductible" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="CPL Limit" v-model="local.cpl_limit" />
            </div>

            <!-- Umbrella -->
            <div class="col-span-12 mt-2">
              <Divider />
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                Umbrella Liability
              </p>
            </div>
            <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
              <Checkbox inputId="umbrella_liability" v-model="local.umbrella_liability" binary />
              <label for="umbrella_liability" class="text-sm text-surface-700 cursor-pointer"
                >Umbrella Liability (Separate Application)</label
              >
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="SIR (Self-Insured Retention)" v-model="local.umbrella_sir" />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Umbrella Limit" v-model="local.umbrella_limit" />
            </div>
            <template v-if="local.umbrella_liability">
              <div class="col-span-12">
                <p class="text-xs text-surface-500 mb-1">Underlying policy limits:</p>
              </div>
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField label="CGL Limit" v-model="local.umbrella_underlying_cgl" />
              </div>
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField label="NOA Limit" v-model="local.umbrella_underlying_noa" />
              </div>
              <div class="col-span-12 sm:col-span-4">
                <CurrencyField
                  label="Owned Auto TPL Limit"
                  v-model="local.umbrella_underlying_auto"
                />
              </div>
            </template>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 7. CYBER / PRIVACY BREACH ──────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('cyber')" value="cyber">
        <AccordionHeader class="font-semibold">7. Cyber / Privacy Breach</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <div class="col-span-12">
              <div
                class="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 mb-3"
              >
                <strong>Digital Privacy Act (Bill S-4) &amp; PIPEDA:</strong> Mandatory reporting of
                data breaches since Nov 1/18. Coverage for loss, theft, unauthorized access, or
                accidental release of personal information.
              </div>
            </div>
            <div class="col-span-12 flex items-center gap-2">
              <Checkbox
                inputId="cyber_quote_requested"
                v-model="local.cyber_quote_requested"
                binary
              />
              <label for="cyber_quote_requested" class="text-sm text-surface-700 cursor-pointer">
                Quote Cyber/Privacy Breach Coverage
              </label>
            </div>
            <div v-if="local.cyber_quote_requested" class="col-span-12">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Specific Requirements or Details</label
              >
              <Textarea
                v-model="local.cyber_requirements"
                rows="3"
                class="w-full"
                placeholder="Describe any specific cyber/privacy coverage needs…"
              />
            </div>
          </div>
        </AccordionContent>
      </AccordionPanel>

      <!-- ── 8. LEGAL ADVICE & EXPENSE ──────────────────────────────── -->
      <AccordionPanel v-if="isCoverageEnabled('legal')" value="legal">
        <AccordionHeader class="font-semibold">8. Legal Advice &amp; Legal Expense</AccordionHeader>
        <AccordionContent>
          <div class="grid grid-cols-12 gap-4 pt-2">
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox inputId="legal_legal_advice" v-model="local.legal_legal_advice" binary />
              <label for="legal_legal_advice" class="text-sm text-surface-700 cursor-pointer">
                Legal Advice
                <span class="text-surface-400 text-xs"
                  >(Free access to lawyer for business inquiries)</span
                >
              </label>
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox inputId="legal_legal_expense" v-model="local.legal_legal_expense" binary />
              <label for="legal_legal_expense" class="text-sm text-surface-700 cursor-pointer">
                Legal Expense
                <span class="text-surface-400 text-xs">(Coverage for legal expenses)</span>
              </label>
            </div>
            <div v-if="local.legal_legal_advice || local.legal_legal_expense" class="col-span-12">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Specific Requirements or Details</label
              >
              <Textarea
                v-model="local.legal_requirements"
                rows="3"
                class="w-full"
                placeholder="Describe any specific legal coverage needs…"
              />
            </div>
          </div>
        </AccordionContent>
      </AccordionPanel>
    </Accordion>

    <div class="rounded-lg border border-blue-100 bg-blue-50 px-4 py-2 text-sm text-blue-700">
      Coverage limits and options may vary based on underwriting guidelines. Final coverage subject
      to insurer approval.
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from "vue";
import Accordion from "primevue/accordion";
import AccordionPanel from "primevue/accordionpanel";
import AccordionHeader from "primevue/accordionheader";
import AccordionContent from "primevue/accordioncontent";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import Divider from "primevue/divider";

// ─── Inline currency field helper ───────────────────────────────────────────
// Small render-less helper to avoid repeating the label + inputnumber pattern
const CurrencyField = {
  name: "CurrencyField",
  props: { label: String, modelValue: [String, Number] },
  emits: ["update:modelValue"],
  template: `
    <div>
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">{{ label }}</label>
      <InputNumber
        :modelValue="modelValue ?? null"
        prefix="$"
        :useGrouping="true"
        :minFractionDigits="0"
        :maxFractionDigits="2"
        class="w-full"
        inputClass="w-full"
        @update:modelValue="$emit('update:modelValue', $event)"
      />
    </div>
  `,
  components: { InputNumber },
};

// ─── Props / emits ──────────────────────────────────────────────────────────

const props = defineProps<{
  modelValue: Record<string, any>;
  enabledCoverages: string[] | null;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
}>();

// ─── All panels open by default ─────────────────────────────────────────────

const openPanels = [
  "property",
  "multi_peril",
  "business_interruption",
  "equipment_breakdown",
  "crime",
  "liability",
  "cyber",
  "legal",
];

// ─── Coverage visibility ─────────────────────────────────────────────────────

function isCoverageEnabled(code: string): boolean {
  if (props.enabledCoverages == null) return true;
  if (props.enabledCoverages.length === 0) return false;
  return props.enabledCoverages.includes(code);
}

// ─── Property coverage option list ──────────────────────────────────────────

const propertyOptions = [
  { key: "broad_form_all_risk", label: "Broad Form / All Risk" },
  { key: "named_perils", label: "Named Perils" },
  { key: "actual_cash_value", label: "Actual Cash Value (ACV)" },
  { key: "replacement_cost", label: "Replacement Cost (RC)" },
  { key: "delete_same_site_clause", label: "Delete Same Site Clause" },
  { key: "sewer_backup", label: "Sewer Backup" },
  { key: "flood", label: "Flood" },
  { key: "earthquake", label: "Earthquake" },
  { key: "blanket_coverage", label: "Blanket Coverage" },
  { key: "stated_amount_waiver", label: "Stated Amount Waiver of Co-insurance" },
  { key: "bylaws", label: "Bylaws" },
  { key: "extension_endorsement", label: "Extension Endorsement" },
];

// ─── ALS / Specified months helper ──────────────────────────────────────────

const alsMonths = computed<string>({
  get() {
    if (local.value.als_24_months) return "24";
    if (local.value.als_18_months) return "18";
    if (local.value.als_12_months) return "12";
    return "12";
  },
  set(v) {
    local.value.als_12_months = v === "12";
    local.value.als_18_months = v === "18";
    local.value.als_24_months = v === "24";
  },
});

const specifiedMonths = computed<string>({
  get() {
    if (local.value.specified_24_months) return "24";
    if (local.value.specified_18_months) return "18";
    if (local.value.specified_12_months) return "12";
    return "12";
  },
  set(v) {
    local.value.specified_12_months = v === "12";
    local.value.specified_18_months = v === "18";
    local.value.specified_24_months = v === "24";
  },
});

// ─── Local form data ─────────────────────────────────────────────────────────

const defaultData: Record<string, any> = {
  // Property — options
  broad_form_all_risk: false,
  named_perils: false,
  actual_cash_value: false,
  replacement_cost: false,
  delete_same_site_clause: false,
  sewer_backup: false,
  flood: false,
  earthquake: false,
  blanket_coverage: false,
  stated_amount_waiver: false,
  bylaws: false,
  extension_endorsement: false,
  // Property — building
  building_coverage: false,
  building_deductible: null,
  building_coinsurance: "",
  building_limit: null,
  // Property — contents
  contents_coverage: false,
  contents_deductible: null,
  equipment_limit: null,
  tenants_improvements_limit: null,
  stock_acv_limit: null,
  customers_goods_limit: null,
  contents_total: null,
  // Property — condo
  condo_coverage: false,
  condo_a_deductible: null,
  condo_a_limit: null,
  condo_b_deductible: null,
  condo_b_limit: null,
  condo_c_deductible: null,
  condo_c_limit: null,
  // Property — EDP
  edp_coverage: false,
  edp_deductible: null,
  edp_limit: null,
  off_premises_laptops: false,
  number_of_laptops: null,
  laptop_value: null,
  // Property — sign floater
  sign_floater: false,
  sign_floater_deductible: null,
  sign_floater_limit: null,
  // Multi-Peril — CEF
  cef_coverage: false,
  cef_rc: false,
  cef_deductible: null,
  cef_limit: null,
  rented_borrowed_equipment: false,
  rented_borrowed_equipment_limit: null,
  rental_charge_reimbursement: false,
  rental_charge_reimbursement_limit: null,
  contractors_loss_income: false,
  contractors_loss_income_limit: null,
  permission_rent_loan: false,
  // Multi-Peril — Tool Floater
  tool_floater: false,
  tf_under_deductible: null,
  tf_under_limit: null,
  tf_over_deductible: null,
  tf_over_limit: null,
  // Multi-Peril — Installation Floater
  installation_floater: false,
  installation_project_deductible: null,
  installation_project_limit: null,
  installation_transit_limit: null,
  installation_other_limit: null,
  // Business Interruption — ALS
  als_profits: false,
  als_12_months: false,
  als_18_months: false,
  als_24_months: false,
  als_include_ordinary_payroll: false,
  als_payroll_90_days: false,
  als_payroll_180_days: false,
  als_off_premises_utilities: false,
  als_off_premises_utilities_limit: null,
  als_contingent_recipient: false,
  als_contingent_recipient_limit: null,
  als_contingent_contributing: false,
  als_contingent_contributing_limit: null,
  // Business Interruption — Specified
  specified_profits: false,
  specified_12_months: false,
  specified_18_months: false,
  specified_24_months: false,
  specified_limit: null,
  specified_include_ordinary_payroll: false,
  specified_payroll_90_days: false,
  specified_payroll_90_days_limit: null,
  specified_payroll_180_days: false,
  specified_payroll_180_days_limit: null,
  specified_off_premises_utilities: false,
  specified_off_premises_utilities_limit: null,
  specified_contingent_contributing: false,
  specified_contingent_contributing_limit: null,
  specified_gross_rent: false,
  specified_gross_rent_limit: null,
  specified_extra_expense: false,
  specified_extra_expense_limit: null,
  // Equipment Breakdown
  equipment_breakdown_quote_broadest: false,
  equipment_breakdown_production_machinery: false,
  equipment_breakdown_bi_follow_forms: false,
  equipment_breakdown_deductible: null,
  equipment_breakdown_limit: null,
  // Crime
  crime_comprehensive_3d: false,
  crime_form_a: false,
  crime_form_b: false,
  crime_third_party_client: false,
  crime_section_1_deductible: null,
  crime_section_1_employee_dishonesty: null,
  crime_third_party_client_extension: null,
  crime_section_2_deductible: null,
  crime_section_2_loss_inside: null,
  crime_section_3_deductible: null,
  crime_section_3_loss_outside: null,
  crime_section_4_deductible: null,
  crime_section_4_money_orders: null,
  crime_section_5_deductible: null,
  crime_section_5_depositors_forgery: null,
  crime_social_engineering_deductible: null,
  crime_social_engineering_fraud: null,
  // Liability — CGL
  cgl_occurrence_form: false,
  property_damage_only: false,
  combined_pd_bi: false,
  cgl_deductible: null,
  cgl_limit: null,
  tenants_legal_sq_footage: null,
  tenants_legal_deductible: null,
  tenants_legal_limit: null,
  notice_30_days: false,
  notice_60_days: false,
  hold_harmless_clause: false,
  hold_harmless_in_favour_of: "",
  waiver_of_subrogation: false,
  waiver_subrogation_in_favour_of: "",
  employers_bodily_injury: false,
  voluntary_compensation: false,
  employee_benefits_eo: false,
  crane_hoist_liability: false,
  crane_expected_jobs: null,
  crane_average_lift: null,
  crane_maximum_lift: null,
  crane_required_limit: null,
  xcu_removal: false,
  xcu_removal_deductible: null,
  xcu_removal_limit: null,
  rip_and_tear: false,
  broad_form_completed_ops: false,
  limited_pollution: false,
  non_owned_auto: false,
  noa_deductible: null,
  noa_limit: null,
  sef94: false,
  sef94_deductible: null,
  sef94_limit: null,
  contractors_pollution: false,
  cpl_deductible: null,
  cpl_limit: null,
  umbrella_liability: false,
  umbrella_sir: null,
  umbrella_limit: null,
  umbrella_underlying_cgl: null,
  umbrella_underlying_noa: null,
  umbrella_underlying_auto: null,
  // Cyber
  cyber_quote_requested: false,
  cyber_requirements: "",
  // Legal
  legal_legal_advice: false,
  legal_legal_expense: false,
  legal_requirements: "",
};

const local = ref<Record<string, any>>({ ...defaultData });

let syncing = false;

watch(
  () => props.modelValue,
  (newVal) => {
    if (syncing) return;
    if (newVal) Object.assign(local.value, newVal);
  },
  { immediate: true, deep: true },
);

watch(
  local,
  (newVal) => {
    syncing = true;
    emit("update:modelValue", { ...newVal });
    setTimeout(() => {
      syncing = false;
    }, 0);
  },
  { deep: true },
);
</script>
