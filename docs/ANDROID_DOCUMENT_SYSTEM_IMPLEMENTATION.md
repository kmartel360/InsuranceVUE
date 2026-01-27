# Android Document System Implementation Guide

**Version**: 1.2  
**Last Updated**: January 27, 2026  
**Target**: Android Native App Development

---

## ⚠️ Important Notes

### Response Format
The API returns simple response structures **without nested pagination objects**. 

**Documents endpoint** (no pagination):
```json
{
  "data": [...],
  "total": 3,
  "client_customer_code": "123456"
}
```

**Templates endpoint** (with pagination at root level):
```json
{
  "data": [...],
  "total": 6,
  "page": 1,
  "per_page": 100,
  "pages": 1
}
```

**NOT** a nested pagination object like:
```json
{
  "data": [...],
  "pagination": { ... }  // ❌ This does not exist
}
```

### Data Model Requirements
- Use `@Json(name = "field_name")` annotations for all fields to handle snake_case from API
- The `Document` model includes a nested `category` object (full `DocumentCategory` object, not just ID)
- The `DocumentTemplate` list response includes additional fields: `field_count`, `extracted_variables`, `generation_count`, `last_generated_at`
- All date fields are strings in ISO format (e.g., "2026-01-19")

---

## Table of Contents

1. [Overview](#overview)
2. [System Architecture](#system-architecture)
3. [Authentication](#authentication)
4. [Data Models](#data-models)
5. [API Endpoints](#api-endpoints)
6. [File Operations](#file-operations)
7. [UI Components](#ui-components)
8. [Implementation Examples](#implementation-examples)
9. [Error Handling](#error-handling)
10. [Best Practices](#best-practices)

---

## Overview

### What This Guide Covers

This guide provides complete instructions for implementing the document management system in the Android app. The system allows users to:

- **Display** client documents organized by category and policy
- **Generate** documents from pre-configured templates
- **Download** documents to the device
- **Upload** new documents (multi-file with individual categorization)

### What This Guide Does NOT Cover

- Creating or editing document templates (admin-only, web interface)
- Configuring field mappings (admin-only, web interface)
- Category management (admin-only)

### Key Features

- **Category-Based Organization**: 19 pre-seeded categories (14 client documents, 5 business/tax)
- **Policy Association**: Documents can be linked to specific policies or marked as "General"
- **Intelligent Storage**: Organized by client → policy → files
- **Template-Based Generation**: Multi-step wizard for generating documents from templates
- **File Management**: Upload, download, edit metadata, delete
- **Multi-File Upload**: Upload multiple files with individual categorization per file

---

## System Architecture

### High-Level Flow

```
┌──────────────────────────────────────────────────────────────┐
│  Android App (Kotlin/Java)                                   │
│  ├─ DocumentsFragment/Activity       (List & manage)         │
│  ├─ GenerateDocumentActivity         (Template wizard)       │
│  ├─ UploadDocumentDialog             (Multi-file upload)     │
│  └─ DocumentApiService               (Retrofit interface)    │
└──────────────────────────────────────────────────────────────┘
                            ↓ HTTPS (JWT)
┌──────────────────────────────────────────────────────────────┐
│  Backend API (Flask)                                          │
│  ├─ /api/document-categories         (5 endpoints)           │
│  ├─ /api/clients/{code}/documents    (2 endpoints)           │
│  ├─ /api/documents/{id}              (5 endpoints)           │
│  └─ /api/document-templates          (11 endpoints)          │
└──────────────────────────────────────────────────────────────┘
                            ↓
┌──────────────────────────────────────────────────────────────┐
│  Database (SQLite via SQLAlchemy)                            │
│  ├─ documents                        (Main document table)   │
│  ├─ document_categories              (19 categories)         │
│  ├─ document_templates               (Template metadata)     │
│  └─ document_generation_log          (Audit trail)           │
└──────────────────────────────────────────────────────────────┘
                            ↓
┌──────────────────────────────────────────────────────────────┐
│  File System                                                  │
│  └─ docs/clientdocuments/{customer_code}/                    │
│      ├─ general/             (No policy association)         │
│      └─ {policy_number}/     (Policy-specific documents)     │
└──────────────────────────────────────────────────────────────┘
```

### Storage Structure

Documents are stored on the server with two filename strategies:

1. **Display Filename** (`filename`): Human-readable, shown in UI
   - Example: `Auto_Certificate_John_Doe_POL12345_20260119_143000.docx`
   
2. **Stored Filename** (`stored_filename`): UUID-based, prevents collisions
   - Example: `a1b2c3d4-5678-90ab-cdef-1234567890ab.docx`

**Path Determination**:
```
Client + Policy:  docs/clientdocuments/{customer_code}/{policy_number}/
Client only:      docs/clientdocuments/{customer_code}/general/
```

---

## Authentication

### JWT Token-Based Authentication

All API requests require a valid JWT token in the Authorization header.

**Kotlin Example**:
```kotlin
class AuthInterceptor : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val token = getAuthToken() // From SharedPreferences or secure storage
        
        val request = chain.request().newBuilder()
            .addHeader("Authorization", "Bearer $token")
            .build()
            
        return chain.proceed(request)
    }
    
    private fun getAuthToken(): String {
        val prefs = context.getSharedPreferences("auth", Context.MODE_PRIVATE)
        return prefs.getString("auth_token", "") ?: ""
    }
}
```

**Setup Retrofit**:
```kotlin
val okHttpClient = OkHttpClient.Builder()
    .addInterceptor(AuthInterceptor())
    .connectTimeout(30, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(30, TimeUnit.SECONDS)
    .build()

val retrofit = Retrofit.Builder()
    .baseUrl("https://your-api-domain.com")
    .client(okHttpClient)
    .addConverterFactory(GsonConverterFactory.create())
    .build()
```

**Token Expiration Handling**:
```kotlin
class TokenExpirationInterceptor : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val response = chain.proceed(chain.request())
        
        if (response.code == 401) {
            // Token expired, navigate to login
            // Or refresh token if refresh mechanism exists
            navigateToLogin()
        }
        
        return response
    }
}
```

---

## Data Models

### 1. DocumentCategory

**Purpose**: Organizes documents into categories (e.g., CERTIFICATE, POLICY, APPLICATION)

**Kotlin Data Class**:
```kotlin
data class DocumentCategory(
    @Json(name = "id") val id: Int,
    @Json(name = "name") val name: String,
    @Json(name = "description") val description: String?,
    @Json(name = "category_type") val categoryType: String, // "client_document", "tax_document", "general"
    @Json(name = "requires_policy") val requiresPolicy: Boolean,
    @Json(name = "sort_order") val sortOrder: Int,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "document_count") val documentCount: Int,
    @Json(name = "created_at") val createdAt: String?,
    @Json(name = "updated_at") val updatedAt: String?
)
```

**Database Table**: `document_categories`

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER | Primary key |
| name | VARCHAR(100) | Unique, indexed |
| description | TEXT | Optional |
| category_type | VARCHAR(50) | Default: 'client_document', indexed |
| requires_policy | BOOLEAN | If true, policy_id required |
| sort_order | INTEGER | Display order |
| is_active | BOOLEAN | Default: true, indexed |
| created_at | DATE | |
| updated_at | DATE | Auto-update |

**JSON Example**:
```json
{
  "id": 1,
  "name": "CERTIFICATE",
  "description": "Insurance certificates",
  "category_type": "client_document",
  "requires_policy": true,
  "sort_order": 1,
  "is_active": true,
  "document_count": 42,
  "created_at": "2026-01-10",
  "updated_at": "2026-01-15"
}
```

### 2. Document

**Purpose**: Represents a single document file with metadata

**Kotlin Data Class**:
```kotlin
data class Document(
    @Json(name = "id") val id: Int,
    @Json(name = "document_type") val documentType: String, // "client" or "business"
    @Json(name = "filename") val filename: String, // Display name
    @Json(name = "stored_filename") val storedFilename: String, // UUID filename on disk
    @Json(name = "file_path") val filePath: String, // Relative path from project root
    @Json(name = "file_size") val fileSize: Int?, // Bytes
    @Json(name = "mime_type") val mimeType: String?,
    @Json(name = "uploaded_by") val uploadedBy: String?,
    @Json(name = "uploaded_at") val uploadedAt: String,
    @Json(name = "notes") val notes: String?,
    
    // Client document fields
    @Json(name = "client_customer_code") val clientCustomerCode: String?,
    @Json(name = "policy_id") val policyId: Int?,
    @Json(name = "policy_number") val policyNumber: String?,
    
    // Category (can be ID or full object)
    @Json(name = "document_category_id") val documentCategoryId: Int? = null,
    @Json(name = "category_name") val categoryName: String?,
    @Json(name = "category") val category: DocumentCategory? = null,
    
    // Template info (if generated)
    @Json(name = "template_id") val templateId: Int?,
    @Json(name = "metadata_json") val metadataJson: String?
)
```

**Database Table**: `documents`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| id | INTEGER | PK | |
| document_type | VARCHAR(50) | NOT NULL, indexed | "client" or "business" |
| filename | VARCHAR(255) | NOT NULL | Display filename |
| stored_filename | VARCHAR(255) | NOT NULL | UUID filename |
| file_path | TEXT | NOT NULL | Relative path |
| file_size | INTEGER | | Bytes |
| mime_type | VARCHAR(100) | | |
| uploaded_by | VARCHAR(128) | | Email/username |
| uploaded_at | DATE | NOT NULL, indexed | |
| notes | TEXT | | User notes |
| client_customer_code | VARCHAR(6) | FK, NULL, indexed | Foreign key to client |
| policy_id | INTEGER | FK, NULL, indexed | Foreign key to policy |
| document_category_id | INTEGER | FK, NOT NULL | Foreign key to category |
| template_id | INTEGER | FK, NULL, indexed | If generated from template |
| metadata_json | TEXT | | JSON string |

**JSON Example**:
```json
{
  "id": 123,
  "document_type": "client",
  "filename": "Auto_Certificate_John_Doe_POL12345_20260119_143000.docx",
  "stored_filename": "a1b2c3d4-5678-90ab-cdef-1234567890ab.docx",
  "file_path": "docs/clientdocuments/123456/POL12345/a1b2c3d4.docx",
  "file_size": 45678,
  "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "uploaded_by": "admin@example.com",
  "uploaded_at": "2026-01-19",
  "notes": "Certificate for ABC Leasing",
  "client_customer_code": "123456",
  "policy_id": 42,
  "policy_number": "POL-12345",
  "category_name": "CERTIFICATE",
  "category": {
    "id": 1,
    "name": "CERTIFICATE",
    "description": "Insurance certificates",
    "category_type": "client_document",
    "requires_policy": true,
    "sort_order": 1,
    "is_active": true,
    "document_count": 42,
    "created_at": "2026-01-10",
    "updated_at": "2026-01-15"
  },
  "template_id": 5,
  "metadata_json": "{\"generated_from_template\":\"Auto Certificate\",\"template_version\":2}"
}
```

### 3. DocumentTemplate

**Purpose**: Template metadata for document generation (read-only for Android)

**Kotlin Data Class**:
```kotlin
data class DocumentTemplate(
    @Json(name = "id") val id: Int,
    @Json(name = "name") val name: String,
    @Json(name = "description") val description: String?,
    @Json(name = "category") val category: String?,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "requires_policy") val requiresPolicy: Boolean,
    
    // Field configuration (JSON)
    @Json(name = "field_mappings") val fieldMappings: String? = null, // JSON string
    @Json(name = "custom_fields") val customFields: String? = null, // JSON string
    
    // Template file info
    @Json(name = "template_filename") val templateFilename: String,
    @Json(name = "file_size") val fileSize: Int?,
    @Json(name = "uploaded_at") val uploadedAt: String,
    @Json(name = "uploaded_by") val uploadedBy: String?,
    
    // Settings
    @Json(name = "show_coverages") val showCoverages: Boolean,
    @Json(name = "show_certificate_holder") val showCertificateHolder: Boolean,
    @Json(name = "show_named_insured") val showNamedInsured: Boolean,
    
    // Additional fields from list endpoint
    @Json(name = "field_count") val fieldCount: Int? = null,
    @Json(name = "extracted_variables") val extractedVariables: List<String>? = null,
    @Json(name = "generation_count") val generationCount: Int? = null,
    @Json(name = "last_generated_at") val lastGeneratedAt: String? = null,
    
    // Metadata
    @Json(name = "version") val version: Int,
    @Json(name = "created_at") val createdAt: String,
    @Json(name = "updated_at") val updatedAt: String
)

data class CustomField(
    @Json(name = "field_name") val fieldName: String,
    @Json(name = "field_type") val fieldType: String, // "text", "date", "checkbox"
    @Json(name = "label") val label: String?,
    @Json(name = "default_value") val defaultValue: String?,
    @Json(name = "is_required") val isRequired: Boolean = false
)
```

**JSON Example**:
```json
{
  "id": 5,
  "name": "Auto Certificate of Insurance",
  "description": "Standard certificate for auto insurance policies",
  "category": "CERTIFICATE",
  "is_active": true,
  "requires_policy": true,
  "template_filename": "auto_certificate.docx",
  "file_size": 23456,
  "uploaded_at": "2026-01-10T10:30:00",
  "uploaded_by": "admin@example.com",
  "show_coverages": false,
  "show_certificate_holder": true,
  "show_named_insured": false,
  "version": 2,
  "custom_fields": {
    "fields": [
      {
        "field_name": "certificate_holder",
        "field_type": "text",
        "label": "Certificate Holder",
        "is_required": true
      },
      {
        "field_name": "chk_broker_consent",
        "field_type": "checkbox",
        "label": "Broker Consent",
        "default_value": "false"
      }
    ]
  }
}
```

### 4. Policy (Reference)

**Purpose**: Policy information for filtering and association

**Kotlin Data Class** (simplified):
```kotlin
data class Policy(
    val id: Int,
    val policyNumber: String,
    val clientCustomerCode: String,
    val lineOfBusiness: String,
    val effectiveDate: String,
    val renewalDate: String,
    val premiumAmount: Double,
    val insuranceCompanyName: String?
)
```

---

## API Endpoints

### Base URL

```
https://your-api-domain.com/api
```

### Document Categories

#### 1. Get All Categories

**GET** `/document-categories`

**Query Parameters**:
- `active_only`: `true`/`false` (default: `true`)
- `category_type`: Filter by type (`client_document`, `tax_document`, `general`)

**Response**:
```json
{
  "data": [
    {
      "id": 1,
      "name": "CERTIFICATE",
      "description": "Insurance certificates",
      "category_type": "client_document",
      "requires_policy": true,
      "sort_order": 1,
      "is_active": true,
      "document_count": 42,
      "created_at": "2026-01-10",
      "updated_at": "2026-01-15"
    }
  ],
  "total": 19
}
```

**Kotlin Interface**:
```kotlin
@GET("document-categories")
suspend fun getCategories(
    @Query("active_only") activeOnly: Boolean = true,
    @Query("category_type") categoryType: String = "client_document"
): Response<CategoryListResponse>

data class CategoryListResponse(
    val data: List<DocumentCategory>,
    val total: Int
)
```

**Usage Example**:
```kotlin
val response = documentApi.getCategories(
    activeOnly = true,
    categoryType = "client_document"
)

if (response.isSuccessful) {
    val categories = response.body()?.data ?: emptyList()
    // Display categories in UI
} else {
    // Handle error
}
```

### Client Documents

#### 2. Get Client Documents

**GET** `/clients/{customer_code}/documents`

**Path Parameters**:
- `customer_code`: Client customer code (6 characters)

**Query Parameters**:
- `category_id`: Filter by category ID
- `policy_id`: Filter by policy ID

**Note**: This endpoint returns all matching documents without pagination. The API does not currently support pagination for this endpoint.

**Response**:
```json
{
  "data": [
    {
      "id": 123,
      "document_type": "client",
      "filename": "Certificate_2026.docx",
      "stored_filename": "uuid-filename.docx",
      "file_path": "docs/clientdocuments/123456/POL12345/uuid.docx",
      "file_size": 45678,
      "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      "uploaded_by": "admin@example.com",
      "uploaded_at": "2026-01-19",
      "notes": "Certificate for ABC Leasing",
      "client_customer_code": "123456",
      "policy_id": 42,
      "policy_number": "POL-12345",
      "category_name": "CERTIFICATE",
      "category": {
        "id": 1,
        "name": "CERTIFICATE",
        "description": "Insurance certificates",
        "category_type": "client_document",
        "requires_policy": true,
        "sort_order": 1,
        "is_active": true,
        "document_count": 42,
        "created_at": "2026-01-10",
        "updated_at": "2026-01-15"
      }
    }
  ],
  "total": 15,
  "client_customer_code": "123456"
}
```

**Kotlin Interface**:
```kotlin
@GET("clients/{customer_code}/documents")
suspend fun getClientDocuments(
    @Path("customer_code") customerCode: String,
    @Query("category_id") categoryId: Int? = null,
    @Query("policy_id") policyId: Int? = null
): Response<DocumentListResponse>

data class DocumentListResponse(
    @Json(name = "data") val data: List<Document>,
    @Json(name = "total") val total: Int,
    @Json(name = "client_customer_code") val clientCustomerCode: String
)
```

**Usage Example**:
```kotlin
// Get all documents
val allDocs = documentApi.getClientDocuments("123456")

// Filter by category
val certificates = documentApi.getClientDocuments(
    customerCode = "123456",
    categoryId = 1 // CERTIFICATE
)

// Filter by policy
val policyDocs = documentApi.getClientDocuments(
    customerCode = "123456",
    policyId = 42
)
```

#### 3. Upload Client Document

**POST** `/clients/{customer_code}/documents`

**Content-Type**: `multipart/form-data`

**Form Fields**:
- `file`: File (required) - Max 10MB
- `document_category_id`: Integer (required)
- `policy_id`: Integer (optional)
- `notes`: String (optional)

**Response** (201 Created):
```json
{
  "message": "Document uploaded successfully",
  "document": {
    "id": 124,
    "filename": "insurance_policy.pdf",
    "file_size": 234567
  },
  "download_url": "/api/documents/124/download"
}
```

**Kotlin Interface**:
```kotlin
@Multipart
@POST("clients/{customer_code}/documents")
suspend fun uploadDocument(
    @Path("customer_code") customerCode: String,
    @Part file: MultipartBody.Part,
    @Part("document_category_id") categoryId: RequestBody,
    @Part("policy_id") policyId: RequestBody? = null,
    @Part("notes") notes: RequestBody? = null
): Response<UploadResponse>

data class UploadResponse(
    val message: String,
    val document: Document,
    val downloadUrl: String
)
```

**Usage Example**:
```kotlin
suspend fun uploadDocument(
    customerCode: String,
    file: File,
    categoryId: Int,
    policyId: Int? = null,
    notes: String? = null
): Result<Document> {
    try {
        // Create file part
        val requestFile = file.asRequestBody("application/octet-stream".toMediaTypeOrNull())
        val filePart = MultipartBody.Part.createFormData("file", file.name, requestFile)
        
        // Create other parts
        val categoryIdBody = categoryId.toString().toRequestBody("text/plain".toMediaTypeOrNull())
        val policyIdBody = policyId?.toString()?.toRequestBody("text/plain".toMediaTypeOrNull())
        val notesBody = notes?.toRequestBody("text/plain".toMediaTypeOrNull())
        
        // Upload
        val response = documentApi.uploadDocument(
            customerCode = customerCode,
            file = filePart,
            categoryId = categoryIdBody,
            policyId = policyIdBody,
            notes = notesBody
        )
        
        if (response.isSuccessful) {
            return Result.success(response.body()!!.document)
        } else {
            return Result.failure(Exception(response.errorBody()?.string()))
        }
    } catch (e: Exception) {
        return Result.failure(e)
    }
}
```

### Document Operations

#### 4. Get Document Metadata

**GET** `/documents/{document_id}`

**Response**:
```json
{
  "id": 123,
  "filename": "Certificate_2026.docx",
  "file_size": 45678,
  "uploaded_at": "2026-01-19",
  "category_name": "CERTIFICATE",
  "policy_number": "POL-12345",
  "notes": "Certificate for ABC Leasing"
}
```

**Kotlin Interface**:
```kotlin
@GET("documents/{document_id}")
suspend fun getDocument(
    @Path("document_id") documentId: Int
): Response<Document>
```

#### 5. Download Document

**GET** `/documents/{document_id}/download`

**Response**: Binary file stream with appropriate headers

**Kotlin Interface**:
```kotlin
@GET("documents/{document_id}/download")
@Streaming
suspend fun downloadDocument(
    @Path("document_id") documentId: Int
): Response<ResponseBody>
```

**Usage Example**:
```kotlin
suspend fun downloadDocument(documentId: Int, document: Document): Result<File> {
    try {
        val response = documentApi.downloadDocument(documentId)
        
        if (response.isSuccessful) {
            val body = response.body()
            if (body != null) {
                // Save to Downloads folder
                val downloadsDir = Environment.getExternalStoragePublicDirectory(
                    Environment.DIRECTORY_DOWNLOADS
                )
                val file = File(downloadsDir, document.filename)
                
                file.outputStream().use { output ->
                    body.byteStream().use { input ->
                        input.copyTo(output)
                    }
                }
                
                return Result.success(file)
            }
        }
        
        return Result.failure(Exception("Download failed"))
    } catch (e: Exception) {
        return Result.failure(e)
    }
}
```

#### 6. Update Document Metadata

**PUT** `/documents/{document_id}`

**Content-Type**: `application/json`

**Request Body**:
```json
{
  "document_category_id": 2,
  "notes": "Updated notes"
}
```

**Response**:
```json
{
  "message": "Document updated successfully",
  "document": { /* updated document */ }
}
```

**Kotlin Interface**:
```kotlin
@PUT("documents/{document_id}")
suspend fun updateDocument(
    @Path("document_id") documentId: Int,
    @Body updateData: DocumentUpdateRequest
): Response<UpdateResponse>

data class DocumentUpdateRequest(
    val documentCategoryId: Int?,
    val notes: String?
)

data class UpdateResponse(
    val message: String,
    val document: Document
)
```

#### 7. Delete Document

**DELETE** `/documents/{document_id}`

**Response**:
```json
{
  "message": "Document deleted successfully"
}
```

**Kotlin Interface**:
```kotlin
@DELETE("documents/{document_id}")
suspend fun deleteDocument(
    @Path("document_id") documentId: Int
): Response<MessageResponse>

data class MessageResponse(
    val message: String
)
```

#### 8. Reassign Document to Different Policy

**POST** `/documents/{document_id}/reassign`

**Content-Type**: `application/json`

**Request Body**:
```json
{
  "policy_id": 43
}
```

Or to move to "General":
```json
{
  "policy_id": null
}
```

**Response**:
```json
{
  "message": "Document reassigned successfully",
  "document": { /* updated document */ },
  "moved": true,
  "old_path": "docs/clientdocuments/123456/POL12345/file.docx",
  "new_path": "docs/clientdocuments/123456/POL67890/file.docx"
}
```

**Kotlin Interface**:
```kotlin
@POST("documents/{document_id}/reassign")
suspend fun reassignDocument(
    @Path("document_id") documentId: Int,
    @Body request: ReassignRequest
): Response<ReassignResponse>

data class ReassignRequest(
    val policyId: Int?
)

data class ReassignResponse(
    val message: String,
    val document: Document,
    val moved: Boolean,
    val oldPath: String,
    val newPath: String
)
```

### Template Operations

#### 9. Get All Templates

**GET** `/document-templates`

**Query Parameters**:
- `is_active`: `true`/`false` - Filter by active status
- `category`: Filter by category name
- `search`: Search in name/description
- `page`: Page number (default: 1)
- `per_page`: Items per page (default: 25)

**Note**: This endpoint supports pagination. The pagination fields are returned at the root level, not in a nested object.

**Response**:
```json
{
  "data": [
    {
      "id": 5,
      "name": "Auto Certificate of Insurance",
      "description": "Standard certificate for auto insurance",
      "category": "CERTIFICATE",
      "template_filename": "auto_cert.docx",
      "file_size": 45678,
      "uploaded_at": "2026-01-24T17:15:08.083614",
      "uploaded_by": "admin@example.com",
      "is_active": true,
      "requires_policy": true,
      "show_coverages": false,
      "show_certificate_holder": true,
      "show_named_insured": false,
      "version": 2,
      "field_count": 10,
      "extracted_variables": ["client_name", "policy_number", "certificate_holder"],
      "generation_count": 5,
      "last_generated_at": "2026-01-26T14:30:00.123456",
      "created_at": "2026-01-24T12:00:00.000000",
      "updated_at": "2026-01-24T17:15:15.037053"
    }
  ],
  "total": 8,
  "page": 1,
  "per_page": 25,
  "pages": 1
}
```

**Kotlin Interface**:
```kotlin
@GET("document-templates")
suspend fun getTemplates(
    @Query("is_active") isActive: Boolean? = null,
    @Query("category") category: String? = null,
    @Query("search") search: String? = null,
    @Query("page") page: Int? = 1,
    @Query("per_page") perPage: Int? = 100
): Response<TemplateListResponse>

data class TemplateListResponse(
    @Json(name = "data") val data: List<DocumentTemplate>,
    @Json(name = "total") val total: Int,
    @Json(name = "page") val page: Int,
    @Json(name = "per_page") val perPage: Int,
    @Json(name = "pages") val pages: Int
)
```

#### 10. Get Template Details

**GET** `/document-templates/{template_id}`

**Response**:
```json
{
  "id": 5,
  "name": "Auto Certificate of Insurance",
  "description": "Standard certificate for auto insurance policies",
  "category": "CERTIFICATE",
  "is_active": true,
  "requires_policy": true,
  "show_coverages": false,
  "show_certificate_holder": true,
  "show_named_insured": false,
  "custom_fields": {
    "fields": [
      {
        "field_name": "certificate_holder",
        "field_type": "text",
        "label": "Certificate Holder",
        "is_required": true
      },
      {
        "field_name": "chk_broker_consent",
        "field_type": "checkbox",
        "label": "Broker Consent",
        "default_value": "false"
      }
    ]
  }
}
```

**Kotlin Interface**:
```kotlin
@GET("document-templates/{template_id}")
suspend fun getTemplate(
    @Path("template_id") templateId: Int
): Response<DocumentTemplate>
```

#### 11. Generate Document from Template

**POST** `/document-templates/{template_id}/generate`

**Content-Type**: `application/json`

**Request Body**:
```json
{
  "client_code": "123456",
  "policy_id": 42,
  "custom_values": {
    "certificate_holder": "ABC Leasing Company",
    "chk_broker_consent": true
  }
}
```

**Response**:
```json
{
  "message": "Document generated successfully",
  "document": {
    "id": 125,
    "filename": "Auto_Certificate_John_Doe_POL12345_20260119_143000.docx",
    "file_size": 56789,
    "template_id": 5
  },
  "download_url": "/api/documents/125/download"
}
```

**Kotlin Interface**:
```kotlin
@POST("document-templates/{template_id}/generate")
suspend fun generateDocument(
    @Path("template_id") templateId: Int,
    @Body request: GenerateDocumentRequest
): Response<GenerateDocumentResponse>

data class GenerateDocumentRequest(
    val clientCode: String,
    val policyId: Int?,
    val customValues: Map<String, Any>
)

data class GenerateDocumentResponse(
    val message: String,
    val document: Document,
    val downloadUrl: String
)
```

---

## File Operations

### Multi-File Upload

The system supports uploading multiple files with individual categorization. Each file can have:
- Its own category
- Its own policy assignment
- Its own notes

**UI Pattern**: 
- User selects multiple files
- Each file gets an expansion panel showing:
  - File name and size
  - Category selector
  - Policy selector (if category requires it)
  - Notes field
- All files validated before upload
- Sequential upload with progress tracking

**Implementation**:

```kotlin
data class FileEntry(
    val file: File,
    var categoryId: Int? = null,
    var policyId: Int? = null,
    var notes: String? = null
)

suspend fun uploadMultipleDocuments(
    customerCode: String,
    fileEntries: List<FileEntry>,
    onProgress: (current: Int, total: Int) -> Unit
): Result<List<Document>> {
    val uploadedDocuments = mutableListOf<Document>()
    val errors = mutableListOf<String>()
    
    // Validate all files have categories
    fileEntries.forEach { entry ->
        if (entry.categoryId == null) {
            errors.add("${entry.file.name}: Missing category")
        }
    }
    
    if (errors.isNotEmpty()) {
        return Result.failure(Exception(errors.joinToString("\n")))
    }
    
    // Upload sequentially with progress
    fileEntries.forEachIndexed { index, entry ->
        try {
            val result = uploadDocument(
                customerCode = customerCode,
                file = entry.file,
                categoryId = entry.categoryId!!,
                policyId = entry.policyId,
                notes = entry.notes
            )
            
            result.onSuccess { document ->
                uploadedDocuments.add(document)
            }.onFailure { error ->
                errors.add("${entry.file.name}: ${error.message}")
            }
            
            onProgress(index + 1, fileEntries.size)
            
        } catch (e: Exception) {
            errors.add("${entry.file.name}: ${e.message}")
        }
    }
    
    return if (errors.isEmpty()) {
        Result.success(uploadedDocuments)
    } else {
        Result.failure(Exception(errors.joinToString("\n")))
    }
}
```

### File Size Limits

**Maximum File Size**: 10MB per file

**Validation**:
```kotlin
fun validateFileSize(file: File): Boolean {
    val maxSizeBytes = 10 * 1024 * 1024 // 10MB
    return file.length() <= maxSizeBytes
}

fun formatFileSize(bytes: Long): String {
    return when {
        bytes < 1024 -> "$bytes B"
        bytes < 1024 * 1024 -> "${bytes / 1024} KB"
        else -> String.format("%.2f MB", bytes / (1024.0 * 1024.0))
    }
}
```

### Supported File Types

**Common Types**:
- Documents: `.pdf`, `.docx`, `.doc`, `.txt`
- Images: `.jpg`, `.jpeg`, `.png`, `.gif`
- Spreadsheets: `.xlsx`, `.xls`, `.csv`
- Other: `.zip`, `.msg`

**MIME Type Detection**:
```kotlin
fun getMimeType(file: File): String {
    val extension = file.extension.lowercase()
    return when (extension) {
        "pdf" -> "application/pdf"
        "docx" -> "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        "doc" -> "application/msword"
        "xlsx" -> "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        "xls" -> "application/vnd.ms-excel"
        "jpg", "jpeg" -> "image/jpeg"
        "png" -> "image/png"
        "gif" -> "image/gif"
        "txt" -> "text/plain"
        "csv" -> "text/csv"
        "zip" -> "application/zip"
        else -> "application/octet-stream"
    }
}
```

### Download and Save

**Download with Notification**:
```kotlin
suspend fun downloadDocumentWithNotification(
    context: Context,
    documentId: Int,
    document: Document
): Result<File> {
    // Show notification
    val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    val notificationId = documentId
    
    val builder = NotificationCompat.Builder(context, CHANNEL_ID)
        .setSmallIcon(android.R.drawable.stat_sys_download)
        .setContentTitle("Downloading ${document.filename}")
        .setProgress(100, 0, true)
        .setPriority(NotificationCompat.PRIORITY_LOW)
    
    notificationManager.notify(notificationId, builder.build())
    
    try {
        val result = downloadDocument(documentId, document)
        
        result.onSuccess { file ->
            // Update notification - complete
            builder.setContentText("Download complete")
                .setProgress(0, 0, false)
                .setSmallIcon(android.R.drawable.stat_sys_download_done)
            notificationManager.notify(notificationId, builder.build())
            
            // Open file intent
            val uri = FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                file
            )
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, document.mimeType)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            val pendingIntent = PendingIntent.getActivity(
                context, 0, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            builder.setContentIntent(pendingIntent)
            notificationManager.notify(notificationId, builder.build())
        }
        
        result.onFailure {
            // Update notification - error
            builder.setContentText("Download failed")
                .setProgress(0, 0, false)
                .setSmallIcon(android.R.drawable.stat_notify_error)
            notificationManager.notify(notificationId, builder.build())
        }
        
        return result
        
    } catch (e: Exception) {
        notificationManager.cancel(notificationId)
        return Result.failure(e)
    }
}
```

---

## UI Components

### 1. Documents List Screen

**Purpose**: Display all documents for a client with filtering and actions

**Key Features**:
- List/Grid view toggle
- Filter by category dropdown
- Filter by policy dropdown
- Search by filename/notes
- Pull-to-refresh
- Actions: View, Download, Edit, Delete

**Layout Structure**:
```xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.coordinatorlayout.widget.CoordinatorLayout>
    
    <com.google.android.material.appbar.AppBarLayout>
        <androidx.appcompat.widget.Toolbar />
        
        <!-- Filter chips -->
        <HorizontalScrollView>
            <com.google.android.material.chip.ChipGroup>
                <Chip text="All Categories" />
                <Chip text="Certificates" />
                <Chip text="Policies" />
            </com.google.android.material.chip.ChipGroup>
        </HorizontalScrollView>
    </com.google.android.material.appbar.AppBarLayout>
    
    <androidx.swiperefreshlayout.widget.SwipeRefreshLayout>
        <androidx.recyclerview.widget.RecyclerView />
    </androidx.swiperefreshlayout.widget.SwipeRefreshLayout>
    
    <com.google.android.material.floatingactionbutton.ExtendedFloatingActionButton
        text="Generate"
        icon="@drawable/ic_document_add" />
        
    <com.google.android.material.floatingactionbutton.FloatingActionButton
        icon="@drawable/ic_upload" />
        
</androidx.coordinatorlayout.widget.CoordinatorLayout>
```

**RecyclerView Adapter**:
```kotlin
class DocumentsAdapter(
    private val onDocumentClick: (Document) -> Unit,
    private val onDownloadClick: (Document) -> Unit,
    private val onEditClick: (Document) -> Unit,
    private val onDeleteClick: (Document) -> Unit
) : ListAdapter<Document, DocumentViewHolder>(DocumentDiffCallback()) {
    
    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): DocumentViewHolder {
        val binding = ItemDocumentBinding.inflate(
            LayoutInflater.from(parent.context), parent, false
        )
        return DocumentViewHolder(binding)
    }
    
    override fun onBindViewHolder(holder: DocumentViewHolder, position: Int) {
        holder.bind(getItem(position))
    }
    
    inner class DocumentViewHolder(
        private val binding: ItemDocumentBinding
    ) : RecyclerView.ViewHolder(binding.root) {
        
        fun bind(document: Document) {
            binding.apply {
                tvFilename.text = document.filename
                tvCategory.text = document.categoryName
                tvPolicy.text = document.policyNumber ?: "General"
                tvDate.text = formatDate(document.uploadedAt)
                tvFileSize.text = formatFileSize(document.fileSize?.toLong() ?: 0)
                tvNotes.text = document.notes
                tvNotes.isVisible = !document.notes.isNullOrEmpty()
                
                // File icon based on extension
                ivFileIcon.setImageResource(getFileIcon(document.filename))
                
                // Click listeners
                root.setOnClickListener { onDocumentClick(document) }
                btnDownload.setOnClickListener { onDownloadClick(document) }
                btnEdit.setOnClickListener { onEditClick(document) }
                btnDelete.setOnClickListener { onDeleteClick(document) }
            }
        }
    }
}

class DocumentDiffCallback : DiffUtil.ItemCallback<Document>() {
    override fun areItemsTheSame(oldItem: Document, newItem: Document): Boolean {
        return oldItem.id == newItem.id
    }
    
    override fun areContentsTheSame(oldItem: Document, newItem: Document): Boolean {
        return oldItem == newItem
    }
}
```

### 2. Multi-File Upload Dialog

**Purpose**: Upload multiple files with individual categorization

**Key Features**:
- File picker (multiple selection)
- Expansion panels for each file
- Category dropdown per file
- Policy dropdown per file (if required)
- Notes field per file
- Validation before upload
- Progress tracking

**Layout**:
```xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.constraintlayout.widget.ConstraintLayout>
    
    <TextView
        android:text="Upload Documents"
        style="@style/TextAppearance.Material3.HeadlineSmall" />
    
    <Button
        android:id="@+id/btnSelectFiles"
        android:text="Select Files"
        android:icon="@drawable/ic_file" />
    
    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/rvFileEntries"
        tools:listitem="@layout/item_file_entry" />
    
    <com.google.android.material.progressindicator.LinearProgressIndicator
        android:id="@+id/progressBar"
        android:visibility="gone" />
    
    <TextView
        android:id="@+id/tvProgress"
        android:text="Uploading 1 of 3..."
        android:visibility="gone" />
    
    <LinearLayout>
        <Button
            android:id="@+id/btnCancel"
            android:text="Cancel"
            style="@style/Widget.Material3.Button.TextButton" />
        <Button
            android:id="@+id/btnUpload"
            android:text="Upload All"
            android:enabled="false" />
    </LinearLayout>
    
</androidx.constraintlayout.widget.ConstraintLayout>
```

**File Entry Item Layout** (`item_file_entry.xml`):
```xml
<?xml version="1.0" encoding="utf-8"?>
<com.google.android.material.card.MaterialCardView
    style="@style/Widget.Material3.CardView.Elevated">
    
    <LinearLayout android:orientation="vertical">
        
        <!-- File header -->
        <LinearLayout android:orientation="horizontal">
            <ImageView
                android:id="@+id/ivFileIcon"
                android:src="@drawable/ic_document" />
            <TextView
                android:id="@+id/tvFilename"
                android:textAppearance="@style/TextAppearance.Material3.BodyLarge" />
            <TextView
                android:id="@+id/tvFileSize"
                android:textAppearance="@style/TextAppearance.Material3.BodySmall" />
            <ImageButton
                android:id="@+id/btnRemoveFile"
                android:src="@drawable/ic_close" />
        </LinearLayout>
        
        <!-- Expandable content -->
        <LinearLayout
            android:id="@+id/expandedContent"
            android:orientation="vertical"
            android:visibility="gone">
            
            <com.google.android.material.textfield.TextInputLayout
                style="@style/Widget.Material3.TextInputLayout.ExposedDropdownMenu">
                <AutoCompleteTextView
                    android:id="@+id/actvCategory"
                    android:hint="Category *" />
            </com.google.android.material.textfield.TextInputLayout>
            
            <com.google.android.material.textfield.TextInputLayout
                android:id="@+id/tilPolicy"
                style="@style/Widget.Material3.TextInputLayout.ExposedDropdownMenu">
                <AutoCompleteTextView
                    android:id="@+id/actvPolicy"
                    android:hint="Policy" />
            </com.google.android.material.textfield.TextInputLayout>
            
            <com.google.android.material.textfield.TextInputLayout>
                <com.google.android.material.textfield.TextInputEditText
                    android:id="@+id/etNotes"
                    android:hint="Notes (optional)"
                    android:inputType="textMultiLine"
                    android:lines="2" />
            </com.google.android.material.textfield.TextInputLayout>
            
        </LinearLayout>
        
    </LinearLayout>
    
</com.google.android.material.card.MaterialCardView>
```

**ViewModel**:
```kotlin
class UploadDocumentViewModel : ViewModel() {
    
    private val _fileEntries = MutableStateFlow<List<FileEntry>>(emptyList())
    val fileEntries: StateFlow<List<FileEntry>> = _fileEntries.asStateFlow()
    
    private val _categories = MutableStateFlow<List<DocumentCategory>>(emptyList())
    val categories: StateFlow<List<DocumentCategory>> = _categories.asStateFlow()
    
    private val _policies = MutableStateFlow<List<Policy>>(emptyList())
    val policies: StateFlow<List<Policy>> = _policies.asStateFlow()
    
    private val _uploadProgress = MutableStateFlow<UploadProgress?>(null)
    val uploadProgress: StateFlow<UploadProgress?> = _uploadProgress.asStateFlow()
    
    private val _uploadResult = MutableSharedFlow<Result<List<Document>>>()
    val uploadResult = _uploadResult.asSharedFlow()
    
    fun loadData(customerCode: String) {
        viewModelScope.launch {
            // Load categories and policies in parallel
            val categoriesDeferred = async { documentApi.getCategories() }
            val policiesDeferred = async { clientApi.getClientPolicies(customerCode) }
            
            try {
                val categoriesResponse = categoriesDeferred.await()
                if (categoriesResponse.isSuccessful) {
                    _categories.value = categoriesResponse.body()?.data ?: emptyList()
                }
                
                val policiesResponse = policiesDeferred.await()
                if (policiesResponse.isSuccessful) {
                    _policies.value = policiesResponse.body()?.data ?: emptyList()
                }
            } catch (e: Exception) {
                // Handle error
            }
        }
    }
    
    fun addFiles(files: List<File>) {
        val newEntries = files.map { FileEntry(it) }
        _fileEntries.value = _fileEntries.value + newEntries
    }
    
    fun removeFile(entry: FileEntry) {
        _fileEntries.value = _fileEntries.value - entry
    }
    
    fun updateFileEntry(entry: FileEntry, update: FileEntry.() -> Unit) {
        val updated = _fileEntries.value.toMutableList()
        val index = updated.indexOfFirst { it.file.path == entry.file.path }
        if (index != -1) {
            updated[index].update()
            _fileEntries.value = updated
        }
    }
    
    fun validateEntries(): List<String> {
        val errors = mutableListOf<String>()
        
        _fileEntries.value.forEach { entry ->
            if (entry.categoryId == null) {
                errors.add("${entry.file.name}: Category required")
            }
            
            val category = _categories.value.find { it.id == entry.categoryId }
            if (category?.requiresPolicy == true && entry.policyId == null) {
                errors.add("${entry.file.name}: Policy required for this category")
            }
            
            if (entry.file.length() > 10 * 1024 * 1024) {
                errors.add("${entry.file.name}: File too large (max 10MB)")
            }
        }
        
        return errors
    }
    
    fun uploadAll(customerCode: String) {
        viewModelScope.launch {
            val entries = _fileEntries.value
            val errors = validateEntries()
            
            if (errors.isNotEmpty()) {
                _uploadResult.emit(Result.failure(Exception(errors.joinToString("\n"))))
                return@launch
            }
            
            val uploadedDocs = mutableListOf<Document>()
            val uploadErrors = mutableListOf<String>()
            
            entries.forEachIndexed { index, entry ->
                _uploadProgress.value = UploadProgress(index + 1, entries.size)
                
                try {
                    val result = uploadDocument(
                        customerCode = customerCode,
                        file = entry.file,
                        categoryId = entry.categoryId!!,
                        policyId = entry.policyId,
                        notes = entry.notes
                    )
                    
                    result.onSuccess { doc ->
                        uploadedDocs.add(doc)
                    }.onFailure { error ->
                        uploadErrors.add("${entry.file.name}: ${error.message}")
                    }
                    
                } catch (e: Exception) {
                    uploadErrors.add("${entry.file.name}: ${e.message}")
                }
            }
            
            _uploadProgress.value = null
            
            if (uploadErrors.isEmpty()) {
                _uploadResult.emit(Result.success(uploadedDocs))
            } else {
                _uploadResult.emit(Result.failure(Exception(uploadErrors.joinToString("\n"))))
            }
        }
    }
}

data class UploadProgress(
    val current: Int,
    val total: Int
)
```

### 3. Generate Document Wizard

**Purpose**: Multi-step wizard for generating documents from templates

**Steps**:
1. Select template (with category filter)
2. Select policy (if template requires it)
3. Fill custom fields
4. Review and generate

**Navigation Component**:
```xml
<navigation>
    <fragment
        android:id="@+id/templateSelectionFragment"
        android:name=".TemplateSelectionFragment">
        <action
            android:id="@+id/action_to_policySelection"
            app:destination="@id/policySelectionFragment" />
    </fragment>
    
    <fragment
        android:id="@+id/policySelectionFragment"
        android:name=".PolicySelectionFragment">
        <action
            android:id="@+id/action_to_customFields"
            app:destination="@id/customFieldsFragment" />
    </fragment>
    
    <fragment
        android:id="@+id/customFieldsFragment"
        android:name=".CustomFieldsFragment">
        <action
            android:id="@+id/action_to_review"
            app:destination="@id/reviewFragment" />
    </fragment>
    
    <fragment
        android:id="@+id/reviewFragment"
        android:name=".ReviewFragment" />
</navigation>
```

**Shared ViewModel**:
```kotlin
class GenerateDocumentViewModel : ViewModel() {
    
    private val _selectedTemplate = MutableStateFlow<DocumentTemplate?>(null)
    val selectedTemplate: StateFlow<DocumentTemplate?> = _selectedTemplate.asStateFlow()
    
    private val _selectedPolicy = MutableStateFlow<Policy?>(null)
    val selectedPolicy: StateFlow<Policy?> = _selectedPolicy.asStateFlow()
    
    private val _customValues = MutableStateFlow<Map<String, Any>>(emptyMap())
    val customValues: StateFlow<Map<String, Any>> = _customValues.asStateFlow()
    
    private val _generationResult = MutableSharedFlow<Result<Document>>()
    val generationResult = _generationResult.asSharedFlow()
    
    fun setTemplate(template: DocumentTemplate) {
        _selectedTemplate.value = template
    }
    
    fun setPolicy(policy: Policy) {
        _selectedPolicy.value = policy
    }
    
    fun setCustomValue(fieldName: String, value: Any) {
        _customValues.value = _customValues.value + (fieldName to value)
    }
    
    fun generateDocument(customerCode: String) {
        viewModelScope.launch {
            val template = _selectedTemplate.value ?: return@launch
            val policy = _selectedPolicy.value
            
            try {
                val request = GenerateDocumentRequest(
                    clientCode = customerCode,
                    policyId = policy?.id,
                    customValues = _customValues.value
                )
                
                val response = documentApi.generateDocument(template.id, request)
                
                if (response.isSuccessful) {
                    val document = response.body()!!.document
                    _generationResult.emit(Result.success(document))
                } else {
                    _generationResult.emit(Result.failure(
                        Exception(response.errorBody()?.string() ?: "Generation failed")
                    ))
                }
            } catch (e: Exception) {
                _generationResult.emit(Result.failure(e))
            }
        }
    }
}
```

**Custom Fields Fragment**:
```kotlin
class CustomFieldsFragment : Fragment() {
    
    private val viewModel: GenerateDocumentViewModel by activityViewModels()
    private lateinit var binding: FragmentCustomFieldsBinding
    
    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        
        viewLifecycleOwner.lifecycleScope.launch {
            viewModel.selectedTemplate.collect { template ->
                template?.let { renderCustomFields(it) }
            }
        }
    }
    
    private fun renderCustomFields(template: DocumentTemplate) {
        val customFieldsJson = template.customFields ?: return
        val customFields = parseCustomFields(customFieldsJson)
        
        binding.llFieldsContainer.removeAllViews()
        
        customFields.fields.forEach { field ->
            val fieldView = when (field.fieldType) {
                "text" -> createTextField(field)
                "date" -> createDateField(field)
                "checkbox" -> createCheckboxField(field)
                else -> null
            }
            
            fieldView?.let { binding.llFieldsContainer.addView(it) }
        }
    }
    
    private fun createTextField(field: CustomField): View {
        val inputLayout = TextInputLayout(requireContext()).apply {
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = 16.dpToPx()
            }
            hint = field.label ?: field.fieldName
            isHintEnabled = true
        }
        
        val editText = TextInputEditText(requireContext()).apply {
            setText(field.defaultValue)
            addTextChangedListener { text ->
                viewModel.setCustomValue(field.fieldName, text.toString())
            }
        }
        
        inputLayout.addView(editText)
        return inputLayout
    }
    
    private fun createDateField(field: CustomField): View {
        val inputLayout = TextInputLayout(requireContext()).apply {
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = 16.dpToPx()
            }
            hint = field.label ?: field.fieldName
            endIconMode = TextInputLayout.END_ICON_CUSTOM
            endIconDrawable = ContextCompat.getDrawable(requireContext(), R.drawable.ic_calendar)
        }
        
        val editText = TextInputEditText(requireContext()).apply {
            isFocusable = false
            isClickable = true
            setText(field.defaultValue)
            
            setOnClickListener {
                showDatePicker { selectedDate ->
                    setText(selectedDate)
                    viewModel.setCustomValue(field.fieldName, selectedDate)
                }
            }
        }
        
        inputLayout.addView(editText)
        return inputLayout
    }
    
    private fun createCheckboxField(field: CustomField): View {
        val checkbox = MaterialCheckBox(requireContext()).apply {
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = 16.dpToPx()
            }
            text = field.label ?: field.fieldName
            isChecked = field.defaultValue?.toBoolean() ?: false
            
            setOnCheckedChangeListener { _, isChecked ->
                viewModel.setCustomValue(field.fieldName, isChecked)
            }
        }
        
        return checkbox
    }
}
```

---

## Implementation Examples

### Complete Documents Screen

```kotlin
class ClientDocumentsActivity : AppCompatActivity() {
    
    private lateinit var binding: ActivityClientDocumentsBinding
    private val viewModel: DocumentsViewModel by viewModels()
    private lateinit var adapter: DocumentsAdapter
    
    private val customerCode: String by lazy {
        intent.getStringExtra("customer_code") ?: ""
    }
    
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityClientDocumentsBinding.inflate(layoutInflater)
        setContentView(binding.root)
        
        setupToolbar()
        setupRecyclerView()
        setupFab()
        setupFilters()
        observeViewModel()
        
        viewModel.loadData(customerCode)
    }
    
    private fun setupToolbar() {
        setSupportActionBar(binding.toolbar)
        supportActionBar?.setDisplayHomeAsUpEnabled(true)
        supportActionBar?.title = "Documents"
    }
    
    private fun setupRecyclerView() {
        adapter = DocumentsAdapter(
            onDocumentClick = { document ->
                showDocumentDetails(document)
            },
            onDownloadClick = { document ->
                downloadDocument(document)
            },
            onEditClick = { document ->
                showEditDialog(document)
            },
            onDeleteClick = { document ->
                confirmDelete(document)
            }
        )
        
        binding.rvDocuments.adapter = adapter
        binding.rvDocuments.layoutManager = LinearLayoutManager(this)
        binding.rvDocuments.addItemDecoration(
            DividerItemDecoration(this, DividerItemDecoration.VERTICAL)
        )
        
        binding.swipeRefresh.setOnRefreshListener {
            viewModel.loadDocuments(customerCode)
        }
    }
    
    private fun setupFab() {
        binding.fabGenerate.setOnClickListener {
            startActivity(Intent(this, GenerateDocumentActivity::class.java).apply {
                putExtra("customer_code", customerCode)
            })
        }
        
        binding.fabUpload.setOnClickListener {
            showUploadDialog()
        }
    }
    
    private fun setupFilters() {
        // Category filter
        lifecycleScope.launch {
            viewModel.categories.collect { categories ->
                val adapter = ArrayAdapter(
                    this@ClientDocumentsActivity,
                    android.R.layout.simple_dropdown_item_1line,
                    listOf("All Categories") + categories.map { it.name }
                )
                binding.actvCategoryFilter.setAdapter(adapter)
            }
        }
        
        binding.actvCategoryFilter.setOnItemClickListener { _, _, position, _ ->
            val categoryId = if (position == 0) null else viewModel.categories.value[position - 1].id
            viewModel.filterByCategory(categoryId)
        }
        
        // Policy filter
        lifecycleScope.launch {
            viewModel.policies.collect { policies ->
                val adapter = ArrayAdapter(
                    this@ClientDocumentsActivity,
                    android.R.layout.simple_dropdown_item_1line,
                    listOf("All Policies", "General") + policies.map { it.policyNumber }
                )
                binding.actvPolicyFilter.setAdapter(adapter)
            }
        }
        
        binding.actvPolicyFilter.setOnItemClickListener { _, _, position, _ ->
            when (position) {
                0 -> viewModel.filterByPolicy(null)
                1 -> viewModel.filterByPolicy(-1) // General (no policy)
                else -> viewModel.filterByPolicy(viewModel.policies.value[position - 2].id)
            }
        }
        
        // Search
        binding.etSearch.addTextChangedListener { text ->
            viewModel.search(text.toString())
        }
    }
    
    private fun observeViewModel() {
        lifecycleScope.launch {
            viewModel.documents.collect { documents ->
                adapter.submitList(documents)
                binding.swipeRefresh.isRefreshing = false
            }
        }
        
        lifecycleScope.launch {
            viewModel.loading.collect { loading ->
                binding.progressBar.isVisible = loading
            }
        }
        
        lifecycleScope.launch {
            viewModel.error.collect { error ->
                error?.let {
                    Snackbar.make(binding.root, it, Snackbar.LENGTH_LONG).show()
                }
            }
        }
    }
    
    private fun downloadDocument(document: Document) {
        lifecycleScope.launch {
            val result = viewModel.downloadDocument(document)
            result.onSuccess { file ->
                Snackbar.make(binding.root, "Downloaded to ${file.path}", Snackbar.LENGTH_LONG)
                    .setAction("Open") {
                        openFile(file, document.mimeType)
                    }
                    .show()
            }.onFailure { error ->
                Snackbar.make(binding.root, "Download failed: ${error.message}", Snackbar.LENGTH_LONG).show()
            }
        }
    }
    
    private fun showUploadDialog() {
        val dialog = UploadDocumentDialog.newInstance(customerCode)
        dialog.show(supportFragmentManager, "upload")
    }
    
    private fun showEditDialog(document: Document) {
        val dialog = EditDocumentDialog.newInstance(document)
        dialog.show(supportFragmentManager, "edit")
    }
    
    private fun confirmDelete(document: Document) {
        MaterialAlertDialogBuilder(this)
            .setTitle("Delete Document")
            .setMessage("Are you sure you want to delete ${document.filename}?")
            .setPositiveButton("Delete") { _, _ ->
                viewModel.deleteDocument(document)
            }
            .setNegativeButton("Cancel", null)
            .show()
    }
    
    private fun openFile(file: File, mimeType: String?) {
        val uri = FileProvider.getUriForFile(
            this,
            "${packageName}.fileprovider",
            file
        )
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mimeType ?: "application/octet-stream")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        try {
            startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            Snackbar.make(binding.root, "No app found to open this file", Snackbar.LENGTH_LONG).show()
        }
    }
}
```

### ViewModel

```kotlin
class DocumentsViewModel : ViewModel() {
    
    private val _documents = MutableStateFlow<List<Document>>(emptyList())
    val documents: StateFlow<List<Document>> = _documents.asStateFlow()
    
    private val _categories = MutableStateFlow<List<DocumentCategory>>(emptyList())
    val categories: StateFlow<List<DocumentCategory>> = _categories.asStateFlow()
    
    private val _policies = MutableStateFlow<List<Policy>>(emptyList())
    val policies: StateFlow<List<Policy>> = _policies.asStateFlow()
    
    private val _loading = MutableStateFlow(false)
    val loading: StateFlow<Boolean> = _loading.asStateFlow()
    
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()
    
    private var allDocuments = listOf<Document>()
    private var categoryFilter: Int? = null
    private var policyFilter: Int? = null
    private var searchQuery = ""
    
    fun loadData(customerCode: String) {
        viewModelScope.launch {
            _loading.value = true
            try {
                // Load in parallel
                val docsDeferred = async { documentApi.getClientDocuments(customerCode) }
                val categoriesDeferred = async { documentApi.getCategories() }
                val policiesDeferred = async { clientApi.getClientPolicies(customerCode) }
                
                val docsResponse = docsDeferred.await()
                if (docsResponse.isSuccessful) {
                    allDocuments = docsResponse.body()?.data ?: emptyList()
                    applyFilters()
                }
                
                val categoriesResponse = categoriesDeferred.await()
                if (categoriesResponse.isSuccessful) {
                    _categories.value = categoriesResponse.body()?.data ?: emptyList()
                }
                
                val policiesResponse = policiesDeferred.await()
                if (policiesResponse.isSuccessful) {
                    _policies.value = policiesResponse.body()?.data ?: emptyList()
                }
                
            } catch (e: Exception) {
                _error.value = "Failed to load data: ${e.message}"
            } finally {
                _loading.value = false
            }
        }
    }
    
    fun loadDocuments(customerCode: String) {
        viewModelScope.launch {
            try {
                val response = documentApi.getClientDocuments(customerCode)
                if (response.isSuccessful) {
                    allDocuments = response.body()?.data ?: emptyList()
                    applyFilters()
                } else {
                    _error.value = "Failed to load documents"
                }
            } catch (e: Exception) {
                _error.value = "Error: ${e.message}"
            }
        }
    }
    
    fun filterByCategory(categoryId: Int?) {
        categoryFilter = categoryId
        applyFilters()
    }
    
    fun filterByPolicy(policyId: Int?) {
        policyFilter = policyId
        applyFilters()
    }
    
    fun search(query: String) {
        searchQuery = query
        applyFilters()
    }
    
    private fun applyFilters() {
        var filtered = allDocuments
        
        // Category filter
        categoryFilter?.let { catId ->
            filtered = filtered.filter { it.documentCategoryId == catId }
        }
        
        // Policy filter
        policyFilter?.let { polId ->
            filtered = when (polId) {
                -1 -> filtered.filter { it.policyId == null } // General
                else -> filtered.filter { it.policyId == polId }
            }
        }
        
        // Search filter
        if (searchQuery.isNotEmpty()) {
            val query = searchQuery.lowercase()
            filtered = filtered.filter {
                it.filename.lowercase().contains(query) ||
                it.notes?.lowercase()?.contains(query) == true ||
                it.categoryName?.lowercase()?.contains(query) == true ||
                it.policyNumber?.lowercase()?.contains(query) == true
            }
        }
        
        _documents.value = filtered
    }
    
    suspend fun downloadDocument(document: Document): Result<File> {
        return try {
            val response = documentApi.downloadDocument(document.id)
            
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    val downloadsDir = Environment.getExternalStoragePublicDirectory(
                        Environment.DIRECTORY_DOWNLOADS
                    )
                    val file = File(downloadsDir, document.filename)
                    
                    file.outputStream().use { output ->
                        body.byteStream().use { input ->
                            input.copyTo(output)
                        }
                    }
                    
                    Result.success(file)
                } else {
                    Result.failure(Exception("Empty response"))
                }
            } else {
                Result.failure(Exception("Download failed: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
    
    fun deleteDocument(document: Document) {
        viewModelScope.launch {
            try {
                val response = documentApi.deleteDocument(document.id)
                if (response.isSuccessful) {
                    allDocuments = allDocuments.filter { it.id != document.id }
                    applyFilters()
                } else {
                    _error.value = "Failed to delete document"
                }
            } catch (e: Exception) {
                _error.value = "Error: ${e.message}"
            }
        }
    }
}
```

---

## Error Handling

### Common HTTP Error Codes

| Code | Meaning | Action |
|------|---------|--------|
| 400 | Bad Request | Show validation errors to user |
| 401 | Unauthorized | Redirect to login, refresh token |
| 404 | Not Found | Show "Document not found" message |
| 409 | Conflict | Show duplicate/conflict error |
| 413 | Payload Too Large | Show "File too large (max 10MB)" |
| 500 | Server Error | Show generic error, retry option |

### Error Response Format

```json
{
  "error": "Error message description"
}
```

### Error Handling Pattern

```kotlin
suspend fun <T> safeApiCall(
    apiCall: suspend () -> Response<T>
): Result<T> {
    return try {
        val response = apiCall()
        
        if (response.isSuccessful) {
            response.body()?.let {
                Result.success(it)
            } ?: Result.failure(Exception("Empty response"))
        } else {
            val errorBody = response.errorBody()?.string()
            val errorMessage = try {
                JSONObject(errorBody ?: "{}").getString("error")
            } catch (e: Exception) {
                "Error ${response.code()}: ${response.message()}"
            }
            Result.failure(Exception(errorMessage))
        }
    } catch (e: IOException) {
        Result.failure(Exception("Network error: ${e.message}"))
    } catch (e: HttpException) {
        Result.failure(Exception("HTTP error: ${e.message}"))
    } catch (e: Exception) {
        Result.failure(Exception("Unexpected error: ${e.message}"))
    }
}

// Usage
val result = safeApiCall {
    documentApi.getClientDocuments(customerCode)
}

result.onSuccess { response ->
    // Handle success
}.onFailure { error ->
    // Handle error
    showError(error.message ?: "Unknown error")
}
```

### Validation Errors

**File Size**:
```kotlin
if (file.length() > 10 * 1024 * 1024) {
    throw Exception("File size exceeds 10MB limit")
}
```

**Required Fields**:
```kotlin
if (categoryId == null) {
    throw Exception("Category is required")
}

if (category.requiresPolicy && policyId == null) {
    throw Exception("Policy is required for this category")
}
```

**File Type**:
```kotlin
val allowedExtensions = listOf("pdf", "docx", "doc", "txt", "jpg", "jpeg", "png", "xlsx", "xls", "csv")
val extension = file.extension.lowercase()

if (extension !in allowedExtensions) {
    throw Exception("File type not supported")
}
```

---

## Best Practices

### 1. Caching

**Cache Categories**:
```kotlin
object CategoryCache {
    private var categories: List<DocumentCategory>? = null
    private var lastFetch: Long = 0
    private const val CACHE_DURATION = 5 * 60 * 1000L // 5 minutes
    
    suspend fun getCategories(forceRefresh: Boolean = false): List<DocumentCategory> {
        val now = System.currentTimeMillis()
        
        if (!forceRefresh && categories != null && (now - lastFetch) < CACHE_DURATION) {
            return categories!!
        }
        
        val response = documentApi.getCategories()
        if (response.isSuccessful) {
            categories = response.body()?.data
            lastFetch = now
        }
        
        return categories ?: emptyList()
    }
}
```

### 2. Client-Side Filtering

Since the API returns all documents without pagination, implement efficient client-side filtering:

```kotlin
class DocumentsViewModel : ViewModel() {
    
    private val _allDocuments = MutableStateFlow<List<Document>>(emptyList())
    private val _filteredDocuments = MutableStateFlow<List<Document>>(emptyList())
    val documents: StateFlow<List<Document>> = _filteredDocuments.asStateFlow()
    
    private var categoryFilter: Int? = null
    private var policyFilter: Int? = null
    private var searchQuery = ""
    
    fun loadDocuments(customerCode: String) {
        viewModelScope.launch {
            try {
                val response = documentApi.getClientDocuments(customerCode)
                if (response.isSuccessful) {
                    _allDocuments.value = response.body()?.data ?: emptyList()
                    applyFilters()
                }
            } catch (e: Exception) {
                // Handle error
            }
        }
    }
    
    fun filterByCategory(categoryId: Int?) {
        categoryFilter = categoryId
        applyFilters()
    }
    
    fun filterByPolicy(policyId: Int?) {
        policyFilter = policyId
        applyFilters()
    }
    
    fun search(query: String) {
        searchQuery = query
        applyFilters()
    }
    
    private fun applyFilters() {
        var filtered = _allDocuments.value
        
        // Category filter
        categoryFilter?.let { catId ->
            filtered = filtered.filter { it.category?.id == catId }
        }
        
        // Policy filter
        policyFilter?.let { polId ->
            filtered = when (polId) {
                -1 -> filtered.filter { it.policyId == null } // General
                else -> filtered.filter { it.policyId == polId }
            }
        }
        
        // Search filter
        if (searchQuery.isNotEmpty()) {
            val query = searchQuery.lowercase()
            filtered = filtered.filter {
                it.filename.lowercase().contains(query) ||
                it.notes?.lowercase()?.contains(query) == true ||
                it.categoryName?.lowercase()?.contains(query) == true ||
                it.policyNumber?.lowercase()?.contains(query) == true
            }
        }
        
        _filteredDocuments.value = filtered
    }
}
```

### 3. Offline Support

**Save Downloaded Files**:
```kotlin
suspend fun downloadAndCache(document: Document): Result<File> {
    // Check cache first
    val cachedFile = getCachedFile(document)
    if (cachedFile?.exists() == true) {
        return Result.success(cachedFile)
    }
    
    // Download
    val result = downloadDocument(document)
    result.onSuccess { file ->
        // Cache file
        cacheFile(document, file)
    }
    
    return result
}

private fun getCachedFile(document: Document): File? {
    val cacheDir = context.cacheDir
    val cachedFile = File(cacheDir, "documents/${document.id}_${document.storedFilename}")
    return if (cachedFile.exists()) cachedFile else null
}

private fun cacheFile(document: Document, file: File) {
    val cacheDir = File(context.cacheDir, "documents")
    if (!cacheDir.exists()) {
        cacheDir.mkdirs()
    }
    
    val cachedFile = File(cacheDir, "${document.id}_${document.storedFilename}")
    file.copyTo(cachedFile, overwrite = true)
}
```

### 4. Security

**Secure File Storage**:
```kotlin
// Use FileProvider for secure file sharing
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
```

**file_paths.xml**:
```xml
<?xml version="1.0" encoding="utf-8"?>
<paths>
    <external-path name="external_files" path="." />
    <cache-path name="cache" path="." />
    <files-path name="files" path="." />
</paths>
```

### 5. Performance

**Image Loading**:
```kotlin
// Use Glide or Coil for image documents
Glide.with(context)
    .load(imageFile)
    .placeholder(R.drawable.ic_image_placeholder)
    .error(R.drawable.ic_image_error)
    .into(imageView)
```

**Background Processing**:
```kotlin
// Use WorkManager for background uploads
class UploadDocumentWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    
    override suspend fun doWork(): Result {
        val customerCode = inputData.getString("customer_code") ?: return Result.failure()
        val filePath = inputData.getString("file_path") ?: return Result.failure()
        val categoryId = inputData.getInt("category_id", 0)
        
        return try {
            val file = File(filePath)
            uploadDocument(customerCode, file, categoryId)
            Result.success()
        } catch (e: Exception) {
            if (runAttemptCount < 3) {
                Result.retry()
            } else {
                Result.failure()
            }
        }
    }
}
```

---

## Appendix

### Pre-Seeded Categories

#### Client Document Categories (14)

1. **CERTIFICATE** - Insurance certificates (requires policy)
2. **POLICY** - Policy documents (requires policy)
3. **APPLICATION** - Insurance applications
4. **CLAIM** - Claim documents
5. **ENDORSEMENT** - Policy endorsements (requires policy)
6. **INVOICE** - Billing invoices
7. **CORRESPONDENCE** - Letters and emails
8. **ID** - Identification documents
9. **PROOF_OF_INSURANCE** - Proof of insurance (requires policy)
10. **INSPECTION** - Inspection reports
11. **APPRAISAL** - Appraisal documents
12. **RENEWAL** - Renewal documents (requires policy)
13. **CANCELLATION** - Cancellation documents (requires policy)
14. **OTHER** - Miscellaneous documents

#### Business/Tax Categories (5)

15. **RECEIPT** - Business receipts
16. **BUSINESS_EXPENSE** - Business expense documents
17. **TAX_DOCUMENT** - Tax-related documents
18. **BANK_STATEMENT** - Bank statements
19. **FINANCIAL_REPORT** - Financial reports

### Sample API Base URLs

**Development**: `http://localhost:5000/api`  
**Staging**: `https://staging-api.yourdomain.com/api`  
**Production**: `https://api.yourdomain.com/api`

### Testing Checklist

- [ ] Load and display documents list
- [ ] Filter by category
- [ ] Filter by policy
- [ ] Search documents
- [ ] Download document
- [ ] Upload single document
- [ ] Upload multiple documents
- [ ] Edit document metadata
- [ ] Delete document
- [ ] Reassign document to different policy
- [ ] Load document categories
- [ ] Load document templates
- [ ] Generate document from template
- [ ] Handle authentication errors (401)
- [ ] Handle network errors
- [ ] Handle file size validation
- [ ] Handle required field validation
- [ ] Display loading states
- [ ] Display error messages
- [ ] Offline caching

---

**End of Document**

For questions or issues, contact the backend development team or refer to the memory-bank documentation at `/memory-bank/features/document-management-system.md`.
