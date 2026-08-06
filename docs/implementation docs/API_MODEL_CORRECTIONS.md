# API Model Corrections for Android Documentation

**Date:** January 27, 2026  
**Purpose:** Document all corrections needed for JETPACK_COMPOSE_DOCUMENT_GENERATION.md

## Summary of Issues

The Android documentation contains guessed API endpoints and response structures that don't match the actual backend implementation. This document lists all corrections needed.

---

## 1. Category Model (DocumentCategory)

### ❌ Incorrect (Documentation)

```
GET /api/templates/categories
Response: [
  {"id": 1, "name": "Certificates", "description": "..."}
]
```

### ✅ Correct (Actual Backend)

**Endpoint:** `GET /api/document-categories?category_type=client_document`

**Model:** `DocumentCategory` (models.py line 1206)

**Response:**

```json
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
    }
  ]
}
```

**Android DTO:**

```kotlin
@JsonClass(generateAdapter = true)
data class CategoryDTO(
    @Json(name = "id") val id: Int,
    @Json(name = "name") val name: String,
    @Json(name = "description") val description: String?,
    @Json(name = "category_type") val categoryType: String,
    @Json(name = "requires_policy") val requiresPolicy: Boolean,
    @Json(name = "sort_order") val sortOrder: Int,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "document_count") val documentCount: Int,
    @Json(name = "created_at") val createdAt: String?,
    @Json(name = "updated_at") val updatedAt: String?
)
```

---

## 2. Template List

### ❌ Incorrect

```
GET /api/templates?category_id=2
```

### ✅ Correct

**Endpoint:** `GET /api/document-templates?category=Letters&is_active=true`

**Model:** `DocumentTemplate` (models.py line 1241)

**Response:**

```json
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
    }
  ],
  "total": 1,
  "page": 1,
  "per_page": 25,
  "pages": 1
}
```

**Android DTO:**

```kotlin
@JsonClass(generateAdapter = true)
data class TemplateDTO(
    @Json(name = "id") val id: Int,
    @Json(name = "name") val name: String,
    @Json(name = "description") val description: String?,
    @Json(name = "category") val category: String?,
    @Json(name = "template_filename") val templateFilename: String,
    @Json(name = "file_size") val fileSize: Int?,
    @Json(name = "uploaded_at") val uploadedAt: String?,
    @Json(name = "uploaded_by") val uploadedBy: String?,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "requires_policy") val requiresPolicy: Boolean,
    @Json(name = "show_certificate_holder") val showCertificateHolder: Boolean?,
    @Json(name = "show_named_insured") val showNamedInsured: Boolean?,
    @Json(name = "show_coverages") val showCoverages: Boolean?,
    @Json(name = "version") val version: Int,
    @Json(name = "field_count") val fieldCount: Int?,
    @Json(name = "extracted_variables") val extractedVariables: List<String>?,
    @Json(name = "generation_count") val generationCount: Int?,
    @Json(name = "last_generated_at") val lastGeneratedAt: String?,
    @Json(name = "created_at") val createdAt: String?,
    @Json(name = "updated_at") val updatedAt: String?
)
```

---

## 3. Template Detail

### ❌ Incorrect

```
GET /api/templates/5
```

### ✅ Correct

**Endpoint:** `GET /api/document-templates/5`

**Response:**

```json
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
    "extracted_variables": [
      "client_name",
      "client_address",
      "today_date",
      "Subject",
      "Letter Date",
      "Include Footer"
    ]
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
    ]
  },
  "is_active": true,
  "requires_policy": false,
  "default_filename_pattern": null,
  "show_coverages": false,
  "show_certificate_holder": false,
  "show_named_insured": false,
  "version": 1,
  "created_at": "2025-11-15T10:30:00Z",
  "updated_at": "2026-01-20T14:22:00Z"
}
```

**Android DTO (add these fields):**

```kotlin
@Json(name = "template_path") val templatePath: String?,
@Json(name = "field_mappings") val fieldMappings: FieldMappingsDTO?,
@Json(name = "custom_fields") val customFields: CustomFieldsWrapperDTO?,
@Json(name = "default_filename_pattern") val defaultFilenamePattern: String?

// Supporting DTOs
@JsonClass(generateAdapter = true)
data class FieldMappingsDTO(
    @Json(name = "database_fields") val databaseFields: List<String>,
    @Json(name = "extracted_variables") val extractedVariables: List<String>
)

@JsonClass(generateAdapter = true)
data class CustomFieldsWrapperDTO(
    @Json(name = "fields") val fields: List<CustomFieldDTO>
)

@JsonClass(generateAdapter = true)
data class CustomFieldDTO(
    @Json(name = "name") val name: String,
    @Json(name = "field_type") val fieldType: String,
    @Json(name = "default_value") val defaultValue: Any?
)
```

---

## 4. Client Data

### ✅ Correct Endpoint

`GET /api/clients/{customerCode}`

**Model:** `Client` (models.py line 452)

**Response:**

```json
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
```

**Android DTO:**

```kotlin
@JsonClass(generateAdapter = true)
data class ClientDTO(
    @Json(name = "customer_code") val customerCode: String,
    @Json(name = "customer_type") val customerType: String?,
    @Json(name = "name") val name: String,
    @Json(name = "first_name") val firstName: String?,
    @Json(name = "last_name") val lastName: String?,
    @Json(name = "first_name_2") val firstName2: String?,
    @Json(name = "last_name_2") val lastName2: String?,
    @Json(name = "company_name") val companyName: String?,
    @Json(name = "contact") val contact: String?,
    @Json(name = "phone") val phone: String?,
    @Json(name = "email") val email: String?,
    @Json(name = "address") val address: String?,
    @Json(name = "address1") val address1: String?,
    @Json(name = "address2") val address2: String?,
    @Json(name = "city") val city: String?,
    @Json(name = "province") val province: String?,
    @Json(name = "postal_code") val postalCode: String?,
    @Json(name = "active") val active: Boolean,
    @Json(name = "created_at") val createdAt: String?,
    @Json(name = "updated_at") val updatedAt: String?,
    @Json(name = "version") val version: Int
)
```

---

## 5. Policy List

### ✅ Correct Endpoint

`GET /api/policies?customer_code={customerCode}`

**Model:** `Policy` (models.py line 522)  
**Schema:** `PolicySchema` (app/api/schemas.py line 34)

**Response:**

```json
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
  }
]
```

**Android DTO:**

```kotlin
@JsonClass(generateAdapter = true)
data class PolicyDTO(
    @Json(name = "id") val id: Int,
    @Json(name = "version") val version: Int,
    @Json(name = "client_customer_code") val clientCustomerCode: String,
    @Json(name = "policy_number") val policyNumber: String,
    @Json(name = "line_of_business_id") val lineOfBusinessId: Int?,
    @Json(name = "line_of_business") val lineOfBusiness: String?,
    @Json(name = "start_date") val startDate: String,
    @Json(name = "expiry_date") val expiryDate: String?,
    @Json(name = "is_renewal") val isRenewal: Boolean,
    @Json(name = "premium") val premium: String?,
    @Json(name = "latest_premium") val latestPremium: String?,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "commission_rate") val commissionRate: String?,
    @Json(name = "statement_month") val statementMonth: String?,
    @Json(name = "insurance_company_id") val insuranceCompanyId: Int?,
    @Json(name = "insurance_company") val insuranceCompany: String?,
    @Json(name = "actual_commission") val actualCommission: String?,
    @Json(name = "has_commercial_coverage") val hasCommercialCoverage: Boolean,
    @Json(name = "created_at") val createdAt: String?,
    @Json(name = "updated_at") val updatedAt: String?
)
```

---

## 6. Commercial Coverage

### ✅ Correct Endpoint

`GET /api/policies/{policyId}/commercial-coverage`

**Model:** `CommercialCoverage` (models.py line 720)

**Response:**

```json
{
  "id": 42,
  "policy_id": 123,
  "description_of_operations": "General contracting services",
  "insurance_company_id": 5,
  "insurance_company_name": "ABC Insurance Company",
  "liability_data": {
    "general_aggregate": 2000000.0,
    "each_occurrence": 1000000.0,
    "damage_to_rented_premises": 100000.0,
    "medical_expense": 5000.0,
    "personal_and_advertising_injury_liability": 1000000.0,
    "products_and_completed_operations_aggregate": 2000000.0
  },
  "property_data": null,
  "additional_coverages": null,
  "custom_coverages": null,
  "created_at": "2025-12-15",
  "updated_at": "2026-01-05"
}
```

**Android DTO:**

```kotlin
@JsonClass(generateAdapter = true)
data class CommercialCoverageDTO(
    @Json(name = "id") val id: Int,
    @Json(name = "policy_id") val policyId: Int,
    @Json(name = "description_of_operations") val descriptionOfOperations: String?,
    @Json(name = "insurance_company_id") val insuranceCompanyId: Int?,
    @Json(name = "insurance_company_name") val insuranceCompanyName: String?,
    @Json(name = "liability_data") val liabilityData: LiabilityDataDTO?,
    @Json(name = "property_data") val propertyData: PropertyDataDTO?,
    @Json(name = "additional_coverages") val additionalCoverages: Map<String, Any>?,
    @Json(name = "custom_coverages") val customCoverages: Map<String, Any>?,
    @Json(name = "created_at") val createdAt: String?,
    @Json(name = "updated_at") val updatedAt: String?
)

@JsonClass(generateAdapter = true)
data class LiabilityDataDTO(
    @Json(name = "general_aggregate") val generalAggregate: Double?,
    @Json(name = "each_occurrence") val eachOccurrence: Double?,
    @Json(name = "damage_to_rented_premises") val damageToRentedPremises: Double?,
    @Json(name = "medical_expense") val medicalExpense: Double?,
    @Json(name = "personal_and_advertising_injury_liability") val personalAndAdvertisingInjuryLiability: Double?,
    @Json(name = "products_and_completed_operations_aggregate") val productsAndCompletedOperationsAggregate: Double?
)

@JsonClass(generateAdapter = true)
data class PropertyDataDTO(
    @Json(name = "building_limit") val buildingLimit: Double?,
    @Json(name = "contents_limit") val contentsLimit: Double?,
    @Json(name = "deductible") val deductible: Double?
)
```

---

## 7. Contact List

### ✅ Correct Endpoint (Already Fixed)

`GET /api/contacts`

**Model:** `Contact` (models.py line 687)

**Response:**

```json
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
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 50,
    "total": 3,
    "pages": 1
  }
}
```

**Android DTO:**

```kotlin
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
```

---

## 8. Document Generation

### ❌ Incorrect

```
POST /api/documents/generate
Body: {
  "template_id": 5,
  "customer_code": "CLI001",
  ...
}
```

### ✅ Correct

**Endpoint:** `POST /api/document-templates/{templateId}/generate`

**Request Body:**

```json
{
  "client_code": "CLI001",
  "policy_id": null,
  "custom_values": {
    "Subject": "RE: Policy Renewal",
    "Letter Date": "2026-01-27",
    "Include Footer": true
  },
  "certificate_holder": {
    "id": 42
  },
  "named_insured": {
    "id": 43
  }
}
```

**Response:**

```json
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
```

**Android DTO:**

```kotlin
@JsonClass(generateAdapter = true)
data class GenerateDocumentRequest(
    @Json(name = "client_code") val clientCode: String?,
    @Json(name = "policy_id") val policyId: Int?,
    @Json(name = "custom_values") val customValues: Map<String, Any>?,
    @Json(name = "certificate_holder") val certificateHolder: ContactIdWrapper?,
    @Json(name = "named_insured") val namedInsured: ContactIdWrapper?
)

@JsonClass(generateAdapter = true)
data class ContactIdWrapper(
    @Json(name = "id") val id: Int
)

@JsonClass(generateAdapter = true)
data class GenerateDocumentResponse(
    @Json(name = "message") val message: String,
    @Json(name = "document") val document: GeneratedDocumentDTO
)

@JsonClass(generateAdapter = true)
data class GeneratedDocumentDTO(
    @Json(name = "id") val id: Int,
    @Json(name = "filename") val filename: String,
    @Json(name = "file_path") val filePath: String,
    @Json(name = "file_size") val fileSize: Int,
    @Json(name = "download_url") val downloadUrl: String,
    @Json(name = "client_customer_code") val clientCustomerCode: String?,
    @Json(name = "policy_id") val policyId: Int?,
    @Json(name = "uploaded_at") val uploadedAt: String?
)
```

---

## 9. Document Download

### ✅ Correct

**Endpoint:** `GET /api/documents/{documentId}/download`

**Response:** Binary file stream

**Headers:**

- `Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document`
- `Content-Disposition: attachment; filename="..."`
- `Content-Length: ...`

---

## Changes Required

### JETPACK_COMPOSE_DOCUMENT_GENERATION.md

**Lines to Update:**

1. Line 36: Fix category API endpoint
2. Line 56: Fix template list API endpoint
3. Line 81: Fix template detail API endpoint
4. Line 142: Fix custom fields structure
5. Line 196: Fix document generation endpoint
6. Line 227: Fix document generation response

**Examples 2 & 3 (Certificate templates):**

- Line 315: Fix category endpoint
- Line 368: Fix template detail endpoint
- Line 610: Fix document generation endpoint
- Line 678: Fix template detail endpoint
- Line 814: Fix document generation endpoint

### ANDROID_DOCUMENT_SYSTEM_IMPLEMENTATION.md

**Sections to Update:**

1. Category API Response (v1.2 already correct for pagination)
2. Template List Response
3. Template Detail Response
4. Policy Response (add missing fields)
5. Commercial Coverage Response
6. Document Generation Request/Response

---

## ViewModel Updates

**Key Changes:**

```kotlin
// Load categories
private fun loadCategories() {
    val response = apiClient.get("/api/document-categories?category_type=client_document")
    // Response has data wrapper
}

// Load templates
private fun loadTemplates(category: String) {
    val response = apiClient.get("/api/document-templates?category=$category&is_active=true")
    // Response has data, total, page, per_page, pages
}

// Generate document
fun generateDocument() {
    val response = apiClient.post(
        "/api/document-templates/${templateId}/generate",
        GenerateDocumentRequest(...)
    )
    // Response has message and document wrapper
}
```

---

## Priority Actions

1. ✅ **DONE:** Contact model (already fixed)
2. ⚠️ **HIGH:** Update all API endpoints in flow examples
3. ⚠️ **HIGH:** Update all response structures in flow examples
4. ⚠️ **MEDIUM:** Update Android DTOs in implementation guide
5. ⚠️ **MEDIUM:** Update ViewModel API calls
6. ⚠️ **LOW:** Add notes about field_mappings structure

---

## Testing Checklist

- [ ] Test category list endpoint
- [ ] Test template list with category filter
- [ ] Test template detail retrieval
- [ ] Test document generation with custom values
- [ ] Test document generation with certificate holder
- [ ] Test document generation with named insured
- [ ] Test document download
- [ ] Test contacts list (already working)
- [ ] Test policy list with commercial coverage flag
- [ ] Test commercial coverage retrieval
