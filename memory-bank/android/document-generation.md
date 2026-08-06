# Android Document Generation Implementation

## Overview

This document describes the Android app implementation of document generation functionality integrated into the Client Detail screen. The implementation allows users to generate documents from templates directly within the client detail view.

## Architecture

### Components Added

#### 1. API Layer (`data/remote/ApiService.kt`)

Added `TemplateApi` interface with the following endpoints:

- `getTemplates()` - Fetch all templates with optional filters
- `getTemplateById(id)` - Get specific template details
- `generateDocument(templateId, request)` - Generate document from template
- `getGenerationHistory(templateId)` - Get generation history for a template

#### 2. Data Models (`data/model/Models.kt`)

Added 9 new DTOs:

- `DocumentTemplateDTO` - Template metadata
- `FieldMappingsDTO` - Field mapping configuration
- `DatabaseFieldMappingDTO` - Database field mappings
- `CustomFieldDTO` - Custom field definitions
- `CustomFieldsDTO` - List wrapper for custom fields
- `GenerateDocumentRequest` - Request payload for generation
- `GenerateDocumentResponse` - Response from generation
- `GeneratedDocumentDTO` - Generated document details
- `DocumentGenerationLogDTO` - Generation log entry

#### 3. Repository Layer (`data/repository/TemplateRepository.kt`)

Created new repository with methods:

- `getTemplates(category, isActive, search)` - Fetch templates with filters
- `getTemplateById(id)` - Get specific template
- `generateDocument(templateId, clientCode, policyId, customValues)` - Generate document
- `getGenerationHistory(templateId)` - Get generation logs

#### 4. Dependency Injection (`di/RepositoryModule.kt`)

Added `provideTemplateRepository()` provider function to DI module.

#### 5. ViewModel Updates (`presentation/viewmodel/ClientDetailViewModel.kt`)

**State Updates:**

```kotlin
data class ClientDetailState(
    // ... existing fields ...
    val templates: List<DocumentTemplateDTO> = emptyList(),
    val isTemplatesLoading: Boolean = false,
    val isGeneratingDocument: Boolean = false,
    val policies: List<PolicyDTO> = emptyList() // All policies for dropdown
)
```

**New Methods:**

- `loadTemplates()` - Load active templates
- `generateDocument(templateId, clientCode, policyId, customValues)` - Generate document and refresh list

**Constructor Injection:**
Added `TemplateRepository` to constructor parameters.

#### 6. UI Components (`presentation/screens/clientdetail/ClientDetailScreen.kt`)

**DocumentsCard Updates:**

- Added "Generate" button to card header
- Added state for showing/hiding generate dialog
- Integrated `GenerateDocumentBottomSheet` composable

**New GenerateDocumentBottomSheet Composable:**
A modal bottom sheet with:

- Template dropdown (shows only active templates)
- Policy dropdown (optional, shows all client policies)
- Custom fields (dynamic based on selected template)
- Generate button with loading state
- Input validation for required custom fields

## User Flow

1. User navigates to Client Detail screen → Documents tab
2. User clicks "Generate" button in Documents card header
3. Bottom sheet opens with template selection
4. User selects a template from dropdown
5. If template has custom fields, they appear dynamically
6. User optionally selects a policy
7. User fills in required custom fields
8. User clicks "Generate Document" button
9. Document is generated and added to documents list
10. Success message is shown via snackbar
11. Documents list automatically refreshes

## Template Selection Logic

Templates are filtered to show only active templates:

```kotlin
state.templates.filter { it.isActive }
```

## Custom Fields Rendering

Custom fields are rendered dynamically based on the selected template:

```kotlin
template?.customFields?.forEach { field ->
    OutlinedTextField(
        value = customValues[field.name] ?: "",
        onValueChange = { customValues[field.name] = it },
        label = { Text(field.label) },
        placeholder = { Text(field.placeholder ?: "") },
        isError = field.required && customValues[field.name].isNullOrBlank()
    )
}
```

## Validation

Before generating a document, the app validates:

1. Template is selected
2. All required custom fields are filled

```kotlin
val allRequiredFieldsFilled = template?.customFields?.all { field ->
    !field.required || !customValues[field.name].isNullOrBlank()
} ?: true
```

## Error Handling

- Template loading errors are logged and displayed in error state
- Document generation errors are shown via error state
- Network errors are caught and handled by Result wrapper
- All errors are logged via Timber

## Loading States

The implementation tracks multiple loading states:

- `isTemplatesLoading` - Loading templates list
- `isGeneratingDocument` - Generating document
- `isDocumentsLoading` - Loading/refreshing documents list

## Success Feedback

After successful document generation:

1. Success message is set in state
2. Snackbar displays "Document generated successfully"
3. Documents list automatically refreshes
4. Bottom sheet closes
5. Success message is cleared after display

## Material 3 Design

The UI follows Material 3 design guidelines:

- `FilledTonalButton` for Generate button
- `ModalBottomSheet` for dialog
- `ExposedDropdownMenuBox` for dropdowns
- `OutlinedTextField` for input fields
- Proper color schemes and typography
- Consistent spacing and padding

## Dependencies

Required dependencies (already in project):

- Jetpack Compose
- Material 3
- Hilt for DI
- Retrofit for API calls
- Timber for logging
- Kotlin Coroutines

## Testing Checklist

- [ ] Template list loads correctly
- [ ] Only active templates are shown
- [ ] Template dropdown works
- [ ] Policy dropdown works (optional selection)
- [ ] Custom fields appear for templates with custom fields
- [ ] Required field validation works
- [ ] Document generation succeeds
- [ ] Documents list refreshes after generation
- [ ] Success message displays
- [ ] Error messages display properly
- [ ] Loading states work correctly
- [ ] Bottom sheet dismisses after generation

## API Integration

### Generate Document Request

```json
{
  "client_code": "CLIENT001",
  "policy_id": 123,
  "custom_values": {
    "field1": "value1",
    "field2": "value2"
  }
}
```

### Generate Document Response

```json
{
  "success": true,
  "message": "Document generated successfully",
  "document": {
    "id": 456,
    "filename": "generated_doc.docx",
    "file_url": "/documents/generated_doc.docx",
    "file_size": 12345,
    "client_code": "CLIENT001",
    "policy_id": 123
  }
}
```

## File Locations

```
androidapp/
├── app/src/main/java/com/example/insurancemanagement/
│   ├── data/
│   │   ├── model/Models.kt (updated)
│   │   ├── remote/ApiService.kt (updated)
│   │   └── repository/
│   │       └── TemplateRepository.kt (new)
│   ├── di/
│   │   └── RepositoryModule.kt (updated)
│   └── presentation/
│       ├── screens/clientdetail/
│       │   └── ClientDetailScreen.kt (updated)
│       └── viewmodel/
│           └── ClientDetailViewModel.kt (updated)
```

## Future Enhancements

Potential improvements:

1. Add template search/filter in dropdown
2. Add template preview before generation
3. Add generation history view
4. Add template favorites
5. Add custom field validation rules
6. Add field type support (text, number, date, etc.)
7. Add multi-file generation support
8. Add batch document generation
