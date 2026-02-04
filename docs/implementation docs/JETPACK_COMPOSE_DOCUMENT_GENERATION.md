# Jetpack Compose Document Generation Implementation Guide

**Version:** 1.0  
**Date:** January 27, 2026  
**Reference:** frontend-new/src/components/GenerateDocumentDialog.vue  
**Context:** Launched from ClientDetailScreen (similar to DocumentsTab.vue)

## Overview

This guide translates the Vue 3/Vuetify document generation wizard to Jetpack Compose/Material 3. The implementation uses modern Android architecture components including ViewModel, State management, Kotlin Coroutines, and Material 3 design.

**Important:** This dialog is launched from the ClientDetailScreen with a pre-selected customer code, similar to the Vue implementation in `DocumentsTab.vue`:
```kotlin
GenerateDocumentDialog(
    viewModel = viewModel,
    preSelectedClient = customerCode,
    onDismiss = { showGenerateDialog = false },
    onGenerated = { 
        showGenerateDialog = false
        // Refresh documents list
        loadDocuments()
    }
)
```

## Flow Examples

### Example 1: Simple Template (No Policy Required)
**Template:** "Client Letter" - Text-only document with custom fields

```
1. Dialog Opens (Triggered from ClientDetailScreen)
   Pre-selected client: "CLI001"
   
   API Call #1: GET /api/document-categories?category_type=client_document
   Response:
   {
     "data": [
       {
         "id": 1,
         "name": "Certificates",
         "description": "Certificate documents",
         "category_type": "client_document",
         "requires_policy": true,
         "sort_order": 1,
         "is_active": true,
         "document_count": 45,
         "created_at": "2025-10-01",
         "updated_at": "2026-01-15"
       },
       {
         "id": 2,
         "name": "Letters",
         "description": "Client correspondence",
         "category_type": "client_document",
         "requires_policy": false,
         "sort_order": 2,
         "is_active": true,
         "document_count": 23,
         "created_at": "2025-10-01",
         "updated_at": "2026-01-10"
       },
       {
         "id": 3,
         "name": "Forms",
         "description": "Standard forms",
         "category_type": "client_document",
         "requires_policy": false,
         "sort_order": 3,
         "is_active": true,
         "document_count": 12,
         "created_at": "2025-10-01",
         "updated_at": "2025-12-20"
       }
     ]
   }
   
   API Call #2: GET /api/clients/CLI001
   Response:
   {
     "customer_code": "CLI001",
     "customer_type": "personal",
     "name": "John Smith",
     "first_name": "John",
     "last_name": "Smith",
     "first_name_2": null,
     "last_name_2": null,
     "company_name": "Smith Enterprises",
     "contact": null,
     "phone": "416-555-1234",
     "email": "john@smithent.com",
     "address": "123 Main Street, Toronto, ON M5V 1A1",
     "address1": "123 Main Street",
     "address2": null,
     "city": "Toronto",
     "province": "ON",
     "postal_code": "M5V 1A1",
     "active": true,
     "created_at": "2024-05-10",
     "updated_at": "2026-01-15",
     "version": 3
   }
   
   State Updated:
   - categories loaded
   - selectedClient = "CLI001"
   - selectedClientDetails = (client object)

2. Template Selection - STEP 1
   User selects "Letters" category (id: 2)
   
   API Call #3: GET /api/document-templates?category=Letters&is_active=true
   Response:
   {
     "data": [
       {
         "id": 5,
         "name": "Client Letter",
         "description": "Standard client letter template",
         "category": "Letters",
         "template_filename": "client_letter_template.docx",
         "file_size": 15000,
         "uploaded_at": "2025-11-15T10:30:00Z",
         "uploaded_by": "admin@example.com",
         "is_active": true,
         "requires_policy": false,
         "show_certificate_holder": false,
         "show_named_insured": false,
         "show_coverages": false,
         "version": 1,
         "field_count": 8,
         "extracted_variables": ["client_name", "client_address", "today_date"],
         "generation_count": 45,
         "last_generated_at": "2026-01-26T15:30:00Z",
         "created_at": "2025-11-15T10:30:00Z",
         "updated_at": "2026-01-20T14:22:00Z"
       },
       {
         "id": 6,
         "name": "Renewal Notice",
         "description": "Policy renewal notification letter",
         "category": "Letters",
         "template_filename": "renewal_notice_template.docx",
         "file_size": 18000,
         "uploaded_at": "2025-11-20T09:15:00Z",
         "uploaded_by": "admin@example.com",
         "is_active": true,
         "requires_policy": true,
         "show_certificate_holder": false,
         "show_named_insured": false,
         "show_coverages": false,
         "version": 1,
         "field_count": 12,
         "extracted_variables": ["client_name", "policy_number", "expiry_date"],
         "generation_count": 23,
         "last_generated_at": "2026-01-25T11:20:00Z",
         "created_at": "2025-11-20T09:15:00Z",
         "updated_at": "2026-01-18T16:10:00Z"
       }
     ],
     "total": 2,
     "page": 1,
     "per_page": 10,
     "pages": 1
   }
   
   State Updated:
   - templates = [Client Letter, Renewal Notice]
   - loadingTemplates = false
   
   User selects "Client Letter" template (id: 5)
   
   API Call #4: GET /api/document-templates/5
   Response:
   {
     "id": 5,
     "name": "Client Letter",
     "description": "Standard client letter template",
     "category": "Letters",
     "template_filename": "client_letter_template.docx",
     "template_path": "/path/to/templates/client_letter_template.docx",
     "file_size": 15000,
     "uploaded_at": "2025-11-15T10:30:00Z",
     "uploaded_by": "admin@example.com",
     "field_mappings": {
       "database_fields": [],
       "extracted_variables": ["client_name", "client_address", "today_date", "Subject", "Letter Date", "Include Footer"]
     },
     "custom_fields": {
       "fields": [
       {
         "name": "Subject",
         "field_type": "text",
         "default_value": "RE: Your Insurance Policy"
       },
       {
         "name": "Letter Date",
         "field_type": "date",
         "default_value": null
       },
       {
         "name": "Include Footer",
         "field_type": "checkbox",
         "default_value": false
       }
     ],
     "extracted_variables": ["client_name", "client_address", "today_date", "Subject", "Letter Date", "Include Footer"],
     "field_count": 8,
     "generation_count": 45,
     "created_at": "2025-11-15T10:30:00Z",
     "updated_at": "2026-01-20T14:22:00Z"
   }
   
   State Updated:
   - selectedTemplateId = 5
   - template = (full template object)
   
   Wizard Steps Calculated:
   - Step 1: Template Selection ✓
   - Step 2: Custom Fields (has 3 custom fields)
   - Step 3: Review
   Total: 3 steps
   
   canProceed = true (template selected)

3. Custom Fields - STEP 2
   No API calls needed - fields from template
   
   UI Renders:
   - OutlinedTextField for "Subject" (default: "RE: Your Insurance Policy")
   - OutlinedTextField for "Letter Date" (type: date)
   - Checkbox for "Include Footer" (default: false)
   
   User enters:
   - Subject: "RE: Policy Renewal Information"
   - Letter Date: "2026-01-27"
   - Include Footer: true
   
   State Updated:
   - customValues = {
       "Subject": "RE: Policy Renewal Information",
       "Letter Date": "2026-01-27",
       "Include Footer": true
     }
   
   canProceed = true (custom fields are optional)

4. Review - STEP 3
   No API calls - displays state
   
   Shows:
   - Template: Client Letter
   - Client: John Smith (CLI001)
   - Custom Fields:
     * Subject: RE: Policy Renewal Information
     * Letter Date: 2026-01-27
     * Include Footer: true
   
   User clicks "Generate Document"

5. Generation & Download
   API Call #5: POST /api/document-templates/5/generate
   Request Body:
   {
     "client_code": "CLI001",
     "policy_id": null,
     "custom_values": {
       "Subject": "RE: Policy Renewal Information",
       "Letter Date": "2026-01-27",
       "Include Footer": true
     },
     "certificate_holder": null,
     "named_insured": null
   }
   
   Response:
   {
     "message": "Document generated successfully",
     "document": {
       "id": 842,
       "filename": "Client_Letter_CLI001_20260127_143022.docx",
       "file_path": "/path/to/generated/Client_Letter_CLI001_20260127_143022.docx",
       "file_size": 24576,
       "download_url": "/api/documents/842/download",
       "client_customer_code": "CLI001",
       "policy_id": null,
       "uploaded_at": "2026-01-27T14:30:22Z"
     }
   }
   
   State Updated:
   - generating = false
   
   API Call #6: GET /api/documents/842/download
   Response: (Binary file stream)
   Headers:
   - Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
   - Content-Disposition: attachment; filename="Client_Letter_CLI001_20260127_143022.docx"
   - Content-Length: 24576
   
   File saved to: Downloads/Client_Letter_CLI001_20260127_143022.docx
   
   Dialog closes
   onGenerated() callback fires
   ClientDetailScreen refreshes documents list
```

### Example 2: Policy-Required Template with Certificate Holder
**Template:** "Certificate of Insurance" - Requires policy, certificate holder, and coverages

```
1. Dialog Opens
   Pre-selected client: "CLI001"
   
   API Call #1: GET /api/templates/categories
   Response: (same as Example 1)
   
   API Call #2: GET /api/clients/CLI001
   Response: (same as Example 1)
   
   State Updated:
   - categories loaded
   - selectedClient = "CLI001"
   - selectedClientDetails = (client object)

2. Template Selection - STEP 1
   User selects "Certificates" category (id: 1)
   
   API Call #3: GET /api/templates?category_id=1
   Response:
   {
     "data": [
       {
         "id": 8,
         "name": "Certificate of Insurance",
         "category_id": 1,
         "requires_policy": true,
         "show_certificate_holder": true,
         "show_named_insured": false,
         "show_coverages": true,
         "file_size": 42000,
         "field_count": 25,
         "extracted_variables": ["policy_number", "insurance_company", "certificate_holder_name", "coverage_amounts"],
         "generation_count": 156
       },
       {
         "id": 9,
         "name": "Additional Insured Certificate",
         "category_id": 1,
         "requires_policy": true,
         "show_certificate_holder": true,
         "show_named_insured": true,
         "show_coverages": true,
         "file_size": 45000,
         "field_count": 28,
         "extracted_variables": ["policy_number", "named_insured_name", "certificate_holder_name"],
         "generation_count": 89
       }
     ],
     "total": 2,
     "page": 1,
     "per_page": 10,
     "pages": 1
   }
   
   User selects "Certificate of Insurance" (id: 8)
   
   API Call #4: GET /api/templates/8
   Response:
   {
     "id": 8,
     "name": "Certificate of Insurance",
     "category_id": 1,
     "category_name": "Certificates",
     "description": "Standard ACORD-style certificate",
     "filename": "certificate_of_insurance.docx",
     "file_size": 42000,
     "requires_policy": true,
     "show_certificate_holder": true,
     "show_named_insured": false,
     "show_coverages": true,
     "custom_fields": [],
     "extracted_variables": [
       "client_name", "client_address",
       "policy_number", "policy_type", "insurance_company",
       "effective_date", "expiry_date",
       "certificate_holder_name", "certificate_holder_address",
       "general_aggregate", "each_occurrence",
       "products_completed_ops", "personal_advertising_injury"
     ],
     "field_count": 25,
     "generation_count": 156,
     "created_at": "2025-10-01T08:00:00Z",
     "updated_at": "2026-01-15T11:45:00Z"
   }
   
   State Updated:
   - selectedTemplateId = 8
   - template = (full template object)
   
   Wizard Steps Calculated:
   - Step 1: Template Selection ✓
   - Step 2: Policy Selection (requires_policy = true)
   - Step 3: Certificate Details (show_certificate_holder = true, show_coverages = true)
   - Step 4: Review (no custom fields)
   Total: 4 steps
   
   Since requires_policy = true, system automatically loads policies:
   
   API Call #5: GET /api/policies?customer_code=CLI001
   Response:
   [
     {
       "id": 123,
       "version": 1,
       "client_customer_code": "CLI001",
       "policy_number": "CGL-2026-001234",
       "line_of_business_id": 1,
       "line_of_business": "Commercial General Liability",
       "start_date": "2026-01-01",
       "expiry_date": "2027-01-01",
       "is_renewal": false,
       "premium": "5500.00",
       "latest_premium": "5500.00",
       "is_active": true,
       "commission_rate": "0.1500",
       "statement_month": null,
       "insurance_company_id": 5,
       "insurance_company": "ABC Insurance Company",
       "actual_commission": null,
       "has_commercial_coverage": true,
       "created_at": "2025-12-15",
       "updated_at": "2026-01-05"
     },
     {
       "id": 124,
       "version": 1,
       "client_customer_code": "CLI001",
       "policy_number": "PROP-2026-005678",
       "line_of_business_id": 3,
       "line_of_business": "Commercial Property",
       "start_date": "2026-01-01",
       "expiry_date": "2027-01-01",
       "is_renewal": false,
       "premium": "3200.00",
       "latest_premium": "3200.00",
       "is_active": true,
       "commission_rate": "0.1200",
       "statement_month": null,
       "insurance_company_id": 8,
       "insurance_company": "XYZ Insurance Group",
       "actual_commission": null,
       "has_commercial_coverage": false,
       "created_at": "2025-12-15",
       "updated_at": "2026-01-05"
     }
   ]
   
   State Updated:
   - policies = [CGL policy, Property policy]
   - loadingPolicies = false
   
   Since show_certificate_holder = true, system also loads contacts:
   
   API Call #6: GET /api/contacts
   Response:
   {
     "data": [
       {
         "id": 42,
         "name": "ABC Construction Ltd",
         "address1": "123 Main Street",
         "address2": "Suite 200",
         "city": "Toronto",
         "province": "ON",
         "postal_code": "M5V 1A1",
         "created_at": "2025-08-15"
       },
       {
         "id": 43,
         "name": "XYZ Contractors Inc",
         "address1": "456 Oak Avenue",
         "address2": null,
         "city": "Toronto",
         "province": "ON",
         "postal_code": "M4B 2C3",
         "created_at": "2025-09-20"
       },
       {
         "id": 44,
         "name": "Building Management Corp",
         "address1": "789 King St West",
         "address2": "Floor 10",
         "city": "Toronto",
         "province": "ON",
         "postal_code": "M5H 1A1",
         "created_at": "2025-10-05"
       }
     ],
     "pagination": {
       "page": 1,
       "per_page": 50,
       "total": 3,
       "pages": 1
     }
   }
   
   State Updated:
   - contacts = [ABC Construction, XYZ Contractors, Building Management]
   - loadingContacts = false
   
   canProceed = true

3. Policy Selection - STEP 2
   UI displays 2 policies in list
   
   User clicks Policy #123 (CGL-2026-001234)
   
   State Updated:
   - selectedPolicy = 123
   - selectedPolicyDetails = (policy object)
   
   Since show_coverages = true AND policy selected, system loads coverage:
   
   API Call #7: GET /api/policies/123/commercial-coverage
   Response:
   {
     "id": 42,
     "policy_id": 123,
     "description_of_operations": "General contracting services",
     "insurance_company_id": 5,
     "insurance_company_name": "ABC Insurance Company",
     "liability_data": {
       "general_aggregate": 2000000.00,
       "each_occurrence": 1000000.00,
       "damage_to_rented_premises": 100000.00,
       "medical_expense": 5000.00,
       "personal_and_advertising_injury_liability": 1000000.00,
       "products_and_completed_operations_aggregate": 2000000.00
     },
     "property_data": null,
     "additional_coverages": null,
     "custom_coverages": null,
     "created_at": "2025-12-15",
     "updated_at": "2026-01-05"
   }
   
   State Updated:
   - commercialCoverage = (coverage object)
   - loadingCoverage = false
   
   Context card appears showing:
   - Client: John Smith (CLI001)
   - Policy: CGL-2026-001234 (ABC Insurance Company - Commercial General Liability)
   
   canProceed = true

4. Certificate Details - STEP 3
   No additional API calls - data already loaded
   
   UI renders three sections:
   
   a) Certificate Holder (Optional)
      Dropdown with 3 contacts:
      - ABC Construction Ltd
      - XYZ Contractors Inc
      - Building Management Corp
      
      User selects "ABC Construction Ltd" (id: 42)
      
      State Updated:
      - selectedCertificateHolder = 42
      - certificateHolderDetails = contacts[0]
      
      Details card shows:
      ABC Construction Ltd
      123 Main Street
      Suite 200
      Toronto, ON M5V 1A1
   
   b) Named Insured (Not shown - show_named_insured = false)
   
   c) Commercial Coverages (Display Only)
      Shows formatted coverage from API Call #7:
      
      Liability Coverage:
      - General Aggregate: $2,000,000
      - Each Occurrence: $1,000,000
      - Products & Completed Operations: $2,000,000
      - Personal & Advertising Injury: $1,000,000
      - Damage to Rented Premises: $100,000
      - Medical Expense: $5,000
      
      (Property Coverage section not shown - property_data is null)
   
   canProceed = true (certificate fields are optional)

5. Review - STEP 4
   No API calls - displays current state
   
   Shows:
   - Template: Certificate of Insurance
   - Client: John Smith (CLI001)
   - Policy: CGL-2026-001234 (ABC Insurance Company - Commercial General Liability)
   - Certificate Holder: ABC Construction Ltd
   
   User clicks "Generate Document"

6. Generation & Download
   API Call #8: POST /api/documents/generate
   Request Body:
   {
     "template_id": 8,
     "customer_code": "CLI001",
     "policy_id": 123,
     "certificate_holder_id": 42,
     "named_insured_id": null,
     "custom_values": {}
   }
   
   Response:
   {
     "document_id": 843,
     "filename": "Certificate_CLI001_CGL-2026-001234_20260127_143520.docx",
     "customer_code": "CLI001",
     "policy_id": 123,
     "policy_number": "CGL-2026-001234",
     "category_id": 1,
     "category_name": "Certificates",
     "template_id": 8,
     "template_name": "Certificate of Insurance",
     "file_size": 48256,
     "notes": "Generated certificate for ABC Construction Ltd",
     "created_at": "2026-01-27T14:35:20Z"
   }
   
   State Updated:
   - generating = false
   
   API Call #9: GET /api/documents/843/download
   Response: (Binary file stream)
   Headers:
   - Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
   - Content-Disposition: attachment; filename="Certificate_CLI001_CGL-2026-001234_20260127_143520.docx"
   - Content-Length: 48256
   
   Backend populated Word template with:
   - Client info: John Smith, CLI001, (client address from database)
   - Policy info: CGL-2026-001234, ABC Insurance Company, Commercial General Liability
   - Effective Date: 2026-01-01, Expiry Date: 2027-01-01
   - Certificate Holder:
     * ABC Construction Ltd
     * 123 Main Street, Suite 200
     * Toronto, ON M5V 1A1
   - Coverage amounts:
     * General Aggregate: $2,000,000
     * Each Occurrence: $1,000,000
     * Products & Completed Operations: $2,000,000
     * Personal & Advertising Injury: $1,000,000
     * Damage to Rented Premises: $100,000
     * Medical Expense: $5,000
   
   File saved to: Downloads/Certificate_CLI001_CGL-2026-001234_20260127_143520.docx
   
   Dialog closes
   onGenerated() callback fires
   ClientDetailScreen shows success message
   Documents list refreshes showing new certificate
```

### Example 3: Template with Named Insured (Different from Certificate Holder)
**Template:** "Additional Insured Certificate"

```
1. Dialog Opens & Template Selection - STEPS 1
   Same as Example 2, but user selects "Additional Insured Certificate" (id: 9)
   
   API Call #4: GET /api/templates/9
   Response:
   {
     "id": 9,
     "name": "Additional Insured Certificate",
     "category_id": 1,
     "category_name": "Certificates",
     "description": "Certificate showing additional insured parties",
     "filename": "additional_insured_certificate.docx",
     "file_size": 45000,
     "requires_policy": true,
     "show_certificate_holder": true,
     "show_named_insured": true,  // ← Both certificate holder AND named insured
     "show_coverages": true,
     "custom_fields": [
       {
         "name": "Project Name",
         "field_type": "text",
         "default_value": null
       },
       {
         "name": "Project Location",
         "field_type": "text",
         "default_value": null
       }
     ],
     "extracted_variables": [
       "client_name", "policy_number", "insurance_company",
       "certificate_holder_name", "certificate_holder_address",
       "named_insured_name", "named_insured_address",
       "project_name", "project_location",
       "general_aggregate", "each_occurrence"
     ],
     "field_count": 28,
     "generation_count": 89,
     "created_at": "2025-11-10T09:30:00Z",
     "updated_at": "2026-01-22T16:10:00Z"
   }
   
   Wizard Steps Calculated:
   - Step 1: Template Selection ✓
   - Step 2: Policy Selection (requires_policy = true)
   - Step 3: Certificate Details (show_certificate_holder = true, show_named_insured = true, show_coverages = true)
   - Step 4: Custom Fields (has 2 custom fields)
   - Step 5: Review
   Total: 5 steps
   
   Policies and contacts loaded automatically (same as Example 2)

2. Policy Selection - STEP 2
   User selects Policy #123 (CGL-2026-001234)
   
   API Call #7: GET /api/policies/123/commercial-coverage
   Response: (same as Example 2)
   
   State Updated:
   - selectedPolicy = 123
   - selectedPolicyDetails = (policy object)
   - commercialCoverage = (coverage object)

3. Certificate Details - STEP 3
   UI renders three sections:
   
   a) Certificate Holder (Optional)
      User selects "ABC Construction Ltd" (id: 42)
      
      State Updated:
      - selectedCertificateHolder = 42
      - certificateHolderDetails = contacts[0]
      
      Details card shows:
      ABC Construction Ltd
      123 Main Street, Suite 200
      Toronto, ON M5V 1A1
   
   b) Named Insured (Optional) ← NOW SHOWN
      Checkbox: "Named Insured same as Certificate Holder"
      User leaves it UNCHECKED
      
      Dropdown appears with contacts:
      - ABC Construction Ltd
      - XYZ Contractors Inc
      - Building Management Corp
      
      User selects "XYZ Contractors Inc" (id: 43)
      
      State Updated:
      - sameAsHolder = false
      - selectedNamedInsured = 43
      - namedInsuredDetails = contacts[1]
      
      Details card shows:
      XYZ Contractors Inc
      456 Oak Avenue
      Toronto, ON M4B 2C3
      
      UI now shows TWO separate contact cards:
      1. Certificate Holder: ABC Construction Ltd
      2. Named Insured: XYZ Contractors Inc
   
   c) Commercial Coverages (Display Only)
      (same as Example 2)
   
   canProceed = true

4. Custom Fields - STEP 4
   UI renders custom fields from template:
   
   OutlinedTextField: "Project Name"
   User enters: "Downtown Office Tower Construction"
   
   OutlinedTextField: "Project Location"
   User enters: "100 Bay Street, Toronto, ON"
   
   State Updated:
   - customValues = {
       "Project Name": "Downtown Office Tower Construction",
       "Project Location": "100 Bay Street, Toronto, ON"
     }
   
   canProceed = true

5. Review - STEP 5
   Shows:
   - Template: Additional Insured Certificate
   - Client: John Smith (CLI001)
   - Policy: CGL-2026-001234 (ABC Insurance Company - Commercial General Liability)
   - Certificate Holder: ABC Construction Ltd
   - Named Insured: XYZ Contractors Inc (different from Certificate Holder)
   - Custom Fields:
     * Project Name: Downtown Office Tower Construction
     * Project Location: 100 Bay Street, Toronto, ON
   
   User clicks "Generate Document"

6. Generation & Download
   API Call #8: POST /api/documents/generate
   Request Body:
   {
     "template_id": 9,
     "customer_code": "CLI001",
     "policy_id": 123,
     "certificate_holder_id": 42,  // ABC Construction Ltd
     "named_insured_id": 43,       // XYZ Contractors Inc (different)
     "custom_values": {
       "Project Name": "Downtown Office Tower Construction",
       "Project Location": "100 Bay Street, Toronto, ON"
     }
   }
   
   Response:
   {
     "document_id": 844,
     "filename": "Additional_Insured_CLI001_CGL-2026-001234_20260127_144015.docx",
     "customer_code": "CLI001",
     "policy_id": 123,
     "policy_number": "CGL-2026-001234",
     "category_id": 1,
     "category_name": "Certificates",
     "template_id": 9,
     "template_name": "Additional Insured Certificate",
     "file_size": 52480,
     "notes": "Additional Insured certificate for Downtown Office Tower Construction",
     "created_at": "2026-01-27T14:40:15Z"
   }
   
   API Call #9: GET /api/documents/844/download
   Response: (Binary file stream)
   Headers:
   - Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
   - Content-Disposition: attachment; filename="Additional_Insured_CLI001_CGL-2026-001234_20260127_144015.docx"
   - Content-Length: 52480
   
   Backend populated Word template with:
   - Client info: John Smith, CLI001
   - Policy info: CGL-2026-001234, ABC Insurance Company, Effective: 2026-01-01, Expiry: 2027-01-01
   - Certificate Holder (Recipient):
     * ABC Construction Ltd
     * 123 Main Street, Suite 200
     * Toronto, ON M5V 1A1
   - Named Insured (Additional Insured Party):
     * XYZ Contractors Inc
     * 456 Oak Avenue
     * Toronto, ON M4B 2C3
   - Project Details:
     * Project Name: Downtown Office Tower Construction
     * Project Location: 100 Bay Street, Toronto, ON
   - Coverage amounts: (same as Example 2)
   
   File saved to: Downloads/Additional_Insured_CLI001_CGL-2026-001234_20260127_144015.docx
   
   Dialog closes
   onGenerated() callback fires
   Documents list refreshes
```

## How Data is Handled

### Custom Fields
Custom fields are dynamically rendered based on the template's `custom_fields` array:

**Backend Response:**
```json
{
  "id": 5,
  "name": "Client Letter",
  "custom_fields": [
    {
      "name": "Subject",
      "field_type": "text",
      "default_value": "RE: Your Insurance Policy"
    },
    {
      "name": "Letter Date",
      "field_type": "date",
      "default_value": null
    },
    {
      "name": "Include Footer",
      "field_type": "checkbox",
      "default_value": false
    }
  ]
}
```

**Android Implementation:**
```kotlin
// ViewModel stores custom values as Map<String, Any>
customValues = mapOf(
    "Subject" to "RE: Policy Renewal",
    "Letter Date" to "2026-01-27",
    "Include Footer" to true
)

// Sent to backend in GenerateDocumentRequest
{
  "template_id": 5,
  "customer_code": "CLI001",
  "custom_values": {
    "Subject": "RE: Policy Renewal",
    "Letter Date": "2026-01-27",
    "Include Footer": true
  }
}
```

**UI Rendering:**
- Text fields → `OutlinedTextField`
- Date fields → `OutlinedTextField` with date keyboard (or DatePicker)
- Checkbox fields → `Checkbox` with label

### Commercial Coverage
Commercial coverage is **display-only** - shown to user but not editable. Data flows from backend:

**Flow:**
1. User selects policy → `loadCommercialCoverage(policyId)` called
2. API request: `GET /api/policies/{policyId}/commercial-coverage`
3. Response stored in state: `commercialCoverage: CommercialCoverageDTO?`
4. UI displays formatted coverage amounts (read-only)

**Backend Response:**
```json
{
  "liability_data": {
    "general_aggregate": 2000000.00,
    "each_occurrence": 1000000.00,
    "products_and_completed_operations_aggregate": 2000000.00,
    "personal_and_advertising_injury_liability": 1000000.00
  },
  "property_data": {
    "building_limit": 500000.00,
    "contents_limit": 250000.00
  }
}
```

**Android Implementation:**
```kotlin
// ContactDTO
@JsonClass(generateAdapter = true)
data class ContactDTO(
    @Json(name = "id") val id: Int,
    @Json(name = "name") val name: String,
    @Json(name = "address1") val address1: String?,
    @Json(name = "address2") val address2: String?,
    @Json(name = "city") val city: String?,
    @Json(name = "province") val province: String?,
    @Json(name = "postal_code") val postalCode: String?,
    @Json(name = "created_at") val createdAt: String?
)

// CommercialCoverageDTO
@JsonClass(generateAdapter = true)
data class CommercialCoverageDTO(
    @Json(name = "liability_data") val liabilityData: LiabilityDataDTO?,
    @Json(name = "property_data") val propertyData: PropertyDataDTO?
)

@JsonClass(generateAdapter = true)
data class LiabilityDataDTO(
    @Json(name = "general_aggregate") val generalAggregate: Double?,
    @Json(name = "each_occurrence") val eachOccurrence: Double?,
    @Json(name = "products_and_completed_operations_aggregate") val productsAndCompletedOperationsAggregate: Double?,
    @Json(name = "personal_and_advertising_injury_liability") val personalAndAdvertisingInjuryLiability: Double?
)

// UI displays as formatted currency (read-only cards)
Text("General Aggregate: $${generalAggregate.formatCurrency()}")
```

**Purpose:** Allows user to verify coverage amounts before generating certificate documents.

### Certificate Holder & Named Insured
Both are **optional** contact selections, only shown if template requires them:

**Template Flags:**
- `show_certificate_holder: Boolean?` - Show certificate holder dropdown
- `show_named_insured: Boolean?` - Show named insured dropdown

**Flow:**
1. Template requires contacts → `loadContacts()` called if needed
2. API request: `GET /api/contacts` (loads all contacts from database)
3. Response stored: `contacts: List<ContactDTO>`
4. Dropdowns populate with all available contact names
5. When selected, full contact details displayed below dropdown

**Important:** Contacts are NOT filtered by client. All contacts in the database are available for selection on any certificate, allowing flexibility in designating certificate holders and named insureds.

**Special Case - "Same as Holder":**
```kotlin
// User checks "Same as Holder" checkbox
if (sameAsHolder) {
    selectedNamedInsured = selectedCertificateHolder
    namedInsuredDetails = certificateHolderDetails
}

// Sent to backend
{
  "certificate_holder_id": 42,
  "named_insured_id": 42  // Same ID
}
```

**Backend Response (Contact):**
```json
{
  "id": 42,
  "name": "ABC Construction Ltd",
  "address1": "123 Main Street",
  "address2": "Suite 200",
  "city": "Toronto",
  "province": "ON",
  "postal_code": "M5V 1A1",
  "created_at": "2025-08-15"
}
```

**Note:** Contacts are NOT tied to clients. They are loaded from the global contacts database, allowing any contact to be used as a certificate holder or named insured for any client's documents.

**Android Implementation:**
```kotlin
// State management
selectedCertificateHolder: Int? = null  // Contact ID
certificateHolderDetails: ContactDTO? = null  // Full contact object
selectedNamedInsured: Int? = null
namedInsuredDetails: ContactDTO? = null
sameAsHolder: Boolean = false

// UI shows:
// 1. Dropdown to select contact
// 2. Details card with formatted address (if selected)
// 3. Checkbox for "Same as Holder" (if both fields shown)
```

**Sent to Backend:**
Only the contact IDs are sent (nullable):
```json
{
  "template_id": 8,
  "customer_code": "CLI001",
  "policy_id": 123,
  "certificate_holder_id": 42,
  "named_insured_id": 42,
  "custom_values": {}
}
```

Backend looks up contact details by ID and populates Word template placeholders.

## Architecture

### Stack
- **UI Framework:** Jetpack Compose with Material 3
- **Architecture:** MVVM (Model-View-ViewModel)
- **State Management:** State hoisting with ViewModel
- **Navigation:** Multi-step wizard with state-based navigation
- **Networking:** Retrofit with Moshi for JSON
- **Async:** Kotlin Coroutines and Flow

### Component Structure
```
ClientDetailScreen (Parent Screen)
├── DocumentsSection
│   ├── "Generate Document" Button
│   └── Documents List
└── GenerateDocumentDialog (When opened)
    ├── DocumentGenerationViewModel
    ├── WizardStepper (Composable)
    ├── ContextCard (Composable)
    ├── TemplateSelectionStep (Composable)
    ├── ClientSelectionStep (SKIPPED - pre-selected from parent)
    ├── PolicySelectionStep (Composable - if required)
    ├── CertificateDetailsStep (Composable - if required)
    ├── CustomFieldsStep (Composable - if template has fields)
    └── ReviewStep (Composable)
```

### Usage from ClientDetailScreen

```kotlin
@Composable
fun ClientDetailScreen(
    customerCode: String,
    viewModel: ClientDetailViewModel = viewModel()
) {
    var showGenerateDialog by remember { mutableStateOf(false) }
    val documentGenerationViewModel: DocumentGenerationViewModel = viewModel()
    
    Scaffold(
        topBar = { /* Client details header */ },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = { showGenerateDialog = true },
                icon = { Icon(Icons.Default.Add, "Generate") },
                text = { Text("Generate Document") }
            )
        }
    ) { padding ->
        // Client details content
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            // Client info cards...
            
            // Documents section
            DocumentsSection(
                customerCode = customerCode,
                onGenerateClick = { showGenerateDialog = true }
            )
        }
    }
    
    // Generate Document Dialog (launched from this screen)
    if (showGenerateDialog) {
        GenerateDocumentDialog(
            viewModel = documentGenerationViewModel,
            preSelectedClient = customerCode,  // Pre-populate from screen
            onDismiss = { showGenerateDialog = false },
            onGenerated = {
                showGenerateDialog = false
                // Refresh documents list
                viewModel.loadDocuments()
            }
        )
    }
}
```

## Vue to Compose Pattern Mappings

| Vue Pattern | Jetpack Compose Equivalent |
|------------|---------------------------|
| `ref()` | `mutableStateOf()` |
| `computed()` | `derivedStateOf()` |
| `watch()` | `LaunchedEffect` |
| `v-model` | Two-way binding with `onValueChange` |
| `props` | Function parameters |
| `emit` | Callback functions |
| `v-if` / `v-show` | `if` statement in Composable |
| `v-for` | `items.forEach { }` or `LazyColumn` |
| VDialog | `Dialog` or `AlertDialog` |
| VStepper | Custom stepper or Accompanist |
| VTextField | `OutlinedTextField` |
| VSelect | `ExposedDropdownMenuBox` |
| VAutocomplete | Custom with `OutlinedTextField` + `DropdownMenu` |
| VList | `LazyColumn` with list items |
| VCard | `Card` or `Surface` |
| VAlert | Custom alert with `Card` |

## Data Models

### Wizard State
```kotlin
data class DocumentGenerationState(
    val isDialogOpen: Boolean = false,
    val currentStep: Int = 1,
    val totalSteps: Int = 1,
    
    // Template selection
    val categories: List<CategoryDTO> = emptyList(),
    val templates: List<TemplateDTO> = emptyList(),
    val selectedCategory: Int? = null,
    val selectedTemplateId: Int? = null,
    val template: TemplateDTO? = null,
    
    // Client selection
    val clientSearch: String = "",
    val clientSearchResults: List<ClientSearchResult> = emptyList(),
    val selectedClient: String? = null,
    val selectedClientDetails: ClientSearchResult? = null,
    
    // Policy selection
    val policies: List<PolicySummary> = emptyList(),
    val selectedPolicy: Int? = null,
    val selectedPolicyDetails: PolicySummary? = null,
    
    // Certificate details
    val contacts: List<ContactDTO> = emptyList(),
    val selectedCertificateHolder: Int? = null,
    val certificateHolderDetails: ContactDTO? = null,
    val selectedNamedInsured: Int? = null,
    val namedInsuredDetails: ContactDTO? = null,
    val sameAsHolder: Boolean = false,
    val commercialCoverage: CommercialCoverageDTO? = null,
    
    // Custom fields
    val customValues: Map<String, Any> = emptyMap(),
    
    // Loading states
    val loadingCategories: Boolean = false,
    val loadingTemplates: Boolean = false,
    val searchingClients: Boolean = false,
    val loadingPolicies: Boolean = false,
    val loadingContacts: Boolean = false,
    val loadingCoverage: Boolean = false,
    val generating: Boolean = false,
    
    // Error handling
    val error: String? = null
)

// Wizard steps
enum class WizardStep(val key: String, val title: String) {
    TEMPLATE("template", "Select Template"),
    CLIENT("client", "Select Client"),
    POLICY("policy", "Select Policy"),
    CERTIFICATE("certificate", "Certificate Details"),
    CUSTOM("custom", "Custom Fields"),
    REVIEW("review", "Review")
}

data class WizardStepInfo(
    val step: WizardStep,
    val number: Int,
    val canProceed: Boolean
)
```

### Supporting Models (from previous validation)
```kotlin
// Use the corrected models from Android model validation:
// - TemplateDTO (with all fields including show_* flags)
// - CategoryDTO
// - ClientSearchResult
// - PolicySummary
// - ContactDTO
// - CommercialCoverageDTO
// - CustomFieldDTO
```

## ViewModel Implementation

```kotlin
class DocumentGenerationViewModel(
    private val templateApi: TemplateApi,
    private val clientApi: ClientApi,
    private val policyApi: PolicyApi,
    private val contactApi: ContactApi,
    private val documentApi: DocumentApi
) : ViewModel() {
    
    private val _state = MutableStateFlow(DocumentGenerationState())
    val state: StateFlow<DocumentGenerationState> = _state.asStateFlow()
    
    // Computed properties (using derivedStateOf in Composable)
    val wizardSteps: StateFlow<List<WizardStepInfo>> = state.map { s ->
        buildWizardSteps(s)
    }.stateIn(viewModelScope, SharingStarted.Lazily, emptyList())
    
    init {
        loadCategories()
    }
    
    // === Template Selection ===
    
    fun loadCategories() {
        viewModelScope.launch {
            _state.update { it.copy(loadingCategories = true, error = null) }
            try {
                val response = templateApi.listCategories()
                if (response.isSuccessful && response.body() != null) {
                    _state.update { 
                        it.copy(
                            categories = response.body()!!,
                            loadingCategories = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            loadingCategories = false,
                            error = "Failed to load categories"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        loadingCategories = false,
                        error = "Error loading categories: ${e.message}"
                    )
                }
            }
        }
    }
    
    fun selectCategory(categoryId: Int) {
        _state.update { 
            it.copy(
                selectedCategory = categoryId,
                selectedTemplateId = null,
                template = null
            )
        }
        loadTemplates(categoryId)
    }
    
    private fun loadTemplates(categoryId: Int) {
        viewModelScope.launch {
            _state.update { it.copy(loadingTemplates = true, error = null) }
            try {
                val response = templateApi.listTemplates(categoryId = categoryId)
                if (response.isSuccessful && response.body() != null) {
                    _state.update { 
                        it.copy(
                            templates = response.body()!!.data,
                            loadingTemplates = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            loadingTemplates = false,
                            error = "Failed to load templates"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        loadingTemplates = false,
                        error = "Error loading templates: ${e.message}"
                    )
                }
            }
        }
    }
    
    fun selectTemplate(templateId: Int) {
        _state.update { it.copy(selectedTemplateId = templateId) }
        loadFullTemplate(templateId)
    }
    
    private fun loadFullTemplate(templateId: Int) {
        viewModelScope.launch {
            _state.update { it.copy(loadingTemplates = true, error = null) }
            try {
                val response = templateApi.getTemplate(templateId)
                if (response.isSuccessful && response.body() != null) {
                    val template = response.body()!!
                    _state.update { 
                        it.copy(
                            template = template,
                            loadingTemplates = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            loadingTemplates = false,
                            error = "Failed to load template details"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        loadingTemplates = false,
                        error = "Error loading template: ${e.message}"
                    )
                }
            }
        }
    }
    
    // === Client Selection ===
    
    fun updateClientSearch(query: String) {
        _state.update { it.copy(clientSearch = query) }
    }
    
    fun searchClients() {
        val query = _state.value.clientSearch
        if (query.length < 2) return
        
        viewModelScope.launch {
            _state.update { it.copy(searchingClients = true, error = null) }
            try {
                val response = clientApi.searchClients(query)
                if (response.isSuccessful && response.body() != null) {
                    _state.update { 
                        it.copy(
                            clientSearchResults = response.body()!!,
                            searchingClients = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            searchingClients = false,
                            error = "Failed to search clients"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        searchingClients = false,
                        error = "Error searching clients: ${e.message}"
                    )
                }
            }
        }
    }
    
    fun selectClient(client: ClientSearchResult) {
        _state.update { 
            it.copy(
                selectedClient = client.customerCode,
                selectedClientDetails = client
            )
        }
        
        // Load policies if needed
        if (_state.value.template?.requiresPolicy == true) {
            loadPolicies(client.customerCode)
        }
        
        // Load contacts if needed
        if (needsContacts()) {
            loadContacts()
        }
    }
    
    // === Policy Selection ===
    
    private fun loadPolicies(customerCode: String) {
        viewModelScope.launch {
            _state.update { it.copy(loadingPolicies = true, error = null) }
            try {
                val response = policyApi.listPolicies(customerCode)
                if (response.isSuccessful && response.body() != null) {
                    _state.update { 
                        it.copy(
                            policies = response.body()!!,
                            loadingPolicies = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            loadingPolicies = false,
                            error = "Failed to load policies"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        loadingPolicies = false,
                        error = "Error loading policies: ${e.message}"
                    )
                }
            }
        }
    }
    
    fun selectPolicy(policy: PolicySummary) {
        _state.update { 
            it.copy(
                selectedPolicy = policy.id,
                selectedPolicyDetails = policy
            )
        }
        
        // Load commercial coverage if needed
        if (_state.value.template?.showCoverages == true) {
            loadCommercialCoverage(policy.id)
        }
    }
    
    // === Certificate Details ===
    
    private fun loadContacts() {
        viewModelScope.launch {
            _state.update { it.copy(loadingContacts = true, error = null) }
            try {
                val response = contactApi.listContacts()
                if (response.isSuccessful && response.body() != null) {
                    _state.update { 
                        it.copy(
                            contacts = response.body()!!,
                            loadingContacts = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            loadingContacts = false,
                            error = "Failed to load contacts"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        loadingContacts = false,
                        error = "Error loading contacts: ${e.message}"
                    )
                }
            }
        }
    }
    
    fun selectCertificateHolder(contactId: Int?) {
        _state.update { 
            it.copy(
                selectedCertificateHolder = contactId,
                certificateHolderDetails = it.contacts.find { c -> c.id == contactId }
            )
        }
    }
    
    fun selectNamedInsured(contactId: Int?) {
        _state.update { 
            it.copy(
                selectedNamedInsured = contactId,
                namedInsuredDetails = it.contacts.find { c -> c.id == contactId }
            )
        }
    }
    
    fun toggleSameAsHolder(value: Boolean) {
        _state.update { it.copy(sameAsHolder = value) }
        if (value) {
            _state.update { 
                it.copy(
                    selectedNamedInsured = it.selectedCertificateHolder,
                    namedInsuredDetails = it.certificateHolderDetails
                )
            }
        }
    }
    
    private fun loadCommercialCoverage(policyId: Int) {
        viewModelScope.launch {
            _state.update { it.copy(loadingCoverage = true, error = null) }
            try {
                val response = policyApi.getCommercialCoverage(policyId)
                if (response.isSuccessful && response.body() != null) {
                    _state.update { 
                        it.copy(
                            commercialCoverage = response.body(),
                            loadingCoverage = false
                        )
                    }
                } else {
                    _state.update { 
                        it.copy(
                            loadingCoverage = false,
                            commercialCoverage = null
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        loadingCoverage = false,
                        error = "Error loading coverage: ${e.message}"
                    )
                }
            }
        }
    }
    
    // === Custom Fields ===
    
    fun updateCustomValue(fieldName: String, value: Any) {
        _state.update { 
            it.copy(
                customValues = it.customValues.toMutableMap().apply {
                    put(fieldName, value)
                }
            )
        }
    }
    
    // === Navigation ===
    
    fun nextStep() {
        val current = _state.value.currentStep
        if (current < _state.value.totalSteps) {
            _state.update { it.copy(currentStep = current + 1) }
        }
    }
    
    fun previousStep() {
        val current = _state.value.currentStep
        if (current > 1) {
            _state.update { it.copy(currentStep = current - 1) }
        }
    }
    
    fun canProceed(): Boolean {
        val s = _state.value
        val steps = buildWizardSteps(s)
        val currentStepInfo = steps.find { it.number == s.currentStep }
        return currentStepInfo?.canProceed ?: false
    }
    
    // === Document Generation ===
    
    fun generateDocument() {
        viewModelScope.launch {
            _state.update { it.copy(generating = true, error = null) }
            try {
                val s = _state.value
                val request = GenerateDocumentRequest(
                    templateId = s.selectedTemplateId!!,
                    customerCode = s.selectedClient,
                    policyId = s.selectedPolicy,
                    certificateHolderId = s.selectedCertificateHolder,
                    namedInsuredId = if (s.sameAsHolder) s.selectedCertificateHolder else s.selectedNamedInsured,
                    customValues = s.customValues
                )
                
                val response = documentApi.generateDocument(request)
                if (response.isSuccessful && response.body() != null) {
                    val generatedDoc = response.body()!!
                    // Download the file
                    downloadDocument(generatedDoc.documentId)
                    // Close dialog
                    closeDialog()
                } else {
                    _state.update { 
                        it.copy(
                            generating = false,
                            error = "Failed to generate document"
                        )
                    }
                }
            } catch (e: Exception) {
                _state.update { 
                    it.copy(
                        generating = false,
                        error = "Error generating document: ${e.message}"
                    )
                }
            }
        }
    }
    
    private suspend fun downloadDocument(documentId: Int) {
        try {
            val response = documentApi.downloadDocument(documentId)
            if (response.isSuccessful && response.body() != null) {
                // Save file to downloads folder
                // Implementation depends on Android version and permissions
                // Use MediaStore API for Android 10+
                val fileName = response.headers()["Content-Disposition"]
                    ?.substringAfter("filename=")
                    ?.trim('"') ?: "document_$documentId.docx"
                
                // Save to downloads
                saveToDownloads(response.body()!!.bytes(), fileName)
            }
        } catch (e: Exception) {
            _state.update { 
                it.copy(error = "Error downloading document: ${e.message}")
            }
        }
    }
    
    private fun saveToDownloads(bytes: ByteArray, fileName: String) {
        // Implementation using MediaStore API or other download manager
        // This is Android-specific code
    }
    
    // === Dialog Control ===
    
    fun openDialog(preSelectedClient: String? = null) {
        _state.update { 
            it.copy(
                isDialogOpen = true,
                selectedClient = preSelectedClient,
                currentStep = 1  // Always start at template selection
            )
        }
        
        // Load categories for template selection
        loadCategories()
        
        // If client is pre-selected, load client details and contacts
        if (preSelectedClient != null) {
            viewModelScope.launch {
                try {
                    // Load client details
                    val response = clientApi.getClient(preSelectedClient)
                    if (response.isSuccessful && response.body() != null) {
                        _state.update {
                            it.copy(
                                selectedClientDetails = response.body()
                            )
                        }
                    }
                    
                    // Load contacts for certificate holder/named insured
                    if (needsContacts()) {
                        loadContacts(preSelectedClient)
                    }
                } catch (e: Exception) {
                    _state.update {
                        it.copy(error = "Error loading client: ${e.message}")
                    }
                }
            }
        }
    }
    
    fun closeDialog() {
        _state.update { DocumentGenerationState() }
    }
    
    fun resetWizard() {
        _state.update { 
            it.copy(
                currentStep = 1,
                selectedCategory = null,
                selectedTemplateId = null,
                template = null,
                clientSearch = "",
                clientSearchResults = emptyList(),
                selectedClient = null,
                selectedClientDetails = null,
                policies = emptyList(),
                selectedPolicy = null,
                selectedPolicyDetails = null,
                contacts = emptyList(),
                selectedCertificateHolder = null,
                certificateHolderDetails = null,
                selectedNamedInsured = null,
                namedInsuredDetails = null,
                sameAsHolder = false,
                commercialCoverage = null,
                customValues = emptyMap()
            )
        }
    }
    
    // === Helper Functions ===
    
    private fun buildWizardSteps(s: DocumentGenerationState): List<WizardStepInfo> {
        val steps = mutableListOf<WizardStepInfo>()
        var stepNumber = 1
        
        // Template selection (always first)
        steps.add(WizardStepInfo(
            step = WizardStep.TEMPLATE,
            number = stepNumber++,
            canProceed = s.selectedTemplateId != null && s.template != null
        ))
        
        val template = s.template
        if (template == null) {
            _state.update { it.copy(totalSteps = steps.size) }
            return steps
        }
        
        // CLIENT STEP SKIPPED - pre-selected from ClientDetailScreen
        // The client is already set via preSelectedClient parameter
        
        // Policy selection (if required)
        if (template.requiresPolicy == true) {
            steps.add(WizardStepInfo(
                step = WizardStep.POLICY,
                number = stepNumber++,
                canProceed = s.selectedPolicy != null
            ))
        }
        
        // Certificate details (if any are needed)
        if (template.showCertificateHolder == true || 
            template.showNamedInsured == true || 
            template.showCoverages == true) {
            steps.add(WizardStepInfo(
                step = WizardStep.CERTIFICATE,
                number = stepNumber++,
                canProceed = true // Certificate fields are optional
            ))
        }
        
        // Custom fields (if any exist)
        val customFields = template.customFields ?: emptyList()
        if (customFields.isNotEmpty()) {
            steps.add(WizardStepInfo(
                step = WizardStep.CUSTOM,
                number = stepNumber++,
                canProceed = true // Custom fields can be empty
            ))
        }
        
        // Review (always last)
        steps.add(WizardStepInfo(
            step = WizardStep.REVIEW,
            number = stepNumber++,
            canProceed = true
        ))
        
        _state.update { it.copy(totalSteps = steps.size) }
        return steps
    }
    
    private fun needsContacts(): Boolean {
        val template = _state.value.template ?: return false
        return template.showCertificateHolder == true || template.showNamedInsured == true
    }
}
```

## Composable UI Components

### Main Dialog Composable

```kotlin
@Composable
fun GenerateDocumentDialog(
    viewModel: DocumentGenerationViewModel = viewModel(),
    preSelectedClient: String? = null,  // Customer code from ClientDetailScreen
    onDismiss: () -> Unit,
    onGenerated: () -> Unit  // Callback to refresh documents list
) {
    val state by viewModel.state.collectAsState()
    val wizardSteps by viewModel.wizardSteps.collectAsState()
    
    // Open dialog with pre-selected client when composed
    LaunchedEffect(preSelectedClient) {
        if (preSelectedClient != null) {
            viewModel.openDialog(preSelectedClient)
        }
    }
    
    if (state.isDialogOpen) {
        Dialog(
            onDismissRequest = onDismiss,
            properties = DialogProperties(
                usePlatformDefaultWidth = false,
                dismissOnBackPress = true,
                dismissOnClickOutside = false
            )
        ) {
            Surface(
                modifier = Modifier
                    .fillMaxWidth(0.95f)
                    .fillMaxHeight(0.9f),
                shape = MaterialTheme.shapes.large,
                tonalElevation = 6.dp
            ) {
                Column(
                    modifier = Modifier.fillMaxSize()
                ) {
                    // Header
                    TopAppBar(
                        title = { Text("Generate Document") },
                        navigationIcon = {
                            IconButton(onClick = onDismiss) {
                                Icon(Icons.Default.Close, "Close")
                            }
                        }
                    )
                    
                    // Stepper
                    WizardStepper(
                        steps = wizardSteps,
                        currentStep = state.currentStep,
                        modifier = Modifier.padding(16.dp)
                    )
                    
                    // Context Cards (show client info since pre-selected)
                    if (state.selectedClientDetails != null || state.selectedPolicyDetails != null) {
                        ContextCards(
                            client = state.selectedClientDetails,
                            policy = state.selectedPolicyDetails,
                            modifier = Modifier.padding(horizontal = 16.dp)
                        )
                    }
                    
                    // Step Content
                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .padding(16.dp)
                            .verticalScroll(rememberScrollState())
                    ) {
                        when (wizardSteps.find { it.number == state.currentStep }?.step) {
                            WizardStep.TEMPLATE -> TemplateSelectionStep(
                                state = state,
                                onCategorySelected = viewModel::selectCategory,
                                onTemplateSelected = viewModel::selectTemplate
                            )
                            // CLIENT STEP SKIPPED - already pre-selected from ClientDetailScreen
                            WizardStep.POLICY -> PolicySelectionStep(
                                state = state,
                                onPolicySelected = viewModel::selectPolicy
                            )
                            WizardStep.CERTIFICATE -> CertificateDetailsStep(
                                state = state,
                                onCertificateHolderSelected = viewModel::selectCertificateHolder,
                                onNamedInsuredSelected = viewModel::selectNamedInsured,
                                onSameAsHolderToggled = viewModel::toggleSameAsHolder
                            )
                            WizardStep.CUSTOM -> CustomFieldsStep(
                                state = state,
                                onValueChanged = viewModel::updateCustomValue
                            )
                            WizardStep.REVIEW -> ReviewStep(state = state)
                            null -> {}
                        }
                    }
                    
                    // Error display
                    if (state.error != null) {
                        Card(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.errorContainer
                            )
                        ) {
                            Text(
                                text = state.error!!,
                                modifier = Modifier.padding(16.dp),
                                color = MaterialTheme.colorScheme.onErrorContainer
                            )
                        }
                    }
                    
                    // Actions
                    Divider()
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (state.currentStep > 1) {
                            OutlinedButton(
                                onClick = viewModel::previousStep,
                                modifier = Modifier.weight(1f)
                            ) {
                                Icon(
                                    Icons.Default.ArrowBack,
                                    contentDescription = null,
                                    modifier = Modifier.size(ButtonDefaults.IconSize)
                                )
                                Spacer(Modifier.width(8.dp))
                                Text("Back")
                            }
                        } else {
                            Spacer(Modifier.weight(1f))
                        }
                        
                        OutlinedButton(
                            onClick = onDismiss,
                            modifier = Modifier.weight(1f)
                        ) {
                            Text("Cancel")
                        }
                        
                        if (state.currentStep < state.totalSteps) {
                            Button(
                                onClick = viewModel::nextStep,
                                enabled = viewModel.canProceed(),
                                modifier = Modifier.weight(1f)
                            ) {
                                Text("Next")
                                Spacer(Modifier.width(8.dp))
                                Icon(
                                    Icons.Default.ArrowForward,
                                    contentDescription = null,
                                    modifier = Modifier.size(ButtonDefaults.IconSize)
                                )
                            }
                        } else {
                            Button(
                                onClick = {
                                    viewModel.generateDocument()
                                    // Success handled in ViewModel, calls onGenerated
                                },
                                enabled = !state.generating,
                                modifier = Modifier.weight(1f)
                            ) {
                                if (state.generating) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(16.dp),
                                        color = MaterialTheme.colorScheme.onPrimary
                                    )
                                } else {
                                    Icon(
                                        Icons.Default.Add,
                                        contentDescription = null,
                                        modifier = Modifier.size(ButtonDefaults.IconSize)
                                    )
                                    Spacer(Modifier.width(8.dp))
                                    Text("Generate")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    
    // Listen for successful generation
    LaunchedEffect(state.generating) {
        if (!state.generating && state.error == null && state.isDialogOpen) {
            // Check if a document was just generated
            // You might need to add a "generated" flag to state
            onGenerated()
        }
    }
}
```

### Wizard Stepper

```kotlin
@Composable
fun WizardStepper(
    steps: List<WizardStepInfo>,
    currentStep: Int,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        steps.forEachIndexed { index, step ->
            // Step circle
            Box(
                modifier = Modifier
                    .size(32.dp)
                    .background(
                        color = when {
                            step.number < currentStep -> MaterialTheme.colorScheme.primary
                            step.number == currentStep -> MaterialTheme.colorScheme.primary
                            else -> MaterialTheme.colorScheme.surfaceVariant
                        },
                        shape = CircleShape
                    ),
                contentAlignment = Alignment.Center
            ) {
                if (step.number < currentStep) {
                    Icon(
                        Icons.Default.Check,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onPrimary,
                        modifier = Modifier.size(16.dp)
                    )
                } else {
                    Text(
                        text = "${step.number}",
                        color = if (step.number == currentStep) 
                            MaterialTheme.colorScheme.onPrimary 
                        else 
                            MaterialTheme.colorScheme.onSurfaceVariant,
                        style = MaterialTheme.typography.labelSmall
                    )
                }
            }
            
            // Connector line
            if (index < steps.size - 1) {
                Divider(
                    modifier = Modifier
                        .weight(1f)
                        .padding(horizontal = 4.dp),
                    color = if (step.number < currentStep) 
                        MaterialTheme.colorScheme.primary 
                    else 
                        MaterialTheme.colorScheme.surfaceVariant
                )
            }
        }
    }
    
    // Step title
    Text(
        text = steps.find { it.number == currentStep }?.step?.title ?: "",
        style = MaterialTheme.typography.titleMedium,
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = 8.dp),
        textAlign = TextAlign.Center
    )
}
```

### Context Cards

```kotlin
@Composable
fun ContextCards(
    client: ClientSearchResult?,
    policy: PolicySummary?,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        // Client card
        if (client != null) {
            Card(
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.secondaryContainer
                )
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Person,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSecondaryContainer
                    )
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text(
                            text = "Client",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSecondaryContainer
                        )
                        Text(
                            text = client.displayName,
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSecondaryContainer
                        )
                        Text(
                            text = client.customerCode,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSecondaryContainer
                        )
                    }
                }
            }
        }
        
        // Policy card
        if (policy != null) {
            Card(
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.tertiaryContainer
                )
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Description,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onTertiaryContainer
                    )
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text(
                            text = "Policy",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onTertiaryContainer
                        )
                        Text(
                            text = policy.policyNumber,
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onTertiaryContainer
                        )
                        Text(
                            text = "${policy.insuranceCompanyName} • ${policy.policyTypeName}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onTertiaryContainer
                        )
                    }
                }
            }
        }
    }
}
```

### Template Selection Step

```kotlin
@Composable
fun TemplateSelectionStep(
    state: DocumentGenerationState,
    onCategorySelected: (Int) -> Unit,
    onTemplateSelected: (Int) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Select Document Template",
                style = MaterialTheme.typography.titleMedium
            )
            
            // Category dropdown
            ExposedDropdownMenuBox(
                expanded = false,
                onExpandedChange = { }
            ) {
                var expanded by remember { mutableStateOf(false) }
                
                OutlinedTextField(
                    value = state.categories.find { it.id == state.selectedCategory }?.name ?: "",
                    onValueChange = { },
                    readOnly = true,
                    label = { Text("Category") },
                    trailingIcon = {
                        Icon(Icons.Default.ArrowDropDown, "Expand")
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .menuAnchor()
                        .clickable { expanded = true }
                )
                
                DropdownMenu(
                    expanded = expanded,
                    onDismissRequest = { expanded = false },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    state.categories.forEach { category ->
                        DropdownMenuItem(
                            text = { Text(category.name) },
                            onClick = {
                                onCategorySelected(category.id)
                                expanded = false
                            }
                        )
                    }
                }
            }
            
            // Template dropdown
            ExposedDropdownMenuBox(
                expanded = false,
                onExpandedChange = { }
            ) {
                var expanded by remember { mutableStateOf(false) }
                
                OutlinedTextField(
                    value = state.templates.find { it.id == state.selectedTemplateId }?.name ?: "",
                    onValueChange = { },
                    readOnly = true,
                    label = { Text("Template") },
                    enabled = state.selectedCategory != null,
                    trailingIcon = {
                        Icon(Icons.Default.ArrowDropDown, "Expand")
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .menuAnchor()
                        .clickable { 
                            if (state.selectedCategory != null) {
                                expanded = true
                            }
                        }
                )
                
                DropdownMenu(
                    expanded = expanded,
                    onDismissRequest = { expanded = false },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    state.templates.forEach { template ->
                        DropdownMenuItem(
                            text = {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(template.name)
                                    if (template.requiresPolicy == true) {
                                        AssistChip(
                                            onClick = { },
                                            label = { Text("Requires Policy", style = MaterialTheme.typography.labelSmall) },
                                            enabled = false
                                        )
                                    }
                                }
                            },
                            onClick = {
                                onTemplateSelected(template.id)
                                expanded = false
                            }
                        )
                    }
                }
            }
            
            // Info messages
            if (state.selectedCategory != null && state.templates.isEmpty() && !state.loadingTemplates) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Default.Info, "Info")
                        Spacer(Modifier.width(8.dp))
                        Text("No templates available for this category.")
                    }
                }
            }
            
            if (state.selectedCategory == null) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Default.Info, "Info")
                        Spacer(Modifier.width(8.dp))
                        Text("Please select a document category to see available templates.")
                    }
                }
            }
        }
    }
}
```

### Client Selection Step

```kotlin
@Composable
fun ClientSelectionStep(
    state: DocumentGenerationState,
    onSearchChanged: (String) -> Unit,
    onSearch: () -> Unit,
    onClientSelected: (ClientSearchResult) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Select Client",
                style = MaterialTheme.typography.titleMedium
            )
            
            // Search field
            OutlinedTextField(
                value = state.clientSearch,
                onValueChange = onSearchChanged,
                label = { Text("Search Clients") },
                placeholder = { Text("Search by name, code, or company...") },
                leadingIcon = {
                    Icon(Icons.Default.Search, "Search")
                },
                trailingIcon = {
                    if (state.clientSearch.isNotEmpty()) {
                        IconButton(onClick = { onSearchChanged("") }) {
                            Icon(Icons.Default.Clear, "Clear")
                        }
                    }
                },
                modifier = Modifier.fillMaxWidth(),
                keyboardOptions = KeyboardOptions(
                    imeAction = ImeAction.Search
                ),
                keyboardActions = KeyboardActions(
                    onSearch = { onSearch() }
                )
            )
            
            // Search results
            if (state.clientSearchResults.isNotEmpty()) {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 300.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    items(state.clientSearchResults) { client ->
                        Card(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { onClientSelected(client) },
                            colors = if (state.selectedClient == client.customerCode) {
                                CardDefaults.cardColors(
                                    containerColor = MaterialTheme.colorScheme.primaryContainer
                                )
                            } else {
                                CardDefaults.cardColors()
                            }
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(12.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    Icons.Default.Person,
                                    contentDescription = null
                                )
                                Spacer(Modifier.width(12.dp))
                                Column {
                                    Text(
                                        text = client.displayName,
                                        style = MaterialTheme.typography.bodyLarge
                                    )
                                    Text(
                                        text = client.customerCode,
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }
                }
            } else if (state.clientSearch.isNotEmpty() && !state.searchingClients) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Default.Info, "Info")
                        Spacer(Modifier.width(8.dp))
                        Text("No clients found. Try a different search term.")
                    }
                }
            }
            
            if (state.searchingClients) {
                Box(
                    modifier = Modifier.fillMaxWidth(),
                    contentAlignment = Alignment.Center
                ) {
                    CircularProgressIndicator()
                }
            }
        }
    }
}
```

### Policy Selection Step

```kotlin
@Composable
fun PolicySelectionStep(
    state: DocumentGenerationState,
    onPolicySelected: (PolicySummary) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Select Policy",
                style = MaterialTheme.typography.titleMedium
            )
            
            when {
                state.loadingPolicies -> {
                    Box(
                        modifier = Modifier.fillMaxWidth(),
                        contentAlignment = Alignment.Center
                    ) {
                        CircularProgressIndicator()
                    }
                }
                state.policies.isNotEmpty() -> {
                    LazyColumn(
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(max = 400.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        items(state.policies) { policy ->
                            Card(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { onPolicySelected(policy) },
                                colors = if (state.selectedPolicy == policy.id) {
                                    CardDefaults.cardColors(
                                        containerColor = MaterialTheme.colorScheme.primaryContainer
                                    )
                                } else {
                                    CardDefaults.cardColors()
                                }
                            ) {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(12.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Icon(
                                        Icons.Default.Description,
                                        contentDescription = null
                                    )
                                    Spacer(Modifier.width(12.dp))
                                    Column {
                                        Text(
                                            text = policy.policyNumber,
                                            style = MaterialTheme.typography.bodyLarge
                                        )
                                        Text(
                                            text = "${policy.insuranceCompanyName} • ${policy.policyTypeName}",
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
                state.policies.isEmpty() -> {
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                Icons.Default.Warning,
                                "Warning",
                                tint = MaterialTheme.colorScheme.onErrorContainer
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                "No policies found for this client.",
                                color = MaterialTheme.colorScheme.onErrorContainer
                            )
                        }
                    }
                }
            }
        }
    }
}
```

### Certificate Details Step

```kotlin
@Composable
fun CertificateDetailsStep(
    state: DocumentGenerationState,
    onCertificateHolderSelected: (Int?) -> Unit,
    onNamedInsuredSelected: (Int?) -> Unit,
    onSameAsHolderToggled: (Boolean) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Certificate Details",
                style = MaterialTheme.typography.titleMedium
            )
            
            // Certificate Holder section
            if (state.template?.showCertificateHolder == true) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(Icons.Default.Business, "Certificate Holder")
                            Spacer(Modifier.width(8.dp))
                            Text(
                                text = "Certificate Holder",
                                style = MaterialTheme.typography.titleSmall
                            )
                            Spacer(Modifier.width(8.dp))
                            AssistChip(
                                onClick = { },
                                label = { Text("Optional", style = MaterialTheme.typography.labelSmall) },
                                enabled = false
                            )
                        }
                        
                        // Dropdown
                        ExposedDropdownMenuBox(
                            expanded = false,
                            onExpandedChange = { }
                        ) {
                            var expanded by remember { mutableStateOf(false) }
                            
                            OutlinedTextField(
                                value = state.contacts.find { it.id == state.selectedCertificateHolder }?.fullName ?: "",
                                onValueChange = { },
                                readOnly = true,
                                label = { Text("Select Certificate Holder") },
                                trailingIcon = {
                                    Icon(Icons.Default.ArrowDropDown, "Expand")
                                },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .menuAnchor()
                                    .clickable { expanded = true }
                            )
                            
                            DropdownMenu(
                                expanded = expanded,
                                onDismissRequest = { expanded = false },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                DropdownMenuItem(
                                    text = { Text("None") },
                                    onClick = {
                                        onCertificateHolderSelected(null)
                                        expanded = false
                                    }
                                )
                                state.contacts.forEach { contact ->
                                    DropdownMenuItem(
                                        text = { Text(contact.fullName) },
                                        onClick = {
                                            onCertificateHolderSelected(contact.id)
                                            expanded = false
                                        }
                                    )
                                }
                            }
                        }
                        
                        // Details card
                        if (state.certificateHolderDetails != null) {
                            Card(
                                colors = CardDefaults.cardColors(
                                    containerColor = MaterialTheme.colorScheme.secondaryContainer
                                )
                            ) {
                                Column(
                                    modifier = Modifier.padding(12.dp)
                                ) {
                                    Text(
                                        text = state.certificateHolderDetails.name,
                                        style = MaterialTheme.typography.bodyLarge,
                                        fontWeight = FontWeight.Bold
                                    )
                                    if (!state.certificateHolderDetails.address1.isNullOrEmpty()) {
                                        Spacer(Modifier.height(4.dp))
                                        Text(
                                            text = buildString {
                                                append(state.certificateHolderDetails.address1)
                                                if (!state.certificateHolderDetails.address2.isNullOrEmpty()) {
                                                    append("\n${state.certificateHolderDetails.address2}")
                                                }
                                                if (!state.certificateHolderDetails.city.isNullOrEmpty() || 
                                                    !state.certificateHolderDetails.province.isNullOrEmpty()) {
                                                    append("\n")
                                                    if (!state.certificateHolderDetails.city.isNullOrEmpty()) {
                                                        append(state.certificateHolderDetails.city)
                                                    }
                                                    if (!state.certificateHolderDetails.province.isNullOrEmpty()) {
                                                        if (!state.certificateHolderDetails.city.isNullOrEmpty()) {
                                                            append(", ")
                                                        }
                                                        append(state.certificateHolderDetails.province)
                                                    }
                                                    if (!state.certificateHolderDetails.postalCode.isNullOrEmpty()) {
                                                        append(" ${state.certificateHolderDetails.postalCode}")
                                                    }
                                                }
                                            },
                                            style = MaterialTheme.typography.bodySmall
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
            
            // Named Insured section
            if (state.template?.showNamedInsured == true) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(Icons.Default.Person, "Named Insured")
                            Spacer(Modifier.width(8.dp))
                            Text(
                                text = "Named Insured",
                                style = MaterialTheme.typography.titleSmall
                            )
                            Spacer(Modifier.width(8.dp))
                            AssistChip(
                                onClick = { },
                                label = { Text("Optional", style = MaterialTheme.typography.labelSmall) },
                                enabled = false
                            )
                        }
                        
                        // Same as holder checkbox
                        if (state.template?.showCertificateHolder == true && state.selectedCertificateHolder != null) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier.clickable { 
                                    onSameAsHolderToggled(!state.sameAsHolder) 
                                }
                            ) {
                                Checkbox(
                                    checked = state.sameAsHolder,
                                    onCheckedChange = onSameAsHolderToggled
                                )
                                Text("Named Insured same as Certificate Holder")
                            }
                        }
                        
                        // Dropdown (if not same as holder)
                        if (!state.sameAsHolder) {
                            ExposedDropdownMenuBox(
                                expanded = false,
                                onExpandedChange = { }
                            ) {
                                var expanded by remember { mutableStateOf(false) }
                                
                                OutlinedTextField(
                                    value = state.contacts.find { it.id == state.selectedNamedInsured }?.fullName ?: "",
                                    onValueChange = { },
                                    readOnly = true,
                                    label = { Text("Select Named Insured") },
                                    trailingIcon = {
                                        Icon(Icons.Default.ArrowDropDown, "Expand")
                                    },
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .menuAnchor()
                                        .clickable { expanded = true }
                                )
                                
                                DropdownMenu(
                                    expanded = expanded,
                                    onDismissRequest = { expanded = false },
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    DropdownMenuItem(
                                        text = { Text("None") },
                                        onClick = {
                                            onNamedInsuredSelected(null)
                                            expanded = false
                                        }
                                    )
                                    state.contacts.forEach { contact ->
                                        DropdownMenuItem(
                                            text = { Text(contact.fullName) },
                                            onClick = {
                                                onNamedInsuredSelected(contact.id)
                                                expanded = false
                                            }
                                        )
                                    }
                                }
                            }
                            
                            // Details card
                            if (state.namedInsuredDetails != null) {
                                Card(
                                    colors = CardDefaults.cardColors(
                                        containerColor = MaterialTheme.colorScheme.secondaryContainer
                                    )
                                ) {
                                    Column(
                                        modifier = Modifier.padding(12.dp)
                                    ) {
                                        Text(
                                            text = state.namedInsuredDetails.name,
                                            style = MaterialTheme.typography.bodyLarge,
                                            fontWeight = FontWeight.Bold
                                        )
                                        // Address rendering similar to certificate holder
                                    }
                                }
                            }
                        } else if (state.certificateHolderDetails != null) {
                            // Info card
                            Card(
                                colors = CardDefaults.cardColors(
                                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                                )
                            ) {
                                Row(
                                    modifier = Modifier.padding(16.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Icon(Icons.Default.Info, "Info")
                                    Spacer(Modifier.width(8.dp))
                                    Column {
                                        Text(
                                            text = "${state.certificateHolderDetails.name} will be used as the Named Insured.",
                                            style = MaterialTheme.typography.bodyMedium
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
            
            // Commercial Coverage display
            if (state.template?.showCoverages == true) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(Icons.Default.Shield, "Commercial Coverages")
                            Spacer(Modifier.width(8.dp))
                            Text(
                                text = "Commercial Coverages",
                                style = MaterialTheme.typography.titleSmall
                            )
                        }
                        
                        when {
                            state.loadingCoverage -> {
                                Card(
                                    colors = CardDefaults.cardColors(
                                        containerColor = MaterialTheme.colorScheme.surface
                                    )
                                ) {
                                    Row(
                                        modifier = Modifier.padding(16.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        CircularProgressIndicator(modifier = Modifier.size(20.dp))
                                        Spacer(Modifier.width(8.dp))
                                        Text("Loading coverage details...")
                                    }
                                }
                            }
                            state.commercialCoverage != null -> {
                                // Liability coverage
                                state.commercialCoverage.liabilityData?.let { liability ->
                                    Text(
                                        text = "Liability Coverage",
                                        style = MaterialTheme.typography.titleSmall,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Card(
                                        colors = CardDefaults.cardColors(
                                            containerColor = MaterialTheme.colorScheme.surface
                                        )
                                    ) {
                                        Column(modifier = Modifier.padding(12.dp)) {
                                            liability.generalAggregate?.let {
                                                CoverageItem("General Aggregate", it)
                                            }
                                            liability.eachOccurrence?.let {
                                                CoverageItem("Each Occurrence", it)
                                            }
                                            liability.productsAndCompletedOperationsAggregate?.let {
                                                CoverageItem("Products & Completed Operations", it)
                                            }
                                            liability.personalAndAdvertisingInjuryLiability?.let {
                                                CoverageItem("Personal & Advertising Injury", it)
                                            }
                                        }
                                    }
                                }
                                
                                // Property coverage
                                state.commercialCoverage.propertyData?.let { property ->
                                    Text(
                                        text = "Property Coverage",
                                        style = MaterialTheme.typography.titleSmall,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Card(
                                        colors = CardDefaults.cardColors(
                                            containerColor = MaterialTheme.colorScheme.surface
                                        )
                                    ) {
                                        Column(modifier = Modifier.padding(12.dp)) {
                                            property.buildingLimit?.let {
                                                CoverageItem("Building Limit", it)
                                            }
                                            property.contentsLimit?.let {
                                                CoverageItem("Contents Limit", it)
                                            }
                                        }
                                    }
                                }
                            }
                            else -> {
                                Card(
                                    colors = CardDefaults.cardColors(
                                        containerColor = MaterialTheme.colorScheme.errorContainer
                                    )
                                ) {
                                    Row(
                                        modifier = Modifier.padding(16.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Icon(
                                            Icons.Default.Warning,
                                            "Warning",
                                            tint = MaterialTheme.colorScheme.onErrorContainer
                                        )
                                        Spacer(Modifier.width(8.dp))
                                        Text(
                                            "No commercial coverage data found for this policy.",
                                            color = MaterialTheme.colorScheme.onErrorContainer
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
            
            // No certificate details needed
            if (state.template?.showCertificateHolder != true && 
                state.template?.showNamedInsured != true && 
                state.template?.showCoverages != true) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Default.Info, "Info")
                        Spacer(Modifier.width(8.dp))
                        Text("No certificate details required for this template.")
                    }
                }
            }
        }
    }
}

@Composable
private fun CoverageItem(label: String, value: Double) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium
        )
        Text(
            text = "$${value.toLong().toString().replace(Regex("(\\d)(?=(\\d{3})+$)"), "$1,")}",
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium
        )
    }
}
```

### Custom Fields Step

```kotlin
@Composable
fun CustomFieldsStep(
    state: DocumentGenerationState,
    onValueChanged: (String, Any) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Custom Field Values",
                style = MaterialTheme.typography.titleMedium
            )
            
            val customFields = state.template?.customFields ?: emptyList()
            
            if (customFields.isNotEmpty()) {
                customFields.forEach { field ->
                    when (field.fieldType) {
                        "date" -> {
                            // Date field
                            OutlinedTextField(
                                value = state.customValues[field.name]?.toString() ?: "",
                                onValueChange = { onValueChanged(field.name, it) },
                                label = { Text(field.name) },
                                placeholder = { 
                                    Text(field.defaultValue ?: "YYYY-MM-DD") 
                                },
                                modifier = Modifier.fillMaxWidth(),
                                keyboardOptions = KeyboardOptions(
                                    keyboardType = KeyboardType.Number
                                )
                            )
                        }
                        "checkbox" -> {
                            // Checkbox
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable {
                                        val current = state.customValues[field.name] as? Boolean ?: false
                                        onValueChanged(field.name, !current)
                                    },
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Checkbox(
                                    checked = state.customValues[field.name] as? Boolean ?: false,
                                    onCheckedChange = { onValueChanged(field.name, it) }
                                )
                                Text(field.name)
                            }
                        }
                        else -> {
                            // Text field (default)
                            OutlinedTextField(
                                value = state.customValues[field.name]?.toString() ?: "",
                                onValueChange = { onValueChanged(field.name, it) },
                                label = { Text(field.name) },
                                placeholder = { 
                                    Text(field.defaultValue?.let { "Default: $it" } 
                                        ?: "Enter ${field.name}") 
                                },
                                modifier = Modifier.fillMaxWidth()
                            )
                        }
                    }
                }
            } else {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Default.Info, "Info")
                        Spacer(Modifier.width(8.dp))
                        Text("No custom fields configured.")
                    }
                }
            }
        }
    }
}
```

### Review Step

```kotlin
@Composable
fun ReviewStep(state: DocumentGenerationState) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Review & Generate",
                style = MaterialTheme.typography.titleMedium
            )
            
            // Template
            ReviewItem(
                icon = Icons.Default.Description,
                label = "Template",
                value = state.template?.name ?: ""
            )
            
            // Client
            if (state.selectedClientDetails != null) {
                ReviewItem(
                    icon = Icons.Default.Person,
                    label = "Client",
                    value = state.selectedClientDetails.displayName
                )
            }
            
            // Policy
            if (state.selectedPolicyDetails != null) {
                ReviewItem(
                    icon = Icons.Default.Description,
                    label = "Policy",
                    value = state.selectedPolicyDetails.policyNumber
                )
            }
            
            // Custom fields
            val customFields = state.template?.customFields ?: emptyList()
            if (customFields.isNotEmpty()) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(Icons.Default.Edit, "Custom Fields")
                            Spacer(Modifier.width(8.dp))
                            Text(
                                text = "Custom Fields",
                                style = MaterialTheme.typography.titleSmall
                            )
                        }
                        Spacer(Modifier.height(8.dp))
                        customFields.forEach { field ->
                            Text(
                                text = "${field.name}: ${state.customValues[field.name] ?: "(empty)"}",
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ReviewItem(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    label: String,
    value: String
) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(icon, contentDescription = null)
            Spacer(Modifier.width(12.dp))
            Column {
                Text(
                    text = label,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = value,
                    style = MaterialTheme.typography.bodyLarge
                )
            }
        }
    }
}
```

## API Integration

### Retrofit Services

```kotlin
interface TemplateApi {
    @GET("api/templates/categories")
    suspend fun listCategories(): Response<List<CategoryDTO>>
    
    @GET("api/templates")
    suspend fun listTemplates(
        @Query("category_id") categoryId: Int? = null
    ): Response<TemplateListResponse>
    
    @GET("api/templates/{id}")
    suspend fun getTemplate(@Path("id") id: Int): Response<TemplateDTO>
}

interface ClientApi {
    @GET("api/clients/search")
    suspend fun searchClients(
        @Query("q") query: String,
        @Query("limit") limit: Int? = null
    ): Response<List<ClientSearchResult>>
    
    @GET("api/clients/{customer_code}")
    suspend fun getClient(
        @Path("customer_code") customerCode: String,
        // Optional: include=policies,events (and include=todos only if supported)
        @Query("include") include: String? = null
    ): Response<ClientDetail>
}

interface PolicyApi {
    @GET("api/policies")
    suspend fun listPolicies(
        @Query("customer_code") customerCode: String
    ): Response<List<PolicySummary>>
    
    @GET("api/policies/{id}/commercial-coverage")
    suspend fun getCommercialCoverage(
        @Path("id") policyId: Int
    ): Response<CommercialCoverageDTO>
}

interface ContactApi {
    @GET("api/contacts")
    suspend fun listContacts(
        @Query("customer_code") customerCode: String
    ): Response<List<ContactDTO>>
}

interface DocumentApi {
    @POST("api/documents/generate")
    suspend fun generateDocument(
        @Body request: GenerateDocumentRequest
    ): Response<GeneratedDocumentDTO>
    
    @GET("api/documents/{id}/download")
    suspend fun downloadDocument(
        @Path("id") documentId: Int
    ): Response<ResponseBody>
}

data class GenerateDocumentRequest(
    @Json(name = "template_id") val templateId: Int,
    @Json(name = "customer_code") val customerCode: String?,
    @Json(name = "policy_id") val policyId: Int?,
    @Json(name = "certificate_holder_id") val certificateHolderId: Int?,
    @Json(name = "named_insured_id") val namedInsuredId: Int?,
    @Json(name = "custom_values") val customValues: Map<String, Any>
)
```

## Key Implementation Notes

### 1. State Management
- Use `StateFlow` in ViewModel for reactive state
- Collect state with `collectAsState()` in Composables
- Update state immutably using `copy()`

### 2. Coroutines
- All API calls in `viewModelScope.launch { }`
- Use `try-catch` for error handling
- Update loading states before/after API calls

### 3. Navigation Logic
- Dynamic wizard steps based on template requirements
- Calculate `canProceed` for each step
- Show/hide steps conditionally

### 4. Form Validation
- Validate before allowing "Next"
- Required fields: Template, Client (if needed), Policy (if required)
- Optional fields: Certificate details, Custom fields

### 5. File Downloads
- Use `ResponseBody` for binary data
- Save using MediaStore API (Android 10+)
- Handle permissions appropriately

### 6. Error Handling
- Display errors in error card at bottom
- Clear error on new operation
- Provide user-friendly error messages

### 7. Loading States
- Show loading indicators during API calls
- Disable buttons while loading
- Use CircularProgressIndicator appropriately

## Testing Considerations

### Unit Tests (ViewModel)
```kotlin
@Test
fun `selectCategory loads templates`() = runTest {
    // Given
    val categoryId = 1
    val templates = listOf(mockTemplate)
    coEvery { templateApi.listTemplates(categoryId) } returns Response.success(
        TemplateListResponse(templates, templates.size, 1, 10, 1)
    )
    
    // When
    viewModel.selectCategory(categoryId)
    advanceUntilIdle()
    
    // Then
    assertEquals(categoryId, viewModel.state.value.selectedCategory)
    assertEquals(templates, viewModel.state.value.templates)
    assertFalse(viewModel.state.value.loadingTemplates)
}
```

### UI Tests (Composables)
```kotlin
@Test
fun templateSelectionStep_displaysCategories() {
    composeTestRule.setContent {
        val state = DocumentGenerationState(
            categories = listOf(
                CategoryDTO(1, "Commercial"),
                CategoryDTO(2, "Personal")
            )
        )
        TemplateSelectionStep(
            state = state,
            onCategorySelected = { },
            onTemplateSelected = { }
        )
    }
    
    composeTestRule.onNodeWithText("Commercial").assertExists()
    composeTestRule.onNodeWithText("Personal").assertExists()
}
```

## Migration Checklist

- [ ] Set up ViewModel with StateFlow
- [ ] Implement all API services with Retrofit
- [ ] Create data models with Moshi annotations
- [ ] Build main dialog composable
- [ ] Implement wizard stepper
- [ ] Create context cards
- [ ] Build all step composables
- [ ] Add navigation logic
- [ ] Implement document generation
- [ ] Handle file downloads
- [ ] Add error handling
- [ ] Implement loading states
- [ ] Write unit tests for ViewModel
- [ ] Write UI tests for Composables
- [ ] Test on different screen sizes
- [ ] Handle configuration changes
- [ ] Add accessibility support
- [ ] Document API requirements

## Resources

- **Jetpack Compose:** https://developer.android.com/jetpack/compose
- **Material 3:** https://m3.material.io/
- **ViewModel:** https://developer.android.com/topic/libraries/architecture/viewmodel
- **Retrofit:** https://square.github.io/retrofit/
- **Moshi:** https://github.com/square/moshi
- **Kotlin Coroutines:** https://kotlinlang.org/docs/coroutines-overview.html
- **State in Compose:** https://developer.android.com/jetpack/compose/state
