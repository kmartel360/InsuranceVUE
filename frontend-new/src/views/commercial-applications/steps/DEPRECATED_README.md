# Deprecated Step Components

**Date Deprecated:** February 5, 2026

## Files Deprecated:
- Step1Business.vue.deprecated
- Step2Operations.vue.deprecated
- Step3InsuranceHistory.vue.deprecated
- Step4OtherExposures.vue.deprecated
- Step5Premises.vue.deprecated
- Step6AdditionalParties.vue.deprecated
- Step8Review.vue.deprecated

## Reason:
These hardcoded step components have been replaced by the **Dynamic Wizard System** which uses:
- `DynamicStep.vue` - Generic step renderer
- `DynamicForm.vue` - Form field renderer  
- `ApplicationWizard.vue` - Main wizard orchestrator
- Database-driven form schemas configured via Visual Builder

## Migration:
The old static step system has been fully migrated to the new dynamic wizard system. All commercial application workflows now use the wizard system accessible via `/clients/:clientCode/commercial-applications/:id`.

## Files Still Active:
- ✅ **DynamicStep.vue** - Active (main step renderer)
- ✅ **Step7Coverage.vue** - Active (hardcoded coverage component for special layouts)
- ✅ **ApplicationWizard.vue** - Active (wizard orchestrator)

## Safe to Delete:
After verifying no issues in production for 1-2 weeks, these `.deprecated` files can be safely deleted.

## Old Routes Removed:
- ❌ `/clients/:customerCode/commercial-applications/new?type=contractor_no_location`
- ❌ Hardcoded application type dropdowns in customer detail page

## New Routes Active:
- ✅ `/clients/:clientCode/commercial-applications/new` (selects type dynamically)
- ✅ `/clients/:clientCode/commercial-applications/:id` (edit existing)
