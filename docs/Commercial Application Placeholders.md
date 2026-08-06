COMMERCIAL APPLICATION PLACEHOLDERS REFERENCE

This document lists all available placeholders organized by wizard step order.

================================================================================

STEP 1: BUSINESS INFORMATION

Broker Information:
{{broker_name}}
{{broker_branch}}
{{broker_phone}}
{{broker_email}}
{{known_since_month}}
{{known_since_year}}
{{new_to_office}}
{{chk_website_yes}}
{{chk_website_no}}

Insured/Customer Information:
{{arib_number}}
{{insured_name}}
{{operating_name}}
{{mailing_address}}
{{city}}
{{province}}
{{postal_code}}
{{phone}}
{{fax}}
{{email}}
{{website}}
{{years_in_business}}

Policy Information:
{{effective_date}}
{{expiry_date}}

---

## Step 2: Operations & Revenue

### Revenue Breakdown (up to 10 rows)

```
{{operation_1}} {{revenue_1}}
{{operation_2}} {{revenue_2}}
{{operation_3}} {{revenue_3}}
{{operation_4}} {{revenue_4}}
{{operation_5}} {{revenue_5}}
{{operation_6}} {{revenue_6}}
{{operation_7}} {{revenue_7}}
{{operation_8}} {{revenue_8}}
{{operation_9}} {{revenue_9}}
{{operation_10}} {{revenue_10}}
```

### Other Business Operations

```
{{has_other_business_operations}}
{{other_business_details}}
```

### Subcontractor Information

```
{{subcontractors_hired}}
{{percentage_subcontracted}}
{{subcontractor_insurance_required}}
{{subcontractor_minimum_limit}}
{{subcontractor_work_type}}
```

### Experience

```
{{years_in_business_under_current_name}}
{{years_experience_in_operations}}
{{operated_under_different_name}}
{{previous_business_names}}
```

### Employees

```
{{full_time}}
{{part_time}}
```

---

## Step 3: Insurance History

### Current/Most Recent Policy

```
{{policy_type}}
{{policy_broker}}
{{policy_insurer}}
{{policy_expiry_date}}
{{expiring_premium}}
{{target_premium}}
{{renewal_offered}}
```

### Insurance Status

```
{{chk_new_venture}}
{{chk_without_insurance}}
{{chk_other_explanation}}
{{other_explanation}}
```

### Insurance Cancellation

```
{{insurance_cancelled}}
{{insurance_cancelled_explanation}}
```

### Other Policies (3 rows)

```
{{coverage_type_1}} {{other_insurer_1}} {{policy_number_1}} {{other_expiry_date_1}}
{{coverage_type_2}} {{other_insurer_2}} {{policy_number_2}} {{other_expiry_date_2}}
{{coverage_type_3}} {{other_insurer_3}} {{policy_number_3}} {{other_expiry_date_3}}
```

### Claims History (6 rows)

```
{{claim_date_1}} {{claim_type_1}} {{claim_description_1}} {{claim_amount_1}} {{claim_status_1}}
{{claim_date_2}} {{claim_type_2}} {{claim_description_2}} {{claim_amount_2}} {{claim_status_2}}
{{claim_date_3}} {{claim_type_3}} {{claim_description_3}} {{claim_amount_3}} {{claim_status_3}}
{{claim_date_4}} {{claim_type_4}} {{claim_description_4}} {{claim_amount_4}} {{claim_status_4}}
{{claim_date_5}} {{claim_type_5}} {{claim_description_5}} {{claim_amount_5}} {{claim_status_5}}
{{claim_date_6}} {{claim_type_6}} {{claim_description_6}} {{claim_amount_6}} {{claim_status_6}}
```

---

## Step 4: Other Exposures

### High Hazard Operations (Checkboxes)

```
{{chk_hazard_airport}}
{{chk_hazard_alarm_system}}
{{chk_hazard_asbestos}}
{{chk_hazard_blasting}}
{{chk_hazard_bridge_dam}}
{{chk_hazard_caisson}}
{{chk_hazard_cranes}}
{{chk_hazard_demolition}}
{{chk_hazard_dock}}
{{chk_hazard_excavation}}
{{chk_hazard_explosives}}
{{chk_hazard_fire_restoration}}
{{chk_hazard_gas_oil}}
{{chk_hazard_hot_tarring}}
{{chk_hazard_land_clearing}}
{{chk_hazard_mould}}
{{chk_hazard_pesticides}}
{{chk_hazard_pile_driving}}
{{chk_hazard_raising_moving}}
{{chk_hazard_shoring}}
{{chk_hazard_snow_removal}}
{{chk_hazard_sprinkler_system}}
{{chk_hazard_tunneling}}
{{chk_hazard_underpinning}}
{{chk_hazard_welding}}
```

### Operations in USA

```
{{has_usa_work}}
{{usa_work_description}}
```

### Operations in Foreign Countries (Other Than USA)

```
{{has_foreign_work}}
{{foreign_work_descript}}
```

### Design Exposure

```
{{chk_designer_yes}}
{{chk_designer_no}}
{{chk_code_agent_yes}}
{{chk_code_agent_no}}
```

### Performed by Others

```
{{chk_performed_others_yes}}
{{chk_performed_others_no}}
{{performed_by_others}}
{{performed_by_others_details}}
```

---

## Step 5: Location & Premises

### Physical Address

```
{{premises_address}}
{{premises_city}}
{{premises_province}}
{{premises_postal}}
```

### Broker Site Visit

```
{{broker_visited}}
{{chk_broker_visited_yes}}
{{chk_broker_visited_no}}
{{chk_broker_inside}}
{{chk_broker_outside}}
{{broker_visit_date}}
{{broker_assessment}}
```

### Operational Status

```
{{chk_operational_yes}}
{{chk_operational_no}}
{{not_operational_reason}}
```

### Renovations

```
{{chk_renovations_yes}}
{{chk_renovations_no}}
{{renovation_start_date}}
{{renovation_completion_date}}
{{renovation_description}}
{{chk_structural_work_yes}}
{{chk_structural_work_no}}
{{structural_details}}
{{renovation_value}}
{{chk_occupied_during_yes}}
{{chk_occupied_during_no}}
{{occupied_explain}}
{{chk_renovations_insured}}
{{chk_renovations_contractors}}
{{insured_experience}}
{{chk_contractors_cgl_yes}}
{{chk_contractors_cgl_no}}
```

### Building Information

```
{{ownership}}
{{building_type}}
{{year_built}}
{{square_footage}}
```

### Construction Details

```
{{construction_walls}}
{{construction_floors}}
{{construction_basement}}
{{construction_roof}}
{{roof_covering}}
{{stories}}
{{electrical_type}}
{{plumbing_type}}
{{heating_type}}
{{heating_fuel}}
```

### Building Updates

```
{{electrical_year}}
{{electrical_extent}}
{{plumbing_year}}
{{plumbing_extent}}
{{heating_year}}
{{heating_extent}}
{{roof_year}}
{{roof_extent}}
```

### Fire Protection

```
{{distance_to_hydrant}}
{{distance_to_fire_hall}}
{{chk_portable_extinguishers_yes}}
{{chk_portable_extinguishers_no}}
{{extinguishing_agent}}
{{chk_sprinkler_yes}}
{{chk_sprinkler_no}}
{{sprinkler_percentage}}
{{sprinkler_design_occupancy}}
{{chk_standpipe_yes}}
{{chk_standpipe_no}}
{{fire_alarm_type}}
```

### Crime Protection

```
{{burglar_alarm_type}}
{{safe_type}}
{{safe_class}}
{{other_protection}}
```

### Occupancy of Building

```
{{sq_ft_by_insured}}
{{occupied_as}}
{{sq_ft_by_others}}
{{occupant_1}}
{{occupant_2}}
{{occupant_3}}
{{occupant_4}}
{{occupant_5}}
{{chk_portion_vacant_yes}}
{{chk_portion_vacant_no}}
{{vacant_sq_ft}}
{{vacancy_reason}}
{{vacancy_duration}}
```

### Exposures (Surrounding Buildings)

```
{{left_distance}}
{{left_occupancy}}
{{right_distance}}
{{right_occupancy}}
{{behind_distance}}
{{behind_occupancy}}
{{front_distance}}
{{front_occupancy}}
{{chk_clear_all_directions}}
{{chk_exposures_unknown}}
```

---

## Step 6: Additional Parties

### Lease Agreements

```
{{chk_is_tenant_yes}}
{{chk_is_tenant_no}}
{{chk_lease_reviewed_yes}}
{{chk_lease_reviewed_no}}
```

### Mortgagees (3 rows)

```
{{mortgagee_name_address_1}}
{{mortgagee_interest_1}}
{{mortgagee_name_address_2}}
{{mortgagee_interest_2}}
{{mortgagee_name_address_3}}
{{mortgagee_interest_3}}
```

### Loss Payees (3 rows)

```
{{loss_payee_name_address_1}}
{{loss_payee_interest_1}}
{{loss_payee_name_address_2}}
{{loss_payee_interest_2}}
{{loss_payee_name_address_3}}
{{loss_payee_interest_3}}
```

### Additional Insureds (Liability) (3 rows)

```
{{additional_insured_name_address_1}}
{{additional_insured_with_respect_to_1}}
{{additional_insured_name_address_2}}
{{additional_insured_with_respect_to_2}}
{{additional_insured_name_address_3}}
{{additional_insured_with_respect_to_3}}
```

---

## Step 7: Coverage Schedule

### Section 7.1: Property Coverage - Coverage Options (Checkboxes)

```
{{chk_broad_form_all_risk}}
{{chk_named_perils}}
{{chk_actual_cash_value}}
{{chk_replacement_cost}}
{{chk_delete_same_site_clause}}
{{chk_sewer_backup}}
{{chk_flood}}
{{chk_earthquake}}
{{chk_blanket_coverage}}
{{chk_stated_amount_waiver}}
{{chk_bylaws}}
{{chk_extension_endorsement}}
```

### Section 7.1: Property Coverage - Building

```
{{chk_building_coverage}}
{{building_deductible}}
{{building_coinsurance}}
{{building_limit}}
```

### Section 7.1: Property Coverage - Contents

```
{{chk_contents_coverage}}
{{contents_deductible}}
{{equipment_limit}}
{{tenants_improvements_limit}}
{{stock_acv_limit}}
{{customers_goods_limit}}
{{contents_total}}
```

### Section 7.1: Property Coverage - Commercial Condominium Unit Owners

```
{{chk_condo_coverage}}
{{condo_a_deductible}}
{{condo_a_limit}}
{{condo_b_deductible}}
{{condo_b_limit}}
{{condo_c_deductible}}
{{condo_c_limit}}
```

### Section 7.1: Property Coverage - Electronic Data Processing Systems

```
{{chk_edp_coverage}}
{{edp_deductible}}
{{edp_limit}}
{{chk_off_premises_laptops}}
{{number_of_laptops}}
{{laptop_value}}
```

### Section 7.1: Property Coverage - Sign Floater

```
{{chk_sign_floater}}
{{sign_floater_deductible}}
{{sign_floater_limit}}
```

### Section 7.2: Multi-Peril Coverage

```
{{chk_cef_coverage}}
{{chk_cef_rc}}
{{cef_deductible}}
{{cef_limit}}
{{chk_rented_borrowed_equipment}}
{{rented_borrowed_equipment_limit}}
{{chk_rental_charge_reimbursement}}
{{rental_charge_reimbursement_limit}}
{{chk_contractors_loss_income}}
{{contractors_loss_income_limit}}
{{chk_permission_rent_loan}}
{{chk_tool_floater}}
{{tf_under_deductible}}
{{tf_under_limit}}
{{tf_over_deductible}}
{{tf_over_limit}}
{{chk_installation_floater}}
{{installation_project_deductible}}
{{installation_project_limit}}
{{installation_transit_limit}}
{{installation_other_limit}}
```

### Section 7.3: Business Interruption

#### ALS (Actual Loss Sustained)

```
{{chk_als_profits}}
{{chk_als_12_months}}
{{chk_als_18_months}}
{{chk_als_24_months}}
{{chk_als_include_ordinary_payroll}}
{{chk_als_payroll_90_days}}
{{chk_als_payroll_180_days}}
{{chk_als_off_premises_utilities}}
{{als_off_premises_utilities_limit}}
{{chk_als_contingent_recipient}}
{{als_contingent_recipient_limit}}
{{chk_als_contingent_contributing}}
{{als_contingent_contributing_limit}}
```

#### Profits - Specified Limit

```
{{chk_specified_profits}}
{{chk_specified_12_months}}
{{chk_specified_18_months}}
{{chk_specified_24_months}}
{{specified_limit}}
{{chk_specified_include_ordinary_payroll}}
{{chk_specified_payroll_90_days}}
{{specified_payroll_90_days_limit}}
{{chk_specified_payroll_180_days}}
{{specified_payroll_180_days_limit}}
{{chk_specified_off_premises_utilities}}
{{specified_off_premises_utilities_limit}}
{{chk_specified_contingent_contributing}}
{{specified_contingent_contributing_limit}}
{{chk_specified_gross_rent}}
{{specified_gross_rent_limit}}
{{chk_specified_extra_expense}}
{{specified_extra_expense_limit}}
```

### Section 7.4: Equipment Breakdown

```
{{chk_equipment_breakdown_quote_broadest}}
{{chk_equipment_breakdown_production_machinery}}
{{chk_equipment_breakdown_bi_follow_forms}}
{{equipment_breakdown_deductible}}
{{equipment_breakdown_limit}}
```

### Section 7.5: Crime Coverage

```
{{chk_crime_comprehensive_3d}}
{{chk_crime_form_a}}
{{chk_crime_form_b}}
{{chk_crime_third_party_client}}
{{crime_section1_deductible}}
{{crime_section1_limit}}
{{crime_section2_deductible}}
{{crime_section2_limit}}
{{crime_section3_deductible}}
{{crime_section3_limit}}
{{crime_section4_deductible}}
{{crime_section4_limit}}
{{crime_section5_deductible}}
{{crime_section5_limit}}
{{social_engineering_deductible}}
{{social_engineering_limit}}
```

### Section 7.6: Liability Coverage

```
{{chk_cgl_occurrence_form}}
{{chk_property_damage_only}}
{{chk_combined_pd_bi}}
{{cgl_deductible}}
{{cgl_limit}}
{{tenants_legal_sq_footage}}
{{tenants_legal_deductible}}
{{tenants_legal_limit}}
{{chk_notice_30_days}}
{{chk_notice_60_days}}
{{chk_hold_harmless_clause}}
{{hold_harmless_in_favour_of}}
{{chk_waiver_of_subrogation}}
{{waiver_subrogation_in_favour_of}}
{{chk_employers_bodily_injury}}
{{chk_voluntary_compensation}}
{{chk_employee_benefits_eo}}
{{chk_crane_hoist_liability}}
{{crane_expected_jobs}}
{{crane_average_lift}}
{{crane_maximum_lift}}
{{crane_required_limit}}
{{chk_xcu_removal}}
{{chk_rip_and_tear}}
{{chk_broad_form_completed_ops}}
{{chk_limited_pollution}}
{{chk_non_owned_auto}}
{{noa_deductible}}
{{noa_limit}}
{{chk_sef94}}
{{sef94_deductible}}
{{sef94_limit}}
{{chk_contractors_pollution}}
{{cpl_deductible}}
{{cpl_limit}}
{{chk_umbrella_liability}}
{{umbrella_sir}}
{{umbrella_limit}}
```

---

## Step 8: Review & Declarations

### Declaration/Signature

```
{{broker_name}}
{{applicant_name_position}}
{{chk_recommend_risk_yes}}
{{chk_recommend_risk_no}}
{{date}}
```

---

## Additional Sections (Not in current wizard steps)

### Design Services

```
{{provides_design_services}}
```

### XCU Information

```
{{xcu_exposure}}
{{xcu_details}}
```

---

## Notes

- **Checkbox placeholders** (starting with `chk_`) will display as ☑ (checked) or ☐ (unchecked)
- **Revenue breakdown** supports up to 10 operation rows
- **Other policies** supports 3 rows
- **Claims history** supports 6 rows
- **High hazard operations** has 25 different checkboxes
- **Design exposure** includes checkboxes for Registered Designer (Yes/No) and Registered Code Agent (Yes/No)
- **Performed by others** includes checkboxes for Yes/No responses
- **Broker site visit** includes checkboxes for Yes/No, Inside, Outside
- **Operational status** includes checkboxes for Yes/No
- **Renovations** includes multiple Yes/No checkbox pairs for various renovation questions
- All dollar amount fields are automatically formatted without currency symbols in the data, add $ in the template where needed
- Empty/unused rows in tables will display as blank fields
- **{{date}}** will automatically be replaced with the current date in "Month Day, Year" format (e.g., "January 23, 2026")

**Total Placeholders: 225+**
