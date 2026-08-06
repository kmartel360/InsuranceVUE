# Android App — Client Actions Guide

> **Scope**: Phase 3 — Edit Client, Generate Document, Upload Document, Contacts CRUD, Todos CRUD

---

## 1. Screen Map

```
ClientDetailScreen
  ├── FAB / action menu
  │     ├── Edit Client       → EditClientBottomSheet / EditClientScreen
  │     ├── Generate Document → TemplatePickerSheet → GenerateDocumentSheet
  │     ├── Upload Document   → UploadDocumentSheet
  │     └── Add Todo          → AddTodoSheet
  │
  ├── (Long-press activity row) → mark complete
  └── (Top bar overflow menu)
        ├── Manage Contacts   → ContactsScreen
        └── Todos             → TodosScreen (or inline tab)
```

---

## 2. Edit Client

### 2a. API

```
PUT /api/clients/{customer_code}
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "version": 3,            // required for optimistic locking — send current client.version
  "name": "...",           // for commercial clients
  "first_name": "...",     // for personal/farm
  "last_name": "...",
  "first_name_2": "...",   // optional second insured
  "last_name_2": "...",
  "company_name": "...",
  "contact": "...",        // contact person name (commercial)
  "customer_type": "personal" | "commercial" | "farm",
  "phones": [{"type": "primary", "number": "555-1234"}, ...],
  "emails": [{"type": "primary", "email": "a@b.com"}, ...],
  "address": "...",        // legacy single-line address
  "address1": "...",
  "address2": "...",
  "city": "...",
  "province": "AB",
  "postal_code": "T2P 1B2",
  "active": true
}
```

**Responses:**

- `200 OK` — returns updated client object
- `409 Conflict` — version mismatch:
  ```json
  {
    "error": "Version conflict",
    "message": "Client was modified by another user",
    "current_version": 4,
    "provided_version": 3
  }
  ```
- `422 Unprocessable Entity` — validation failure
- `404 Not Found` — client not found

**Rules:**

- All fields are optional (partial update). Only send fields you want to change.
- Always include `version` to enable optimistic locking and avoid overwriting concurrent edits.
- `phones` and `emails` are full-replace arrays — send the entire new list, not a delta.
- Phone `type` values: `primary`, `mobile`, `home`, `work`, `fax`, `other`
- Email `type` values: `primary`, `personal`, `work`, `other`

### 2b. Data Models

```kotlin
// core/model/ClientModels.kt — additions

data class UpdateClientRequest(
    val version: Int,
    val name: String? = null,
    @SerializedName("first_name") val firstName: String? = null,
    @SerializedName("last_name") val lastName: String? = null,
    @SerializedName("first_name_2") val firstName2: String? = null,
    @SerializedName("last_name_2") val lastName2: String? = null,
    @SerializedName("company_name") val companyName: String? = null,
    val contact: String? = null,
    @SerializedName("customer_type") val customerType: String? = null,
    val phones: List<PhoneEntry>? = null,
    val emails: List<EmailEntry>? = null,
    val address: String? = null,
    val address1: String? = null,
    val address2: String? = null,
    val city: String? = null,
    val province: String? = null,
    @SerializedName("postal_code") val postalCode: String? = null,
    val active: Boolean? = null,
)

sealed class EditClientResult {
    data class Success(val client: Client) : EditClientResult()
    data class VersionConflict(val currentVersion: Int, val serverVersion: Int) : EditClientResult()
    data class ValidationError(val details: Map<String, List<String>>) : EditClientResult()
    data class Failure(val message: String) : EditClientResult()
}
```

### 2c. API Service

```kotlin
// core/network/ApiService.kt — addition

@PUT("api/clients/{customerCode}")
suspend fun updateClient(
    @Path("customerCode") customerCode: String,
    @Body body: UpdateClientRequest,
): Response<Client>
```

### 2d. Repository

```kotlin
// feature/clients/ClientRepository.kt — addition

suspend fun updateClient(
    customerCode: String,
    request: UpdateClientRequest,
): EditClientResult {
    return try {
        val resp = api.updateClient(customerCode, request)
        when {
            resp.isSuccessful -> EditClientResult.Success(resp.body()!!)
            resp.code() == 409 -> {
                val json = resp.errorBody()?.string() ?: ""
                val obj = JSONObject(json)
                EditClientResult.VersionConflict(
                    currentVersion = request.version,
                    serverVersion = obj.optInt("current_version", -1),
                )
            }
            resp.code() == 422 -> {
                // Parse Marshmallow error details if needed
                EditClientResult.ValidationError(emptyMap())
            }
            else -> EditClientResult.Failure("HTTP ${resp.code()}")
        }
    } catch (e: Exception) {
        EditClientResult.Failure(e.message ?: "Unknown error")
    }
}
```

### 2e. ViewModel

```kotlin
// feature/clients/EditClientViewModel.kt

data class EditClientUiState(
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val error: String? = null,
    val saved: Boolean = false,
    val versionConflict: Boolean = false,
)

@HiltViewModel
class EditClientViewModel @Inject constructor(
    private val repo: ClientRepository,
    savedState: SavedStateHandle,
) : ViewModel() {

    private val customerCode: String = checkNotNull(savedState["customerCode"])

    private val _state = MutableStateFlow(EditClientUiState())
    val state: StateFlow<EditClientUiState> = _state.asStateFlow()

    fun save(client: Client, updatedFields: UpdateClientRequest) {
        viewModelScope.launch {
            _state.update { it.copy(isSaving = true, error = null) }
            when (val result = repo.updateClient(customerCode, updatedFields.copy(version = client.version))) {
                is EditClientResult.Success -> _state.update { it.copy(isSaving = false, saved = true) }
                is EditClientResult.VersionConflict -> _state.update {
                    it.copy(isSaving = false, versionConflict = true)
                }
                is EditClientResult.ValidationError -> _state.update {
                    it.copy(isSaving = false, error = "Validation failed")
                }
                is EditClientResult.Failure -> _state.update {
                    it.copy(isSaving = false, error = result.message)
                }
            }
        }
    }
}
```

### 2f. Edit Client Screen (BottomSheet or full screen)

```kotlin
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EditClientSheet(
    client: Client,
    onDismiss: () -> Unit,
    onSaved: (Client) -> Unit,
    viewModel: EditClientViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }

    // Pre-fill form state from the existing client
    var customerType by rememberSaveable { mutableStateOf(client.customerType ?: "personal") }
    var firstName by rememberSaveable { mutableStateOf(client.firstName ?: "") }
    var lastName by rememberSaveable { mutableStateOf(client.lastName ?: "") }
    var firstName2 by rememberSaveable { mutableStateOf(client.firstName2 ?: "") }
    var lastName2 by rememberSaveable { mutableStateOf(client.lastName2 ?: "") }
    var companyName by rememberSaveable { mutableStateOf(client.companyName ?: "") }
    var contact by rememberSaveable { mutableStateOf(client.contact ?: "") }
    var address1 by rememberSaveable { mutableStateOf(client.address1 ?: "") }
    var address2 by rememberSaveable { mutableStateOf(client.address2 ?: "") }
    var city by rememberSaveable { mutableStateOf(client.city ?: "") }
    var province by rememberSaveable { mutableStateOf(client.province ?: "") }
    var postalCode by rememberSaveable { mutableStateOf(client.postalCode ?: "") }
    var active by rememberSaveable { mutableStateOf(client.active) }
    // phones and emails — edit inline or via a sub-screen
    var phones by rememberSaveable { mutableStateOf(client.phones.toMutableList()) }
    var emails by rememberSaveable { mutableStateOf(client.emails.toMutableList()) }

    // Observe saved state
    LaunchedEffect(state.saved) {
        if (state.saved) onSaved(client) // caller should reload detail
    }

    // Version conflict dialog
    if (state.versionConflict) {
        AlertDialog(
            onDismissRequest = { onDismiss() },
            title = { Text("Edit Conflict") },
            text = { Text("This client was updated by someone else. Please reload and try again.") },
            confirmButton = { TextButton(onClick = onDismiss) { Text("OK") } },
        )
    }

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .navigationBarsPadding(),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Edit Client", style = MaterialTheme.typography.titleMedium)

            // Customer type selector
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("personal", "commercial", "farm").forEach { type ->
                    FilterChip(
                        selected = customerType == type,
                        onClick = { customerType = type },
                        label = { Text(type.replaceFirstChar { it.uppercase() }) },
                    )
                }
            }

            if (customerType == "commercial") {
                OutlinedTextField(
                    value = companyName, onValueChange = { companyName = it },
                    label = { Text("Company Name") }, modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = contact, onValueChange = { contact = it },
                    label = { Text("Contact Person") }, modifier = Modifier.fillMaxWidth(),
                )
            } else {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = firstName, onValueChange = { firstName = it },
                        label = { Text("First Name") }, modifier = Modifier.weight(1f),
                    )
                    OutlinedTextField(
                        value = lastName, onValueChange = { lastName = it },
                        label = { Text("Last Name") }, modifier = Modifier.weight(1f),
                    )
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = firstName2, onValueChange = { firstName2 = it },
                        label = { Text("First Name 2") }, modifier = Modifier.weight(1f),
                    )
                    OutlinedTextField(
                        value = lastName2, onValueChange = { lastName2 = it },
                        label = { Text("Last Name 2") }, modifier = Modifier.weight(1f),
                    )
                }
            }

            // Address
            OutlinedTextField(
                value = address1, onValueChange = { address1 = it },
                label = { Text("Address Line 1") }, modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = address2, onValueChange = { address2 = it },
                label = { Text("Address Line 2") }, modifier = Modifier.fillMaxWidth(),
            )
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = city, onValueChange = { city = it },
                    label = { Text("City") }, modifier = Modifier.weight(1f),
                )
                OutlinedTextField(
                    value = province, onValueChange = { province = it },
                    label = { Text("Prov") }, modifier = Modifier.width(72.dp),
                )
                OutlinedTextField(
                    value = postalCode, onValueChange = { postalCode = it },
                    label = { Text("Postal") }, modifier = Modifier.width(104.dp),
                )
            }

            // Active toggle
            Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
                Text("Active", style = MaterialTheme.typography.bodyMedium)
                Switch(checked = active, onCheckedChange = { active = it })
            }

            // Action buttons
            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onDismiss, modifier = Modifier.weight(1f)) {
                    Text("Cancel")
                }
                Button(
                    onClick = {
                        viewModel.save(
                            client = client,
                            updatedFields = UpdateClientRequest(
                                version = client.version,
                                customerType = customerType,
                                firstName = firstName.takeIf { it.isNotBlank() },
                                lastName = lastName.takeIf { it.isNotBlank() },
                                firstName2 = firstName2.takeIf { it.isNotBlank() },
                                lastName2 = lastName2.takeIf { it.isNotBlank() },
                                companyName = companyName.takeIf { it.isNotBlank() },
                                contact = contact.takeIf { it.isNotBlank() },
                                address1 = address1.takeIf { it.isNotBlank() },
                                address2 = address2.takeIf { it.isNotBlank() },
                                city = city.takeIf { it.isNotBlank() },
                                province = province.takeIf { it.isNotBlank() },
                                postalCode = postalCode.takeIf { it.isNotBlank() },
                                active = active,
                                phones = phones,
                                emails = emails,
                            )
                        )
                    },
                    enabled = !state.isSaving,
                    modifier = Modifier.weight(1f),
                ) {
                    if (state.isSaving) CircularProgressIndicator(Modifier.size(18.dp))
                    else Text("Save")
                }
            }

            Spacer(Modifier.height(8.dp))
        }
    }
}
```

---

## 3. Generate Document

The generate flow is a three-step process:

```
Step 1: Pick a template     GET /api/document-templates
Step 2: Review / fill form  GET /api/document-templates/{id}
Step 3: Generate            POST /api/document-templates/{id}/generate
Step 4: Download result     GET /api/documents/{id}/download
```

### 3a. Data Models

```kotlin
// core/model/TemplateModels.kt

data class DocumentTemplate(
    val id: Int,
    val name: String,
    val description: String?,
    val category: String?,
    @SerializedName("template_filename") val templateFilename: String?,
    @SerializedName("is_active") val isActive: Boolean,
    @SerializedName("requires_policy") val requiresPolicy: Boolean,
    @SerializedName("show_certificate_holder") val showCertificateHolder: Boolean,
    @SerializedName("show_named_insured") val showNamedInsured: Boolean,
    @SerializedName("field_count") val fieldCount: Int,
    @SerializedName("generation_count") val generationCount: Int,
    @SerializedName("last_generated_at") val lastGeneratedAt: String?,
    @SerializedName("created_at") val createdAt: String?,
)

data class TemplateFieldMapping(
    @SerializedName("variable_name") val variableName: String,
    @SerializedName("source_table") val sourceTable: String?,
    @SerializedName("source_field") val sourceField: String?,
    val label: String?,
)

data class TemplateCustomField(
    val name: String,
    val type: String,    // "text" | "date" | "number" | "boolean"
    val label: String,
    val required: Boolean,
)

data class TemplateDetail(
    val id: Int,
    val name: String,
    val description: String?,
    @SerializedName("requires_policy") val requiresPolicy: Boolean,
    @SerializedName("show_certificate_holder") val showCertificateHolder: Boolean,
    @SerializedName("show_named_insured") val showNamedInsured: Boolean,
    @SerializedName("field_mappings") val fieldMappings: TemplateFieldMappings,
)

data class TemplateFieldMappings(
    @SerializedName("database_fields") val databaseFields: List<TemplateFieldMapping> = emptyList(),
    @SerializedName("custom_fields") val customFields: List<TemplateCustomField> = emptyList(),
    @SerializedName("extracted_variables") val extractedVariables: List<String> = emptyList(),
)

data class TemplatesPage(
    val data: List<DocumentTemplate>,
    val total: Int,
    val page: Int,
    @SerializedName("per_page") val perPage: Int,
    val pages: Int,
)

data class GenerateDocumentRequest(
    @SerializedName("client_code") val clientCode: String,
    @SerializedName("policy_id") val policyId: Int? = null,
    @SerializedName("custom_values") val customValues: Map<String, String> = emptyMap(),
    @SerializedName("certificate_holder") val certificateHolder: Map<String, Any>? = null,
    @SerializedName("named_insured") val namedInsured: Map<String, Any>? = null,
)

data class GenerateDocumentResponse(
    val message: String,
    val document: GeneratedDocumentRef,
)

data class GeneratedDocumentRef(
    val id: Int,
    val filename: String,
    @SerializedName("download_url") val downloadUrl: String,
    @SerializedName("client_customer_code") val clientCustomerCode: String?,
    @SerializedName("policy_id") val policyId: Int?,
    @SerializedName("uploaded_at") val uploadedAt: String?,
)
```

### 3b. API Service

```kotlin
// core/network/ApiService.kt — additions

@GET("api/document-templates")
suspend fun listTemplates(
    @Query("is_active") isActive: Boolean = true,
    @Query("category") category: String? = null,
    @Query("search") search: String? = null,
    @Query("page") page: Int = 1,
    @Query("per_page") perPage: Int = 50,
): Response<TemplatesPage>

@GET("api/document-templates/{id}")
suspend fun getTemplate(
    @Path("id") id: Int,
): Response<TemplateDetail>

@POST("api/document-templates/{id}/generate")
suspend fun generateDocument(
    @Path("id") id: Int,
    @Body body: GenerateDocumentRequest,
): Response<GenerateDocumentResponse>
```

### 3c. Repository

```kotlin
// feature/documents/DocumentRepository.kt

@Singleton
class DocumentRepository @Inject constructor(private val api: ApiService) {

    suspend fun listTemplates(
        search: String? = null,
        category: String? = null,
    ): Result<List<DocumentTemplate>> =
        safeCall { api.listTemplates(isActive = true, search = search, category = category) }
            .map { it.data }

    suspend fun getTemplate(id: Int): Result<TemplateDetail> =
        safeCall { api.getTemplate(id) }

    suspend fun generateDocument(
        templateId: Int,
        clientCode: String,
        policyId: Int? = null,
        customValues: Map<String, String> = emptyMap(),
        certificateHolderId: Int? = null,
        namedInsuredId: Int? = null,
    ): Result<GeneratedDocumentRef> {
        val request = GenerateDocumentRequest(
            clientCode = clientCode,
            policyId = policyId,
            customValues = customValues,
            certificateHolder = certificateHolderId?.let { mapOf("id" to it) },
            namedInsured = namedInsuredId?.let { mapOf("id" to it) },
        )
        return safeCall { api.generateDocument(templateId, request) }.map { it.document }
    }

    private suspend fun <T> safeCall(block: suspend () -> Response<T>): Result<T> = try {
        val resp = block()
        if (resp.isSuccessful) Result.success(resp.body()!!)
        else Result.failure(Exception("HTTP ${resp.code()}"))
    } catch (e: Exception) { Result.failure(e) }
}
```

### 3d. ViewModel

```kotlin
// feature/documents/GenerateDocumentViewModel.kt

data class GenerateDocumentUiState(
    val templates: List<DocumentTemplate> = emptyList(),
    val selectedTemplate: TemplateDetail? = null,
    val isLoadingTemplates: Boolean = false,
    val isLoadingTemplate: Boolean = false,
    val isGenerating: Boolean = false,
    val generatedDoc: GeneratedDocumentRef? = null,
    val error: String? = null,
    // Step: 1 = pick template, 2 = fill form / confirm, 3 = done
    val step: Int = 1,
)

@HiltViewModel
class GenerateDocumentViewModel @Inject constructor(
    private val repo: DocumentRepository,
    savedState: SavedStateHandle,
) : ViewModel() {

    val clientCode: String = checkNotNull(savedState["customerCode"])

    private val _state = MutableStateFlow(GenerateDocumentUiState(isLoadingTemplates = true))
    val state: StateFlow<GenerateDocumentUiState> = _state.asStateFlow()

    init { loadTemplates() }

    fun loadTemplates(search: String? = null) {
        viewModelScope.launch {
            _state.update { it.copy(isLoadingTemplates = true, error = null) }
            repo.listTemplates(search = search).fold(
                onSuccess = { list -> _state.update { it.copy(templates = list, isLoadingTemplates = false) } },
                onFailure = { e -> _state.update { it.copy(isLoadingTemplates = false, error = e.message) } },
            )
        }
    }

    fun selectTemplate(id: Int) {
        viewModelScope.launch {
            _state.update { it.copy(isLoadingTemplate = true, error = null) }
            repo.getTemplate(id).fold(
                onSuccess = { detail -> _state.update { it.copy(selectedTemplate = detail, isLoadingTemplate = false, step = 2) } },
                onFailure = { e -> _state.update { it.copy(isLoadingTemplate = false, error = e.message) } },
            )
        }
    }

    fun generate(
        policyId: Int? = null,
        customValues: Map<String, String> = emptyMap(),
        certificateHolderId: Int? = null,
        namedInsuredId: Int? = null,
    ) {
        val templateId = _state.value.selectedTemplate?.id ?: return
        viewModelScope.launch {
            _state.update { it.copy(isGenerating = true, error = null) }
            repo.generateDocument(
                templateId = templateId,
                clientCode = clientCode,
                policyId = policyId,
                customValues = customValues,
                certificateHolderId = certificateHolderId,
                namedInsuredId = namedInsuredId,
            ).fold(
                onSuccess = { doc -> _state.update { it.copy(isGenerating = false, generatedDoc = doc, step = 3) } },
                onFailure = { e -> _state.update { it.copy(isGenerating = false, error = e.message) } },
            )
        }
    }

    fun reset() { _state.update { GenerateDocumentUiState(isLoadingTemplates = true) }; loadTemplates() }
}
```

### 3e. Generate Document Sheet (3-step UI)

```kotlin
@Composable
fun GenerateDocumentSheet(
    clientCode: String,
    policies: List<Policy>,
    onDismiss: () -> Unit,
    onOpenDocument: (GeneratedDocumentRef) -> Unit,
    viewModel: GenerateDocumentViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        when (state.step) {
            1 -> TemplatePickerStep(
                templates = state.templates,
                isLoading = state.isLoadingTemplates,
                onSearch = viewModel::loadTemplates,
                onSelect = { viewModel.selectTemplate(it.id) },
                onDismiss = onDismiss,
            )
            2 -> GenerateFormStep(
                template = state.selectedTemplate!!,
                policies = policies,
                isGenerating = state.isGenerating,
                error = state.error,
                onBack = { viewModel.reset() },
                onGenerate = { policyId, customValues -> viewModel.generate(policyId, customValues) },
            )
            3 -> GenerateDoneStep(
                doc = state.generatedDoc!!,
                onOpen = { onOpenDocument(state.generatedDoc!!); onDismiss() },
                onDone = onDismiss,
            )
        }
    }
}

@Composable
private fun TemplatePickerStep(
    templates: List<DocumentTemplate>,
    isLoading: Boolean,
    onSearch: (String?) -> Unit,
    onSelect: (DocumentTemplate) -> Unit,
    onDismiss: () -> Unit,
) {
    var query by rememberSaveable { mutableStateOf("") }

    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
        Text("Choose Template", style = MaterialTheme.typography.titleMedium)
        Spacer(Modifier.height(8.dp))
        OutlinedTextField(
            value = query,
            onValueChange = { query = it; onSearch(it.takeIf { it.isNotBlank() }) },
            label = { Text("Search templates") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        Spacer(Modifier.height(8.dp))
        if (isLoading) {
            LinearProgressIndicator(Modifier.fillMaxWidth())
        }
        LazyColumn(Modifier.heightIn(max = 400.dp)) {
            items(templates, key = { it.id }) { template ->
                ListItem(
                    headlineContent = { Text(template.name, fontWeight = FontWeight.SemiBold) },
                    supportingContent = {
                        Column {
                            if (!template.description.isNullOrBlank()) Text(template.description, maxLines = 1)
                            if (!template.category.isNullOrBlank()) Text(template.category,
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    },
                    trailingContent = {
                        if (template.requiresPolicy) {
                            SuggestionChip(onClick = {}, label = { Text("Policy req.", style = MaterialTheme.typography.labelSmall) })
                        }
                    },
                    modifier = Modifier.clickable { onSelect(template) },
                )
                HorizontalDivider()
            }
        }
        Spacer(Modifier.height(8.dp))
        TextButton(onClick = onDismiss, modifier = Modifier.align(Alignment.End)) { Text("Cancel") }
        Spacer(Modifier.height(8.dp))
    }
}

@Composable
private fun GenerateFormStep(
    template: TemplateDetail,
    policies: List<Policy>,
    isGenerating: Boolean,
    error: String?,
    onBack: () -> Unit,
    onGenerate: (policyId: Int?, customValues: Map<String, String>) -> Unit,
) {
    var selectedPolicyId by rememberSaveable { mutableStateOf<Int?>(null) }
    val customValues = remember { mutableStateMapOf<String, String>() }

    Column(
        Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp)
            .navigationBarsPadding(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(template.name, style = MaterialTheme.typography.titleMedium)
        if (!template.description.isNullOrBlank()) {
            Text(template.description, style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }

        // Policy picker (if the template has policy fields or requires_policy)
        if (template.requiresPolicy || template.fieldMappings.databaseFields.any {
                it.sourceTable in listOf("policy", "policy_event")
            }) {
            Text("Policy (optional)", style = MaterialTheme.typography.labelSmall)
            ExposedDropdownMenuBox(
                expanded = false,
                onExpandedChange = {},
            ) {
                // Simple approach: show a dropdown of issued policies
                policies.filter { !it.isQuote() }.forEach { policy ->
                    FilterChip(
                        selected = selectedPolicyId == policy.id,
                        onClick = { selectedPolicyId = if (selectedPolicyId == policy.id) null else policy.id },
                        label = { Text(policy.policyNumber) },
                    )
                }
            }
        }

        // Custom fields from the template
        template.fieldMappings.customFields.forEach { field ->
            OutlinedTextField(
                value = customValues[field.name] ?: "",
                onValueChange = { customValues[field.name] = it },
                label = { Text(field.label + if (field.required) " *" else "") },
                modifier = Modifier.fillMaxWidth(),
            )
        }

        if (!error.isNullOrBlank()) {
            Text(error, color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodySmall)
        }

        Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = onBack, modifier = Modifier.weight(1f)) { Text("Back") }
            Button(
                onClick = { onGenerate(selectedPolicyId, customValues.toMap()) },
                enabled = !isGenerating,
                modifier = Modifier.weight(1f),
            ) {
                if (isGenerating) CircularProgressIndicator(Modifier.size(18.dp))
                else Text("Generate")
            }
        }
        Spacer(Modifier.height(8.dp))
    }
}

@Composable
private fun GenerateDoneStep(
    doc: GeneratedDocumentRef,
    onOpen: () -> Unit,
    onDone: () -> Unit,
) {
    Column(
        Modifier.fillMaxWidth().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Icon(Icons.Default.CheckCircle, null, Modifier.size(64.dp),
            tint = MaterialTheme.colorScheme.primary)
        Text("Document Generated", style = MaterialTheme.typography.titleMedium)
        Text(doc.filename, style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        Button(onClick = onOpen, modifier = Modifier.fillMaxWidth()) {
            Icon(Icons.Default.Download, null)
            Spacer(Modifier.width(8.dp))
            Text("Download / Open")
        }
        TextButton(onClick = onDone) { Text("Done") }
    }
}
```

---

## 4. Upload Document

### 4a. API

```
POST /api/clients/{customer_code}/documents
Authorization: Bearer <access_token>
Content-Type: multipart/form-data

Fields:
  file                    (required) — the file bytes
  document_category_id    (required) — integer, from GET /api/document-categories
  policy_id               (optional) — integer, link to a policy
  notes                   (optional) — string
  activity_status         (optional) — default "closed"
  activity_priority       (optional) — default "low"
  activity_description    (optional) — if provided, creates a linked activity
  activity_follow_up_date (optional) — YYYY-MM-DD
```

**Allowed file types:** `.pdf`, `.docx`, `.doc`, `.xlsx`, `.xls`, `.jpg`, `.jpeg`, `.png`, `.gif`, `.tiff`, `.tif`, `.txt`, `.csv`

**Response `201`:**

```json
{
  "id": 42,
  "filename": "MyFile.pdf",
  "file_path": "...",
  "mime_type": "application/pdf",
  "uploaded_at": "2026-04-20",
  "client_customer_code": "123456",
  "policy_id": null,
  "document_category_id": 3
}
```

### 4b. Data Models

```kotlin
// core/model/DocumentModels.kt — additions

data class DocumentCategoriesResponse(
    val data: List<DocumentCategory>,
)

data class UploadDocumentResult(
    val document: Document?,
    val error: String?,
)
```

### 4c. API Service

```kotlin
// core/network/ApiService.kt — addition

@Multipart
@POST("api/clients/{customerCode}/documents")
suspend fun uploadDocument(
    @Path("customerCode") customerCode: String,
    @Part file: MultipartBody.Part,
    @Part("document_category_id") categoryId: RequestBody,
    @Part("policy_id") policyId: RequestBody? = null,
    @Part("notes") notes: RequestBody? = null,
): Response<Document>
```

### 4d. Repository

```kotlin
// feature/documents/DocumentRepository.kt — additions

suspend fun getDocumentCategories(): Result<List<DocumentCategory>> =
    safeCall { api.getDocumentCategories(activeOnly = true, categoryType = "client_document") }
        .map { it.data }

suspend fun uploadDocument(
    customerCode: String,
    uri: Uri,
    contentResolver: ContentResolver,
    categoryId: Int,
    policyId: Int? = null,
    notes: String? = null,
): Result<Document> {
    val bytes = contentResolver.openInputStream(uri)?.readBytes()
        ?: return Result.failure(Exception("Cannot read file"))
    val mimeType = contentResolver.getType(uri) ?: "application/octet-stream"
    val filename = uri.lastPathSegment ?: "upload"

    val filePart = MultipartBody.Part.createFormData(
        "file", filename,
        bytes.toRequestBody(mimeType.toMediaType()),
    )
    val catPart = categoryId.toString().toRequestBody("text/plain".toMediaType())
    val policyPart = policyId?.toString()?.toRequestBody("text/plain".toMediaType())
    val notesPart = notes?.toRequestBody("text/plain".toMediaType())

    return safeCall { api.uploadDocument(customerCode, filePart, catPart, policyPart, notesPart) }
}
```

### 4e. ViewModel

```kotlin
// feature/documents/UploadDocumentViewModel.kt

data class UploadDocumentUiState(
    val categories: List<DocumentCategory> = emptyList(),
    val isLoadingCategories: Boolean = false,
    val isUploading: Boolean = false,
    val uploaded: Boolean = false,
    val error: String? = null,
)

@HiltViewModel
class UploadDocumentViewModel @Inject constructor(
    private val repo: DocumentRepository,
    savedState: SavedStateHandle,
) : ViewModel() {

    val customerCode: String = checkNotNull(savedState["customerCode"])
    private val _state = MutableStateFlow(UploadDocumentUiState(isLoadingCategories = true))
    val state: StateFlow<UploadDocumentUiState> = _state.asStateFlow()

    init { loadCategories() }

    private fun loadCategories() {
        viewModelScope.launch {
            repo.getDocumentCategories().fold(
                onSuccess = { cats -> _state.update { it.copy(categories = cats, isLoadingCategories = false) } },
                onFailure = { e -> _state.update { it.copy(isLoadingCategories = false, error = e.message) } },
            )
        }
    }

    fun upload(
        uri: Uri,
        contentResolver: ContentResolver,
        categoryId: Int,
        policyId: Int? = null,
        notes: String? = null,
    ) {
        viewModelScope.launch {
            _state.update { it.copy(isUploading = true, error = null) }
            repo.uploadDocument(customerCode, uri, contentResolver, categoryId, policyId, notes).fold(
                onSuccess = { _state.update { it.copy(isUploading = false, uploaded = true) } },
                onFailure = { e -> _state.update { it.copy(isUploading = false, error = e.message) } },
            )
        }
    }
}
```

### 4f. Upload Document Sheet

```kotlin
@Composable
fun UploadDocumentSheet(
    policies: List<Policy>,
    onDismiss: () -> Unit,
    onUploaded: () -> Unit,
    viewModel: UploadDocumentViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current

    var selectedUri by remember { mutableStateOf<Uri?>(null) }
    var selectedFilename by remember { mutableStateOf("") }
    var selectedCategoryId by remember { mutableStateOf<Int?>(null) }
    var selectedPolicyId by remember { mutableStateOf<Int?>(null) }
    var notes by rememberSaveable { mutableStateOf("") }

    // File picker
    val filePicker = rememberLauncherForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri ->
        uri?.let {
            selectedUri = it
            selectedFilename = it.lastPathSegment ?: "file"
        }
    }

    LaunchedEffect(state.uploaded) {
        if (state.uploaded) onUploaded()
    }

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .navigationBarsPadding(),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Upload Document", style = MaterialTheme.typography.titleMedium)

            // File picker button
            OutlinedButton(
                onClick = { filePicker.launch("*/*") },
                modifier = Modifier.fillMaxWidth(),
            ) {
                Icon(Icons.Default.AttachFile, null)
                Spacer(Modifier.width(8.dp))
                Text(if (selectedFilename.isNotBlank()) selectedFilename else "Choose File")
            }

            // Category selector
            if (state.isLoadingCategories) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
            } else {
                var catExpanded by remember { mutableStateOf(false) }
                val selectedCatName = state.categories.find { it.id == selectedCategoryId }?.name ?: "Select Category"
                ExposedDropdownMenuBox(expanded = catExpanded, onExpandedChange = { catExpanded = it }) {
                    OutlinedTextField(
                        value = selectedCatName,
                        onValueChange = {},
                        readOnly = true,
                        label = { Text("Category *") },
                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(catExpanded) },
                        modifier = Modifier.fillMaxWidth().menuAnchor(),
                    )
                    ExposedDropdownMenu(expanded = catExpanded, onDismissRequest = { catExpanded = false }) {
                        state.categories.forEach { cat ->
                            DropdownMenuItem(
                                text = { Text(cat.name) },
                                onClick = { selectedCategoryId = cat.id; catExpanded = false },
                            )
                        }
                    }
                }
            }

            // Optional policy linkage
            if (policies.isNotEmpty()) {
                var policyExpanded by remember { mutableStateOf(false) }
                val selectedPolicyNum = policies.find { it.id == selectedPolicyId }?.policyNumber ?: "None"
                ExposedDropdownMenuBox(expanded = policyExpanded, onExpandedChange = { policyExpanded = it }) {
                    OutlinedTextField(
                        value = selectedPolicyNum,
                        onValueChange = {},
                        readOnly = true,
                        label = { Text("Link to Policy (optional)") },
                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(policyExpanded) },
                        modifier = Modifier.fillMaxWidth().menuAnchor(),
                    )
                    ExposedDropdownMenu(expanded = policyExpanded, onDismissRequest = { policyExpanded = false }) {
                        DropdownMenuItem(text = { Text("None") }, onClick = { selectedPolicyId = null; policyExpanded = false })
                        policies.filter { !it.isQuote() }.forEach { policy ->
                            DropdownMenuItem(
                                text = { Text(policy.policyNumber) },
                                onClick = { selectedPolicyId = policy.id; policyExpanded = false },
                            )
                        }
                    }
                }
            }

            // Notes
            OutlinedTextField(
                value = notes, onValueChange = { notes = it },
                label = { Text("Notes (optional)") },
                modifier = Modifier.fillMaxWidth(),
                minLines = 2,
            )

            if (!state.error.isNullOrBlank()) {
                Text(state.error!!, color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall)
            }

            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onDismiss, modifier = Modifier.weight(1f)) { Text("Cancel") }
                Button(
                    onClick = {
                        val uri = selectedUri ?: return@Button
                        val catId = selectedCategoryId ?: return@Button
                        viewModel.upload(
                            uri = uri,
                            contentResolver = context.contentResolver,
                            categoryId = catId,
                            policyId = selectedPolicyId,
                            notes = notes.takeIf { it.isNotBlank() },
                        )
                    },
                    enabled = selectedUri != null && selectedCategoryId != null && !state.isUploading,
                    modifier = Modifier.weight(1f),
                ) {
                    if (state.isUploading) CircularProgressIndicator(Modifier.size(18.dp))
                    else Text("Upload")
                }
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}
```

---

## 5. Contacts (Separate Model — Full CRUD)

> **Important**: Contacts in this system are a **separate model** (`/api/contacts`) independent of the client. They are used as **certificate holders** and **named insureds** on generated documents. They are NOT the client's phones/emails — those are managed via `PUT /api/clients/{code}` (Section 2).

### 5a. Contact Model (DB)

```
Table: contacts
  id          INTEGER PK autoincrement
  name        VARCHAR(256) NOT NULL
  address1    VARCHAR(512)
  address2    VARCHAR(512)
  city        VARCHAR(128)
  province    VARCHAR(64)
  postal_code VARCHAR(32)
  created_at  DATE
```

### 5b. API Endpoints

| Method | Endpoint             | Description                                           |
| ------ | -------------------- | ----------------------------------------------------- |
| GET    | `/api/contacts`      | Paginated list, supports `search`, `page`, `per_page` |
| GET    | `/api/contacts/{id}` | Single contact                                        |
| POST   | `/api/contacts`      | Create                                                |
| PUT    | `/api/contacts/{id}` | Update (partial)                                      |
| DELETE | `/api/contacts/{id}` | Delete                                                |

**GET /api/contacts params:**

- `search` — name search (partial match)
- `page` — default 1
- `per_page` — default 50, max 100

**POST / PUT body:**

```json
{
  "name": "John Smith",
  "address1": "123 Main St",
  "address2": "",
  "city": "Calgary",
  "province": "AB",
  "postal_code": "T2P 1B2"
}
```

**Response shape (GET /contacts):**

```json
{
  "data": [...],
  "pagination": {
    "page": 1,
    "per_page": 50,
    "total": 12,
    "pages": 1
  }
}
```

### 5c. Data Models

```kotlin
// core/model/ContactModels.kt

data class Contact(
    val id: Int,
    val name: String,
    val address1: String?,
    val address2: String?,
    val city: String?,
    val province: String?,
    @SerializedName("postal_code") val postalCode: String?,
    @SerializedName("created_at") val createdAt: String?,
)

data class ContactsResponse(
    val data: List<Contact>,
    val pagination: ContactsPagination,
)

data class ContactsPagination(
    val page: Int,
    @SerializedName("per_page") val perPage: Int,
    val total: Int,
    val pages: Int,
)

data class CreateContactRequest(
    val name: String,
    val address1: String? = null,
    val address2: String? = null,
    val city: String? = null,
    val province: String? = null,
    @SerializedName("postal_code") val postalCode: String? = null,
)

typealias UpdateContactRequest = CreateContactRequest
```

### 5d. API Service

```kotlin
// core/network/ApiService.kt — additions

@GET("api/contacts")
suspend fun getContacts(
    @Query("search") search: String? = null,
    @Query("page") page: Int = 1,
    @Query("per_page") perPage: Int = 50,
): Response<ContactsResponse>

@GET("api/contacts/{id}")
suspend fun getContact(@Path("id") id: Int): Response<Contact>

@POST("api/contacts")
suspend fun createContact(@Body body: CreateContactRequest): Response<Contact>

@PUT("api/contacts/{id}")
suspend fun updateContact(
    @Path("id") id: Int,
    @Body body: UpdateContactRequest,
): Response<Contact>

@DELETE("api/contacts/{id}")
suspend fun deleteContact(@Path("id") id: Int): Response<Unit>
```

### 5e. Repository

```kotlin
// feature/contacts/ContactRepository.kt

@Singleton
class ContactRepository @Inject constructor(private val api: ApiService) {

    suspend fun getContacts(search: String? = null, page: Int = 1): Result<ContactsResponse> =
        safeCall { api.getContacts(search = search, page = page) }

    suspend fun createContact(request: CreateContactRequest): Result<Contact> =
        safeCall { api.createContact(request) }

    suspend fun updateContact(id: Int, request: UpdateContactRequest): Result<Contact> =
        safeCall { api.updateContact(id, request) }

    suspend fun deleteContact(id: Int): Result<Unit> =
        safeCall { api.deleteContact(id) }

    private suspend fun <T> safeCall(block: suspend () -> Response<T>): Result<T> = try {
        val resp = block()
        if (resp.isSuccessful) Result.success(resp.body()!!)
        else Result.failure(Exception("HTTP ${resp.code()}"))
    } catch (e: Exception) { Result.failure(e) }
}
```

### 5f. ViewModel

```kotlin
// feature/contacts/ContactsViewModel.kt

data class ContactsUiState(
    val contacts: List<Contact> = emptyList(),
    val searchQuery: String = "",
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val error: String? = null,
    val editingContact: Contact? = null,   // null = creating new
    val showForm: Boolean = false,
    val page: Int = 1,
    val hasMore: Boolean = true,
)

@HiltViewModel
class ContactsViewModel @Inject constructor(
    private val repo: ContactRepository,
) : ViewModel() {

    private val _state = MutableStateFlow(ContactsUiState(isLoading = true))
    val state: StateFlow<ContactsUiState> = _state.asStateFlow()

    init { load() }

    fun load(reset: Boolean = false) {
        val page = if (reset) 1 else _state.value.page
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            repo.getContacts(search = _state.value.searchQuery.takeIf { it.isNotBlank() }, page = page).fold(
                onSuccess = { resp ->
                    val newList = if (reset || page == 1) resp.data
                    else _state.value.contacts + resp.data
                    _state.update {
                        it.copy(
                            contacts = newList,
                            isLoading = false,
                            page = resp.pagination.page,
                            hasMore = resp.pagination.page < resp.pagination.pages,
                        )
                    }
                },
                onFailure = { e -> _state.update { it.copy(isLoading = false, error = e.message) } },
            )
        }
    }

    fun search(query: String) {
        _state.update { it.copy(searchQuery = query) }
        load(reset = true)
    }

    fun startCreate() { _state.update { it.copy(editingContact = null, showForm = true) } }
    fun startEdit(contact: Contact) { _state.update { it.copy(editingContact = contact, showForm = true) } }
    fun dismissForm() { _state.update { it.copy(showForm = false, editingContact = null) } }

    fun save(name: String, address1: String?, address2: String?, city: String?, province: String?, postalCode: String?) {
        val request = CreateContactRequest(name, address1, address2, city, province, postalCode)
        viewModelScope.launch {
            _state.update { it.copy(isSaving = true, error = null) }
            val editing = _state.value.editingContact
            val result = if (editing == null) repo.createContact(request)
                         else repo.updateContact(editing.id, request)
            result.fold(
                onSuccess = { contact ->
                    val updated = if (editing == null) {
                        listOf(contact) + _state.value.contacts
                    } else {
                        _state.value.contacts.map { if (it.id == contact.id) contact else it }
                    }
                    _state.update { it.copy(isSaving = false, contacts = updated, showForm = false, editingContact = null) }
                },
                onFailure = { e -> _state.update { it.copy(isSaving = false, error = e.message) } },
            )
        }
    }

    fun delete(contact: Contact) {
        viewModelScope.launch {
            repo.deleteContact(contact.id).onSuccess {
                _state.update { it.copy(contacts = it.contacts.filter { c -> c.id != contact.id }) }
            }.onFailure { e ->
                _state.update { it.copy(error = e.message) }
            }
        }
    }
}
```

### 5g. Contacts Screen

```kotlin
@Composable
fun ContactsScreen(
    onBack: () -> Unit,
    viewModel: ContactsViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val confirmDeleteState = remember { mutableStateOf<Contact?>(null) }

    // Confirm delete dialog
    confirmDeleteState.value?.let { contact ->
        AlertDialog(
            onDismissRequest = { confirmDeleteState.value = null },
            title = { Text("Delete Contact") },
            text = { Text("Delete '${contact.name}'? This cannot be undone.") },
            confirmButton = {
                TextButton(onClick = { viewModel.delete(contact); confirmDeleteState.value = null }) {
                    Text("Delete", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmDeleteState.value = null }) { Text("Cancel") }
            },
        )
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Contacts") },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, null) } },
            )
        },
        floatingActionButton = {
            FloatingActionButton(onClick = viewModel::startCreate) {
                Icon(Icons.Default.Add, "Add Contact")
            }
        }
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            OutlinedTextField(
                value = state.searchQuery,
                onValueChange = viewModel::search,
                placeholder = { Text("Search contacts...") },
                leadingIcon = { Icon(Icons.Default.Search, null) },
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                singleLine = true,
            )

            if (state.isLoading && state.contacts.isEmpty()) {
                Box(Modifier.fillMaxSize(), Alignment.Center) { CircularProgressIndicator() }
            } else {
                LazyColumn(Modifier.fillMaxSize()) {
                    items(state.contacts, key = { it.id }) { contact ->
                        ContactRow(
                            contact = contact,
                            onEdit = { viewModel.startEdit(contact) },
                            onDelete = { confirmDeleteState.value = contact },
                        )
                        HorizontalDivider()
                    }
                    if (state.hasMore) {
                        item {
                            LaunchedEffect(Unit) { viewModel.load() }
                            LinearProgressIndicator(Modifier.fillMaxWidth())
                        }
                    }
                }
            }
        }
    }

    // Contact form sheet
    if (state.showForm) {
        ContactFormSheet(
            contact = state.editingContact,
            isSaving = state.isSaving,
            error = state.error,
            onDismiss = viewModel::dismissForm,
            onSave = { name, address1, address2, city, province, postalCode ->
                viewModel.save(name, address1, address2, city, province, postalCode)
            },
        )
    }
}

@Composable
private fun ContactRow(
    contact: Contact,
    onEdit: () -> Unit,
    onDelete: () -> Unit,
) {
    ListItem(
        headlineContent = { Text(contact.name, fontWeight = FontWeight.SemiBold) },
        supportingContent = {
            val parts = listOfNotNull(
                contact.address1,
                listOfNotNull(contact.city, contact.province).joinToString(", ").takeIf { it.isNotBlank() },
                contact.postalCode,
            )
            if (parts.isNotEmpty()) Text(parts.joinToString(" · "),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        },
        trailingContent = {
            Row {
                IconButton(onClick = onEdit) { Icon(Icons.Default.Edit, "Edit") }
                IconButton(onClick = onDelete) { Icon(Icons.Default.Delete, "Delete",
                    tint = MaterialTheme.colorScheme.error) }
            }
        },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ContactFormSheet(
    contact: Contact?,
    isSaving: Boolean,
    error: String?,
    onDismiss: () -> Unit,
    onSave: (String, String?, String?, String?, String?, String?) -> Unit,
) {
    var name by rememberSaveable { mutableStateOf(contact?.name ?: "") }
    var address1 by rememberSaveable { mutableStateOf(contact?.address1 ?: "") }
    var address2 by rememberSaveable { mutableStateOf(contact?.address2 ?: "") }
    var city by rememberSaveable { mutableStateOf(contact?.city ?: "") }
    var province by rememberSaveable { mutableStateOf(contact?.province ?: "") }
    var postalCode by rememberSaveable { mutableStateOf(contact?.postalCode ?: "") }

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .navigationBarsPadding(),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                if (contact == null) "New Contact" else "Edit Contact",
                style = MaterialTheme.typography.titleMedium,
            )

            OutlinedTextField(
                value = name, onValueChange = { name = it },
                label = { Text("Name *") }, modifier = Modifier.fillMaxWidth(),
                isError = name.isBlank(),
            )
            OutlinedTextField(
                value = address1, onValueChange = { address1 = it },
                label = { Text("Address Line 1") }, modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = address2, onValueChange = { address2 = it },
                label = { Text("Address Line 2") }, modifier = Modifier.fillMaxWidth(),
            )
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = city, onValueChange = { city = it },
                    label = { Text("City") }, modifier = Modifier.weight(1f),
                )
                OutlinedTextField(
                    value = province, onValueChange = { province = it },
                    label = { Text("Prov") }, modifier = Modifier.width(72.dp),
                )
                OutlinedTextField(
                    value = postalCode, onValueChange = { postalCode = it },
                    label = { Text("Postal") }, modifier = Modifier.width(104.dp),
                )
            }

            if (!error.isNullOrBlank()) {
                Text(error, color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall)
            }

            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onDismiss, modifier = Modifier.weight(1f)) { Text("Cancel") }
                Button(
                    onClick = {
                        if (name.isNotBlank()) {
                            onSave(
                                name,
                                address1.takeIf { it.isNotBlank() },
                                address2.takeIf { it.isNotBlank() },
                                city.takeIf { it.isNotBlank() },
                                province.takeIf { it.isNotBlank() },
                                postalCode.takeIf { it.isNotBlank() },
                            )
                        }
                    },
                    enabled = name.isNotBlank() && !isSaving,
                    modifier = Modifier.weight(1f),
                ) {
                    if (isSaving) CircularProgressIndicator(Modifier.size(18.dp))
                    else Text("Save")
                }
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}
```

---

## 6. Todos (Client Todos — Full CRUD)

> Todos are client-scoped tasks with follow-up dates and priority levels. They appear under `GET /api/clients/{code}/todos` (list) and are managed via the generic `/api/todos` endpoints.

### 6a. API Endpoints

| Method | Endpoint                    | Description                                                                                             |
| ------ | --------------------------- | ------------------------------------------------------------------------------------------------------- |
| GET    | `/api/clients/{code}/todos` | All todos for a client (ordered by follow_up_date asc, created_at desc)                                 |
| GET    | `/api/todos`                | All todos, filterable: `filter[client_customer_code_eq]`, `filter[completed_eq]`, `filter[priority_eq]` |
| GET    | `/api/todos/{id}`           | Single todo                                                                                             |
| POST   | `/api/todos`                | Create                                                                                                  |
| PUT    | `/api/todos/{id}`           | Update (partial)                                                                                        |
| DELETE | `/api/todos/{id}`           | Delete                                                                                                  |

**POST / PUT body fields:**

| Field                  | Type    | Required  | Notes                                                                                   |
| ---------------------- | ------- | --------- | --------------------------------------------------------------------------------------- |
| `note`                 | string  | Yes       | Title/summary, max 500                                                                  |
| `description`          | string  | No        | Extended notes, max 2000                                                                |
| `follow_up_date`       | date    | No        | `YYYY-MM-DD`                                                                            |
| `completed`            | boolean | No        | Default false                                                                           |
| `completed_at`         | date    | No        | Auto-set server-side when toggling (set manually if needed)                             |
| `completed_by`         | string  | No        | Username                                                                                |
| `priority`             | string  | No        | `low` \| `medium` \| `high` — default `medium`                                          |
| `category`             | string  | No        | `general` \| `new_business` \| `renewals` \| `claims` \| `policy_change` \| `follow_up` |
| `client_customer_code` | string  | No (POST) | Link to client                                                                          |

**Computed `status` in response (read-only):**

- `active` — incomplete, follow_up_date in future or null
- `overdue` — incomplete, follow_up_date < today
- `completed` — completed == true

### 6b. Data Models

```kotlin
// core/model/TodoModels.kt

data class TodoItem(
    val id: Int,
    val note: String,
    val description: String?,
    @SerializedName("follow_up_date") val followUpDate: String?,
    val completed: Boolean,
    @SerializedName("completed_at") val completedAt: String?,
    @SerializedName("completed_by") val completedBy: String?,
    val priority: String,     // "low" | "medium" | "high"
    val category: String,     // "general" | "new_business" | "renewals" | "claims" | "policy_change" | "follow_up"
    @SerializedName("client_customer_code") val clientCustomerCode: String?,
    val status: String,       // "active" | "overdue" | "completed" (computed by server)
    @SerializedName("created_at") val createdAt: String?,
    @SerializedName("updated_at") val updatedAt: String?,
)

data class CreateTodoRequest(
    val note: String,
    val description: String? = null,
    @SerializedName("follow_up_date") val followUpDate: String? = null,
    val priority: String = "medium",
    val category: String = "general",
    @SerializedName("client_customer_code") val clientCustomerCode: String? = null,
)

data class UpdateTodoRequest(
    val note: String? = null,
    val description: String? = null,
    @SerializedName("follow_up_date") val followUpDate: String? = null,
    val completed: Boolean? = null,
    @SerializedName("completed_at") val completedAt: String? = null,
    @SerializedName("completed_by") val completedBy: String? = null,
    val priority: String? = null,
    val category: String? = null,
)
```

### 6c. API Service

```kotlin
@GET("api/clients/{customerCode}/todos")
suspend fun getClientTodos(
    @Path("customerCode") customerCode: String,
): Response<List<TodoItem>>

@POST("api/todos")
suspend fun createTodo(@Body body: CreateTodoRequest): Response<TodoItem>

@PUT("api/todos/{id}")
suspend fun updateTodo(
    @Path("id") id: Int,
    @Body body: UpdateTodoRequest,
): Response<TodoItem>

@DELETE("api/todos/{id}")
suspend fun deleteTodo(@Path("id") id: Int): Response<Unit>
```

### 6d. Repository

```kotlin
// feature/todos/TodoRepository.kt

@Singleton
class TodoRepository @Inject constructor(private val api: ApiService) {

    suspend fun getClientTodos(customerCode: String): Result<List<TodoItem>> =
        safeCall { api.getClientTodos(customerCode) }

    suspend fun createTodo(request: CreateTodoRequest): Result<TodoItem> =
        safeCall { api.createTodo(request) }

    suspend fun updateTodo(id: Int, request: UpdateTodoRequest): Result<TodoItem> =
        safeCall { api.updateTodo(id, request) }

    suspend fun completeTodo(id: Int, completedBy: String? = null): Result<TodoItem> =
        safeCall { api.updateTodo(id, UpdateTodoRequest(completed = true, completedBy = completedBy)) }

    suspend fun reopenTodo(id: Int): Result<TodoItem> =
        safeCall { api.updateTodo(id, UpdateTodoRequest(completed = false)) }

    suspend fun deleteTodo(id: Int): Result<Unit> =
        safeCall { api.deleteTodo(id) }

    private suspend fun <T> safeCall(block: suspend () -> Response<T>): Result<T> = try {
        val resp = block()
        if (resp.isSuccessful) Result.success(resp.body()!!)
        else Result.failure(Exception("HTTP ${resp.code()}"))
    } catch (e: Exception) { Result.failure(e) }
}
```

---

## 7. API Reference Summary

| Feature             | Method | Endpoint                                | Notes                                                           |
| ------------------- | ------ | --------------------------------------- | --------------------------------------------------------------- |
| Update client       | PUT    | `/api/clients/{code}`                   | Send `version` for optimistic locking; 409 on conflict          |
| List templates      | GET    | `/api/document-templates`               | `is_active=true`, `search`, `category`                          |
| Template detail     | GET    | `/api/document-templates/{id}`          | Includes field_mappings and custom_fields                       |
| Generate document   | POST   | `/api/document-templates/{id}/generate` | Returns `document.id` + `download_url`                          |
| Download document   | GET    | `/api/documents/{id}/download`          | Use `@Streaming` in Retrofit                                    |
| Document categories | GET    | `/api/document-categories`              | `active_only=true`, `category_type=client_document`             |
| Upload document     | POST   | `/api/clients/{code}/documents`         | Multipart: `file`, `document_category_id`, `policy_id`, `notes` |
| List contacts       | GET    | `/api/contacts`                         | `search`, `page`, `per_page` (max 100)                          |
| Get contact         | GET    | `/api/contacts/{id}`                    | —                                                               |
| Create contact      | POST   | `/api/contacts`                         | Body: `name` (required), address fields                         |
| Update contact      | PUT    | `/api/contacts/{id}`                    | Partial update                                                  |
| Delete contact      | DELETE | `/api/contacts/{id}`                    | Returns 204                                                     |
| Client todos        | GET    | `/api/clients/{code}/todos`             | Ordered follow_up_date asc                                      |
| All todos           | GET    | `/api/todos`                            | `filter[client_customer_code_eq]`, `filter[completed_eq]`       |
| Create todo         | POST   | `/api/todos`                            | `note`, `priority`, `follow_up_date`, `client_customer_code`    |
| Update todo         | PUT    | `/api/todos/{id}`                       | Partial; set `completed=true` to close                          |
| Delete todo         | DELETE | `/api/todos/{id}`                       | Returns 204                                                     |

---

## 8. Notes & Caveats

- **Contacts vs. client phones/emails**: Contacts (`/api/contacts`) are standalone address book records used as certificate holders and named insureds in document generation. They have no FK to `Client`. To edit a client's phones or emails, use `PUT /api/clients/{code}` with updated `phones[]` / `emails[]` arrays.

- **Template blueprint prefix**: The template endpoints live under a separate Flask blueprint (`template_bp`) with prefix `/api`, so the full URL is `/api/document-templates/...` — same base URL as other API calls.

- **Generate document requires `client_code`**: The `client_code` field in the generate request is the key that ties the generated `.docx` to the client. It is stored in the `Document` record. Always pass it.

- **certificate_holder / named_insured in generate**: Pass `{"id": <contact_id>}` for these fields. The backend resolves the full contact address from the DB using the ID.

- **Optimistic locking on edit client**: Always read the current `client.version` from the last-fetched detail and include it in the PUT body. On 409, surface a dialog asking the user to reload and retry.

- **Todo `status` is computed server-side**: Do not try to write `status` — it is `dump_only` in the schema and derived from `completed` + `follow_up_date`. On the client, use the returned `status` field to color-code rows.

- **Todo priority vs. activity priority**: Todos use `low | medium | high` (no `urgent`). Activities use `low | medium | high | urgent`.

- **File upload MIME type**: Android's `ContentResolver.getType(uri)` can return `null` for some file pickers. Fall back to detecting from the filename extension if null.

- **Phone/email type values for edit client**:
  - Phone types: `primary`, `mobile`, `home`, `work`, `fax`, `other`
  - Email types: `primary`, `personal`, `work`, `other`
