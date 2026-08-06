# Android App — Client Search, Client Detail & Policy Guide

> **Agent**: Claude Sonnet 4.6 in GitHub Copilot Chat  
> **Scope**: Phase 2 — Client Search, Client Detail screen (Contact Info, Address, Financial, Policies + Transactions, Quotes, Activities, Documents)

---

## 1. Screen Map

```
ClientsListScreen  ──(tap)──▶  ClientDetailScreen
     │                               │
     │  (search bar)                 ├── Tab: Policies   (expandable → transactions)
     │  GET /api/clients/search      ├── Tab: Quotes
     │  GET /api/clients             ├── Tab: Activities
                                     ├── Tab: Documents
                                     └── Header cards: Contact / Address / Financial
```

---

## 2. Data Models (Kotlin)

### `core/model/ClientModels.kt`

```kotlin
data class PhoneEntry(
    val type: String,    // "primary" | "mobile" | "home" | "work"
    val number: String,
)

data class EmailEntry(
    val type: String,    // "primary" | "personal" | "work"
    val email: String,
)

data class Client(
    @SerializedName("customer_code") val customerCode: String,
    @SerializedName("customer_type") val customerType: String?,   // "personal" | "commercial" | "farm"
    val name: String,
    @SerializedName("first_name") val firstName: String?,
    @SerializedName("last_name") val lastName: String?,
    @SerializedName("first_name_2") val firstName2: String?,
    @SerializedName("last_name_2") val lastName2: String?,
    @SerializedName("company_name") val companyName: String?,
    val contact: String?,
    /** Legacy single phone — may be null if phones[] is populated */
    val phone: String?,
    /** Legacy single email — may be null if emails[] is populated */
    val email: String?,
    /** Preferred: structured phone list */
    val phones: List<PhoneEntry> = emptyList(),
    /** Preferred: structured email list */
    val emails: List<EmailEntry> = emptyList(),
    val address: String?,
    val address1: String?,
    val address2: String?,
    val city: String?,
    val province: String?,
    @SerializedName("postal_code") val postalCode: String?,
    val active: Boolean,
    @SerializedName("created_at") val createdAt: String?,
    @SerializedName("updated_at") val updatedAt: String?,
    val version: Int,
    @SerializedName("total_premium") val totalPremium: Double?,
    @SerializedName("total_premium_formatted") val totalPremiumFormatted: String?,
    @SerializedName("total_commission") val totalCommission: Double?,
    @SerializedName("total_commission_formatted") val totalCommissionFormatted: String?,
    val policies: List<Policy>?,
)

// Lightweight result returned by search endpoint
data class ClientSearchResult(
    @SerializedName("customer_code") val customerCode: String,
    val name: String,
    val phone: String?,
    val city: String?,
    val province: String?,
    @SerializedName("matching_policy") val matchingPolicy: String?,
)

data class ClientsPage(
    val data: List<ClientListItem>?,
    val clients: List<ClientListItem>?,   // fallback key
    val total: Int,
    val page: Int,
    @SerializedName("per_page") val perPage: Int,
    val pages: Int,
) {
    fun items(): List<ClientListItem> = data ?: clients ?: emptyList()
}

data class ClientListItem(
    @SerializedName("customer_code") val customerCode: String,
    @SerializedName("customer_type") val customerType: String?,
    val name: String,
    @SerializedName("first_name") val firstName: String?,
    @SerializedName("last_name") val lastName: String?,
    @SerializedName("company_name") val companyName: String?,
    val phone: String?,
    val email: String?,
    val city: String?,
    val province: String?,
    val active: Boolean,
)
```

### `core/model/PolicyModels.kt`

```kotlin
data class PolicyEvent(
    val id: Int,
    @SerializedName("policy_id") val policyId: Int,
    @SerializedName("policy_number") val policyNumber: String?,
    @SerializedName("transaction_type") val transactionType: String?,
    // NBS=New Business, RWL=Renewal, PCH=Policy Change, XLC=Cancellation,
    // REI=Reinstatement, NRW=Non-Renewal, LAP=Lapse
    @SerializedName("transaction_category") val transactionCategory: String?,
    @SerializedName("start_date") val startDate: String?,
    @SerializedName("expiry_date") val expiryDate: String?,
    @SerializedName("transaction_date") val transactionDate: String?,
    val premium: String?,
    @SerializedName("commission_rate") val commissionRate: String?,
    @SerializedName("actual_commission") val actualCommission: String?,
    @SerializedName("statement_month") val statementMonth: String?,
    val notes: String?,
    @SerializedName("created_at") val createdAt: String?,
    @SerializedName("updated_at") val updatedAt: String?,
)

data class Policy(
    val id: Int,
    @SerializedName("policy_number") val policyNumber: String,
    @SerializedName("client_customer_code") val clientCustomerCode: String,
    @SerializedName("line_of_business") val lineOfBusiness: String?,
    @SerializedName("line_of_business_id") val lineOfBusinessId: Int?,
    @SerializedName("insurance_company") val insuranceCompany: String?,
    @SerializedName("insurance_company_id") val insuranceCompanyId: Int?,
    @SerializedName("lob_coverage_type") val lobCoverageType: String?,
    // "NBS" (new business) or "RWL" (renewal)
    @SerializedName("term_type") val termType: String?,
    @SerializedName("is_renewal") val isRenewal: Boolean,
    @SerializedName("start_date") val startDate: String?,
    @SerializedName("expiry_date") val expiryDate: String?,
    @SerializedName("issued_at") val issuedAt: String?,
    // NULL issued_at = quote; non-null = issued policy
    val premium: String?,
    @SerializedName("latest_premium") val latestPremium: String?,
    // latest_premium reflects most recent premium after PCH/RII events; display this over premium
    @SerializedName("is_active") val isActive: Boolean,
    @SerializedName("policy_status") val policyStatus: String,
    // "active" | "cancelled" | "lapsed" | "non_renewed" | "expired" | "renewed"
    @SerializedName("cancellation_date") val cancellationDate: String?,
    @SerializedName("billing_type") val billingType: String,
    // "company_bill" | "agency_bill"
    @SerializedName("commission_rate") val commissionRate: String?,
    @SerializedName("actual_commission") val actualCommission: String?,
    @SerializedName("commission_agreement_id") val commissionAgreementId: Int?,
    @SerializedName("has_commercial_coverage") val hasCommercialCoverage: Boolean?,
    @SerializedName("has_auto_coverage") val hasAutoCoverage: Boolean?,
    val events: List<PolicyEvent>?,
    @SerializedName("created_at") val createdAt: String?,
    @SerializedName("updated_at") val updatedAt: String?,
    val version: Int,
)

// Helper extensions
fun Policy.isQuote(): Boolean = issuedAt == null
fun Policy.displayPremium(): Double =
    (latestPremium ?: premium)?.toDoubleOrNull() ?: 0.0
```

### `core/model/ActivityModels.kt`

```kotlin
data class Activity(
    val id: Int,
    @SerializedName("activity_type") val activityType: String,
    // "manual"|"policy_change"|"policy_renewal"|"policy_cancellation"
    // "document_generated"|"document_uploaded"|"email_sent"
    // "certificate_issued"|"follow_up"|"call"|"meeting"|"note"
    val source: String?,          // "manual" | "system"
    val title: String,
    val description: String?,
    val status: String,           // "open" | "closed"
    val priority: String?,        // "low" | "medium" | "high" | "urgent"
    @SerializedName("client_customer_code") val clientCustomerCode: String,
    @SerializedName("client_name") val clientName: String?,
    @SerializedName("related_policy_id") val relatedPolicyId: Int?,
    @SerializedName("related_policy_number") val relatedPolicyNumber: String?,
    @SerializedName("related_document_id") val relatedDocumentId: Int?,
    @SerializedName("related_document_name") val relatedDocumentName: String?,
    @SerializedName("created_by_user_id") val createdByUserId: Int?,
    @SerializedName("created_by_username") val createdByUsername: String?,
    @SerializedName("closed_by_user_id") val closedByUserId: Int?,
    @SerializedName("closed_by_username") val closedByUsername: String?,
    @SerializedName("follow_up_date") val followUpDate: String?,
    @SerializedName("closed_at") val closedAt: String?,
    @SerializedName("created_at") val createdAt: String?,
    @SerializedName("updated_at") val updatedAt: String?,
)

data class ActivitiesResponse(
    val data: List<Activity>?,
) {
    fun items(): List<Activity> = data ?: emptyList()
}

data class CreateActivityRequest(
    @SerializedName("activity_type") val activityType: String,
    val title: String,
    val description: String? = null,
    val status: String = "open",
    val priority: String = "medium",
    @SerializedName("client_customer_code") val clientCustomerCode: String,
    @SerializedName("related_policy_id") val relatedPolicyId: Int? = null,
    @SerializedName("follow_up_date") val followUpDate: String? = null,
)
```

### `core/model/DocumentModels.kt`

```kotlin
data class Document(
    val id: Int,
    val filename: String,
    @SerializedName("file_path") val filePath: String?,
    @SerializedName("mime_type") val mimeType: String?,
    @SerializedName("uploaded_at") val uploadedAt: String?,
    @SerializedName("created_at") val createdAt: String?,
    @SerializedName("client_customer_code") val clientCustomerCode: String?,
    @SerializedName("policy_id") val policyId: Int?,
    @SerializedName("document_category_id") val documentCategoryId: Int?,
    val category: DocumentCategory?,
    @SerializedName("document_category") val documentCategory: DocumentCategory?,
    val policy: PolicyRef?,
    val notes: String?,
    @SerializedName("uploaded_by") val uploadedBy: String?,
)

data class DocumentCategory(
    val id: Int,
    val name: String,
    val description: String?,
    @SerializedName("category_type") val categoryType: String?,
    @SerializedName("is_active") val isActive: Boolean,
)

data class PolicyRef(
    val id: Int,
    @SerializedName("policy_number") val policyNumber: String?,
)

data class DocumentsResponse(
    val data: List<Document>?,
    val total: Int,
) {
    fun items(): List<Document> = data ?: emptyList()
}
```

---

## 3. API Service — `core/network/ApiService.kt` additions

Add to the existing `ApiService` interface:

```kotlin
// ── Client Search ──────────────────────────────────────────────────────────

/**
 * Typeahead search — returns lightweight results.
 * Matches: client name, customer code, phone, email, policy number.
 * Returns [] if q < 2 chars.
 */
@GET("api/clients/search")
suspend fun searchClients(
    @Query("q") query: String,
    @Query("limit") limit: Int = 10,
): Response<List<ClientSearchResult>>

/**
 * Paginated client list.
 * Use search=<term> for full-text filter on the list endpoint.
 */
@GET("api/clients")
suspend fun getClients(
    @Query("page") page: Int = 1,
    @Query("limit") perPage: Int = 25,
    @Query("sort") sort: String = "name",
    @Query("order") order: String = "asc",
    @Query("search") search: String? = null,
    @Query("filter[active_eq]") activeEq: Boolean? = null,
    @Query("filter[customer_type_eq]") customerTypeEq: String? = null,
): Response<ClientsPage>

// ── Client Detail ──────────────────────────────────────────────────────────

/**
 * Get a single client with all data.
 * Pass include="policies,events" for policies + their transactions in one call.
 * This is the main fetch for the Client Detail screen.
 */
@GET("api/clients/{customerCode}")
suspend fun getClient(
    @Path("customerCode") customerCode: String,
    @Query("include") include: String = "policies,events",
): Response<Client>

// ── Activities ─────────────────────────────────────────────────────────────

@GET("api/activities")
suspend fun getActivities(
    @Query("filter[client_customer_code_eq]") customerCode: String? = null,
    @Query("filter[status_eq]") status: String? = null,
    @Query("sort") sort: String = "created_at",
    @Query("order") order: String = "desc",
    @Query("limit") limit: Int = 100,
): Response<ActivitiesResponse>

@POST("api/activities")
suspend fun createActivity(@Body body: CreateActivityRequest): Response<Activity>

@PUT("api/activities/{id}")
suspend fun updateActivity(
    @Path("id") id: Int,
    @Body body: Map<String, Any>,
): Response<Activity>

// ── Documents ──────────────────────────────────────────────────────────────

@GET("api/clients/{customerCode}/documents")
suspend fun getClientDocuments(
    @Path("customerCode") customerCode: String,
    @Query("category_id") categoryId: Int? = null,
    @Query("policy_id") policyId: Int? = null,
): Response<DocumentsResponse>

@GET("api/documents/{id}/download")
@Streaming
suspend fun downloadDocument(@Path("id") id: Int): Response<ResponseBody>

@GET("api/document-categories")
suspend fun getDocumentCategories(
    @Query("active_only") activeOnly: Boolean = true,
    @Query("category_type") categoryType: String? = "client_document",
): Response<DocumentCategoriesResponse>
```

---

## 4. Repository — `feature/clients/ClientRepository.kt`

```kotlin
@Singleton
class ClientRepository @Inject constructor(
    private val api: ApiService,
) {
    /**
     * Typeahead search — for the search bar in the clients list.
     */
    suspend fun searchClients(query: String, limit: Int = 10): Result<List<ClientSearchResult>> {
        if (query.length < 2) return Result.success(emptyList())
        return safeCall { api.searchClients(query, limit) }
    }

    /**
     * Full paginated list — for browse / infinite scroll.
     */
    suspend fun getClients(
        page: Int = 1,
        search: String? = null,
        activeOnly: Boolean? = null,
    ): Result<ClientsPage> = safeCall {
        api.getClients(page = page, search = search, activeEq = activeOnly)
    }

    /**
     * Full client detail including all policies and their transaction events.
     * This is the primary fetch for the detail screen.
     */
    suspend fun getClientDetail(customerCode: String): Result<Client> = safeCall {
        api.getClient(customerCode, include = "policies,events")
    }

    /**
     * Activities for a specific client.
     */
    suspend fun getClientActivities(
        customerCode: String,
        status: String? = null,
    ): Result<List<Activity>> =
        safeCall {
            api.getActivities(customerCode = customerCode, status = status, limit = 200)
        }.map { it.items() }

    suspend fun createActivity(request: CreateActivityRequest): Result<Activity> =
        safeCall { api.createActivity(request) }

    suspend fun closeActivity(activityId: Int): Result<Activity> =
        safeCall { api.updateActivity(activityId, mapOf("status" to "closed")) }

    suspend fun reopenActivity(activityId: Int): Result<Activity> =
        safeCall { api.updateActivity(activityId, mapOf("status" to "open")) }

    /**
     * Documents for a specific client.
     */
    suspend fun getClientDocuments(
        customerCode: String,
        policyId: Int? = null,
    ): Result<List<Document>> =
        safeCall { api.getClientDocuments(customerCode, policyId = policyId) }
            .map { it.items() }

    /**
     * Returns a streaming ResponseBody that the caller can write to a file.
     */
    suspend fun downloadDocument(documentId: Int): Result<ResponseBody> =
        safeCall { api.downloadDocument(documentId) }

    private suspend fun <T> safeCall(block: suspend () -> Response<T>): Result<T> = try {
        val resp = block()
        if (resp.isSuccessful) Result.success(resp.body()!!)
        else Result.failure(Exception("HTTP ${resp.code()}"))
    } catch (e: Exception) { Result.failure(e) }
}
```

---

## 5. Clients List ViewModel

### `feature/clients/ClientsListViewModel.kt`

```kotlin
data class ClientsListUiState(
    val clients: List<ClientListItem> = emptyList(),
    val searchResults: List<ClientSearchResult> = emptyList(),
    val searchQuery: String = "",
    val isSearching: Boolean = false,
    val isLoading: Boolean = false,
    val error: String? = null,
    val page: Int = 1,
    val hasMore: Boolean = true,
)

@HiltViewModel
class ClientsListViewModel @Inject constructor(
    private val repo: ClientRepository,
) : ViewModel() {

    private val _state = MutableStateFlow(ClientsListUiState(isLoading = true))
    val state: StateFlow<ClientsListUiState> = _state.asStateFlow()

    // Debounce search input
    private val searchJob = MutableStateFlow("")

    init {
        loadClients()
        viewModelScope.launch {
            searchJob
                .debounce(300)
                .collect { query -> if (query.length >= 2) runSearch(query) else clearSearch() }
        }
    }

    fun onSearchInput(query: String) {
        _state.update { it.copy(searchQuery = query) }
        searchJob.value = query
    }

    fun clearSearch() {
        _state.update { it.copy(searchQuery = "", searchResults = emptyList(), isSearching = false) }
    }

    private suspend fun runSearch(query: String) {
        _state.update { it.copy(isSearching = true) }
        repo.searchClients(query).onSuccess { results ->
            _state.update { it.copy(searchResults = results, isSearching = false) }
        }.onFailure {
            _state.update { it.copy(isSearching = false) }
        }
    }

    fun loadClients(reset: Boolean = false) {
        val page = if (reset) 1 else _state.value.page
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            repo.getClients(page = page).fold(
                onSuccess = { result ->
                    val existing = if (reset) emptyList() else _state.value.clients
                    _state.update {
                        it.copy(
                            clients = existing + result.items(),
                            isLoading = false,
                            page = result.page + 1,
                            hasMore = result.page < result.pages,
                        )
                    }
                },
                onFailure = { e ->
                    _state.update { it.copy(isLoading = false, error = e.message) }
                }
            )
        }
    }

    fun refresh() = loadClients(reset = true)
}
```

---

## 6. Client Detail ViewModel

### `feature/clients/ClientDetailViewModel.kt`

```kotlin
data class ClientDetailUiState(
    val client: Client? = null,
    // Policies split by type (backend: issued_at == null → quote)
    val issuedPolicies: List<Policy> = emptyList(),
    val quotePolicies: List<Policy> = emptyList(),
    val activities: List<Activity> = emptyList(),
    val activityFilter: String = "all",   // "all" | "open" | "closed"
    val documents: List<Document> = emptyList(),
    val isLoading: Boolean = false,
    val isLoadingActivities: Boolean = false,
    val isLoadingDocuments: Boolean = false,
    val error: String? = null,
)

@HiltViewModel
class ClientDetailViewModel @Inject constructor(
    private val repo: ClientRepository,
    savedState: SavedStateHandle,
) : ViewModel() {

    private val customerCode: String = checkNotNull(savedState["customerCode"])

    private val _state = MutableStateFlow(ClientDetailUiState(isLoading = true))
    val state: StateFlow<ClientDetailUiState> = _state.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }

            // Load client + policies in one call, then load activities + documents in parallel
            val clientResult = repo.getClientDetail(customerCode)
            if (clientResult.isFailure) {
                _state.update { it.copy(isLoading = false, error = clientResult.exceptionOrNull()?.message) }
                return@launch
            }

            val client = clientResult.getOrThrow()
            val policies = client.policies ?: emptyList()
            _state.update {
                it.copy(
                    client = client,
                    issuedPolicies = policies.filter { p -> !p.isQuote() },
                    quotePolicies = policies.filter { p -> p.isQuote() },
                    isLoading = false,
                )
            }

            // Load activities and documents in parallel
            launch {
                _state.update { it.copy(isLoadingActivities = true) }
                repo.getClientActivities(customerCode).onSuccess { acts ->
                    _state.update { it.copy(activities = acts, isLoadingActivities = false) }
                }.onFailure {
                    _state.update { it.copy(isLoadingActivities = false) }
                }
            }
            launch {
                _state.update { it.copy(isLoadingDocuments = true) }
                repo.getClientDocuments(customerCode).onSuccess { docs ->
                    _state.update { it.copy(documents = docs, isLoadingDocuments = false) }
                }.onFailure {
                    _state.update { it.copy(isLoadingDocuments = false) }
                }
            }
        }
    }

    fun setActivityFilter(filter: String) {
        _state.update { it.copy(activityFilter = filter) }
    }

    fun filteredActivities(): List<Activity> {
        val filter = _state.value.activityFilter
        return when (filter) {
            "open"   -> _state.value.activities.filter { it.status == "open" }
            "closed" -> _state.value.activities.filter { it.status == "closed" }
            else     -> _state.value.activities
        }
    }

    fun closeActivity(activityId: Int) {
        viewModelScope.launch {
            repo.closeActivity(activityId).onSuccess { updated ->
                _state.update { s ->
                    s.copy(activities = s.activities.map { if (it.id == activityId) updated else it })
                }
            }
        }
    }

    fun reopenActivity(activityId: Int) {
        viewModelScope.launch {
            repo.reopenActivity(activityId).onSuccess { updated ->
                _state.update { s ->
                    s.copy(activities = s.activities.map { if (it.id == activityId) updated else it })
                }
            }
        }
    }

    fun downloadDocument(
        document: Document,
        onComplete: (File) -> Unit,
        onError: (String) -> Unit,
    ) {
        viewModelScope.launch(Dispatchers.IO) {
            repo.downloadDocument(document.id).fold(
                onSuccess = { body ->
                    val file = File(
                        // Use cacheDir — caller should copy to Downloads if needed
                        System.getProperty("java.io.tmpdir"),
                        document.filename,
                    )
                    file.outputStream().use { body.byteStream().copyTo(it) }
                    withContext(Dispatchers.Main) { onComplete(file) }
                },
                onFailure = { e -> withContext(Dispatchers.Main) { onError(e.message ?: "Download failed") } }
            )
        }
    }
}
```

---

## 7. Screen Implementations

### 7a. Client Search / List — `ClientsListScreen.kt`

```kotlin
@Composable
fun ClientsListScreen(
    viewModel: ClientsListViewModel = hiltViewModel(),
    onClientClick: (String) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Column(Modifier.fillMaxSize()) {
        // ── Search bar ────────────────────────────────────────────────────
        OutlinedTextField(
            value = state.searchQuery,
            onValueChange = viewModel::onSearchInput,
            placeholder = { Text("Search clients, phone, policy #...") },
            leadingIcon = { Icon(Icons.Default.Search, null) },
            trailingIcon = {
                if (state.searchQuery.isNotEmpty()) {
                    IconButton(onClick = viewModel::clearSearch) {
                        Icon(Icons.Default.Close, "Clear")
                    }
                }
            },
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
            singleLine = true,
        )

        if (state.isSearching) {
            LinearProgressIndicator(Modifier.fillMaxWidth())
        }

        // ── Results ───────────────────────────────────────────────────────
        LazyColumn(Modifier.fillMaxSize()) {
            if (state.searchQuery.length >= 2) {
                // Search results
                items(state.searchResults, key = { it.customerCode }) { result ->
                    ClientSearchResultRow(result, onClick = { onClientClick(result.customerCode) })
                    HorizontalDivider()
                }
            } else {
                // Browse list
                items(state.clients, key = { it.customerCode }) { client ->
                    ClientListRow(client, onClick = { onClientClick(client.customerCode) })
                    HorizontalDivider()
                }
                if (state.hasMore) {
                    item {
                        LaunchedEffect(Unit) { viewModel.loadClients() }
                        Box(Modifier.fillMaxWidth().padding(16.dp), Alignment.Center) {
                            CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ClientSearchResultRow(result: ClientSearchResult, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(result.name, fontWeight = FontWeight.SemiBold) },
        supportingContent = {
            Column {
                if (!result.phone.isNullOrBlank()) Text(result.phone, style = MaterialTheme.typography.bodySmall)
                if (!result.city.isNullOrBlank()) Text("${result.city}, ${result.province ?: ""}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (!result.matchingPolicy.isNullOrBlank()) Text("Policy: ${result.matchingPolicy}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
            }
        },
        trailingContent = { Icon(Icons.AutoMirrored.Filled.ArrowForward, null) },
        modifier = Modifier.clickable(onClick = onClick),
    )
}

@Composable
private fun ClientListRow(client: ClientListItem, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(client.name, fontWeight = FontWeight.SemiBold) },
        supportingContent = {
            Text(
                buildString {
                    if (!client.city.isNullOrBlank()) append("${client.city}, ")
                    if (!client.province.isNullOrBlank()) append(client.province)
                    if (!client.phone.isNullOrBlank()) append(" · ${client.phone}")
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        },
        leadingContent = {
            // Type chip: Commercial = orange, Personal = blue
            val isCommercial = client.customerType == "commercial"
            SuggestionChip(
                onClick = {},
                label = { Text(if (isCommercial) "C" else "P", style = MaterialTheme.typography.labelSmall) },
                colors = SuggestionChipDefaults.suggestionChipColors(
                    containerColor = if (isCommercial)
                        MaterialTheme.colorScheme.tertiaryContainer
                    else MaterialTheme.colorScheme.secondaryContainer
                )
            )
        },
        trailingContent = {
            if (!client.active) Icon(Icons.Default.Block, "Inactive", tint = MaterialTheme.colorScheme.error)
        },
        modifier = Modifier.clickable(onClick = onClick),
    )
}
```

### 7b. Client Detail Screen — `ClientDetailScreen.kt`

```kotlin
@Composable
fun ClientDetailScreen(
    viewModel: ClientDetailViewModel = hiltViewModel(),
    onBack: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }
    var selectedTab by rememberSaveable { mutableIntStateOf(0) }
    val tabs = listOf("Policies", "Quotes", "Activities", "Documents")

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(state.client?.name ?: "Client Detail") },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, null) }
                },
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) },
    ) { padding ->
        if (state.isLoading) {
            Box(Modifier.fillMaxSize().padding(padding), Alignment.Center) {
                CircularProgressIndicator()
            }
        } else if (state.error != null) {
            Box(Modifier.fillMaxSize().padding(padding), Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(state.error!!, color = MaterialTheme.colorScheme.error)
                    Spacer(Modifier.height(12.dp))
                    Button(onClick = viewModel::load) { Text("Retry") }
                }
            }
        } else if (state.client != null) {
            val client = state.client!!
            LazyColumn(Modifier.padding(padding)) {
                // ── Header cards ──────────────────────────────────────────
                item { ClientContactCard(client) }
                item { ClientAddressCard(client) }
                item { ClientFinancialCard(client) }

                // ── Tab strip ─────────────────────────────────────────────
                item {
                    ScrollableTabRow(selectedTabIndex = selectedTab) {
                        tabs.forEachIndexed { i, label ->
                            Tab(
                                selected = selectedTab == i,
                                onClick = { selectedTab = i },
                                text = {
                                    Text(label + when (i) {
                                        0 -> " (${state.issuedPolicies.size})"
                                        1 -> " (${state.quotePolicies.size})"
                                        2 -> " (${state.activities.size})"
                                        3 -> " (${state.documents.size})"
                                        else -> ""
                                    })
                                },
                            )
                        }
                    }
                }

                // ── Tab content ───────────────────────────────────────────
                when (selectedTab) {
                    0 -> policiesTabContent(state.issuedPolicies)
                    1 -> quotesTabContent(state.quotePolicies)
                    2 -> activitiesTabContent(
                        activities = viewModel.filteredActivities(),
                        filter = state.activityFilter,
                        isLoading = state.isLoadingActivities,
                        onFilterChange = viewModel::setActivityFilter,
                        onClose = viewModel::closeActivity,
                        onReopen = viewModel::reopenActivity,
                    )
                    3 -> documentsTabContent(
                        documents = state.documents,
                        isLoading = state.isLoadingDocuments,
                        onDownload = { doc ->
                            viewModel.downloadDocument(
                                doc,
                                onComplete = { /* open file intent */ },
                                onError = { msg ->
                                    snackbarHostState.showSnackbar_nonSuspend(msg)
                                }
                            )
                        },
                    )
                }
            }
        }
    }
}
```

---

## 8. Client Header Cards (Composables)

### Contact Information Card

```kotlin
@Composable
fun ClientContactCard(client: Client) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Contact Information", style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)

            // Customer code + type row
            Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
                InfoField("Customer Code", client.customerCode)
                StatusBadge(client.active)
            }

            InfoField("Type", when (client.customerType) {
                "commercial" -> "Commercial"
                "farm" -> "Farm"
                else -> "Personal"
            })

            // Name fields — conditional on type
            if (client.customerType != "commercial") {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    InfoField("First Name", client.firstName ?: "—", Modifier.weight(1f))
                    InfoField("Last Name", client.lastName ?: "—", Modifier.weight(1f))
                }
                if (!client.firstName2.isNullOrBlank() || !client.lastName2.isNullOrBlank()) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        InfoField("Second First", client.firstName2 ?: "—", Modifier.weight(1f))
                        InfoField("Second Last", client.lastName2 ?: "—", Modifier.weight(1f))
                    }
                }
            } else {
                InfoField("Company", client.companyName ?: "—")
                if (!client.contact.isNullOrBlank()) InfoField("Contact Person", client.contact)
            }

            // Phones — prefer phones[], fall back to legacy phone field
            val phones = client.phones.ifEmpty {
                if (!client.phone.isNullOrBlank()) listOf(PhoneEntry("primary", client.phone)) else emptyList()
            }
            if (phones.isNotEmpty()) {
                Column {
                    Text("Phone", style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    phones.forEach { p ->
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            // Make tappable with tel: intent
                            val context = LocalContext.current
                            TextButton(
                                onClick = {
                                    val intent = Intent(Intent.ACTION_DIAL, Uri.parse("tel:${p.number}"))
                                    context.startActivity(intent)
                                },
                                contentPadding = PaddingValues(0.dp),
                            ) {
                                Text(p.number)
                            }
                            Spacer(Modifier.width(6.dp))
                            Text(p.type.uppercase(), style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }

            // Emails — same pattern
            val emails = client.emails.ifEmpty {
                if (!client.email.isNullOrBlank()) listOf(EmailEntry("primary", client.email)) else emptyList()
            }
            if (emails.isNotEmpty()) {
                Column {
                    Text("Email", style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    emails.forEach { e ->
                        val context = LocalContext.current
                        TextButton(
                            onClick = {
                                val intent = Intent(Intent.ACTION_SENDTO).apply {
                                    data = Uri.parse("mailto:${e.email}")
                                }
                                context.startActivity(intent)
                            },
                            contentPadding = PaddingValues(0.dp),
                        ) {
                            Text(e.email)
                        }
                    }
                }
            }
        }
    }
}
```

### Address + Financial Cards

```kotlin
@Composable
fun ClientAddressCard(client: Client) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Address", style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            val street = listOfNotNull(client.address1, client.address2, client.address)
                .firstOrNull { it.isNotBlank() }
            InfoField("Street", street ?: "—")
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                InfoField("City", client.city ?: "—", Modifier.weight(1f))
                InfoField("Province", client.province ?: "—", Modifier.weight(1f))
            }
            InfoField("Postal Code", client.postalCode ?: "—")
        }
    }
}

@Composable
fun ClientFinancialCard(client: Client) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Financial (Active Policies)", style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                Column(Modifier.weight(1f)) {
                    Text("Total Premium", style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(
                        client.totalPremiumFormatted ?: formatCurrency(client.totalPremium),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                    )
                }
                Column(Modifier.weight(1f)) {
                    Text("Total Commission", style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(
                        client.totalCommissionFormatted ?: formatCurrency(client.totalCommission),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary,
                    )
                }
            }
        }
    }
}
```

---

## 9. Policy Tab Content

### Policies Tab (issued policies with expandable transactions)

```kotlin
fun LazyListScope.policiesTabContent(policies: List<Policy>) {
    if (policies.isEmpty()) {
        item {
            EmptyState("No policies on file", Icons.Default.Description)
        }
        return
    }
    items(policies, key = { it.id }) { policy ->
        var expanded by rememberSaveable { mutableStateOf(false) }
        PolicyRow(
            policy = policy,
            expanded = expanded,
            onExpandToggle = { expanded = !expanded },
        )
        if (expanded && !policy.events.isNullOrEmpty()) {
            PolicyTransactionsTable(policy.events!!)
        }
        HorizontalDivider()
    }
}

@Composable
fun PolicyRow(policy: Policy, expanded: Boolean, onExpandToggle: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onExpandToggle)
            .padding(horizontal = 16.dp, vertical = 10.dp)
    ) {
        Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(policy.policyNumber, fontWeight = FontWeight.SemiBold,
                    style = MaterialTheme.typography.bodyMedium)
                Text(
                    buildString {
                        policy.lineOfBusiness?.let { append(it) }
                        policy.insuranceCompany?.let { append(" · $it") }
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    "${policy.startDate?.take(10) ?: "—"} – ${policy.expiryDate?.take(10) ?: "—"}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                PolicyStatusChip(policy.policyStatus)
                Text(
                    formatCurrency(policy.displayPremium()),
                    fontWeight = FontWeight.SemiBold,
                    style = MaterialTheme.typography.bodyMedium,
                )
                Text(
                    if (policy.isRenewal) "Renewal" else "New Business",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(
                if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                contentDescription = if (expanded) "Collapse" else "Expand transactions",
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(18.dp),
            )
            Text(
                if (expanded) "Hide transactions" else "${policy.events?.size ?: 0} transaction(s)",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
fun PolicyTransactionsTable(events: List<PolicyEvent>) {
    val sorted = events.sortedByDescending { it.transactionDate ?: it.startDate }
    Column(
        Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Text("Transactions", style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        sorted.forEach { ev ->
            Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
                Column(Modifier.weight(1f)) {
                    Text(
                        txLabel(ev.transactionType),
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.SemiBold,
                    )
                    Text(
                        ev.transactionDate?.take(10) ?: ev.startDate?.take(10) ?: "—",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (!ev.statementMonth.isNullOrBlank()) {
                        Text("Stmt: ${ev.statementMonth}", style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Column(horizontalAlignment = Alignment.End) {
                    Text(formatCurrency(ev.premium?.toDoubleOrNull()),
                        fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.labelMedium)
                    ev.commissionRate?.toDoubleOrNull()?.let { rate ->
                        Text("${(rate * 100).formatDecimals(2)}%",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Text(formatCurrency(ev.actualCommission?.toDoubleOrNull()),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary)
                }
            }
            if (!ev.notes.isNullOrBlank()) {
                Text(ev.notes, style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2)
            }
            HorizontalDivider(thickness = 0.5.dp)
        }
    }
}

// Transaction type labels matching the web frontend
fun txLabel(type: String?): String = when (type) {
    "NBS" -> "New Business"
    "RWL" -> "Renewal"
    "PCH" -> "Policy Change"
    "XLC" -> "Cancellation"
    "REI" -> "Reinstatement"
    "NRW" -> "Non-Renewal"
    "LAP" -> "Lapse"
    else  -> type ?: "—"
}
```

### Quotes Tab

```kotlin
fun LazyListScope.quotesTabContent(quotes: List<Policy>) {
    if (quotes.isEmpty()) {
        item { EmptyState("No quotes on file", Icons.Default.HourglassEmpty) }
        return
    }
    items(quotes, key = { it.id }) { quote ->
        ListItem(
            headlineContent = {
                Text(quote.policyNumber, fontWeight = FontWeight.SemiBold)
            },
            supportingContent = {
                Column {
                    Text("${quote.lineOfBusiness ?: "—"}  ·  ${quote.insuranceCompany ?: "—"}",
                        style = MaterialTheme.typography.bodySmall)
                    Text(
                        "${quote.startDate?.take(10) ?: "—"} – ${quote.expiryDate?.take(10) ?: "—"}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            },
            trailingContent = {
                Text(formatCurrency(quote.displayPremium()), fontWeight = FontWeight.SemiBold)
            },
        )
        HorizontalDivider()
    }
}
```

---

## 10. Activities Tab Content

```kotlin
fun LazyListScope.activitiesTabContent(
    activities: List<Activity>,
    filter: String,
    isLoading: Boolean,
    onFilterChange: (String) -> Unit,
    onClose: (Int) -> Unit,
    onReopen: (Int) -> Unit,
) {
    item {
        // Filter chips
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            listOf("all", "open", "closed").forEach { option ->
                FilterChip(
                    selected = filter == option,
                    onClick = { onFilterChange(option) },
                    label = { Text(option.replaceFirstChar { it.uppercase() }) },
                )
            }
        }
    }

    if (isLoading) {
        item { LinearProgressIndicator(Modifier.fillMaxWidth()) }
    } else if (activities.isEmpty()) {
        item { EmptyState("No activities", Icons.Default.CheckCircleOutline) }
    } else {
        items(activities, key = { it.id }) { activity ->
            ActivityRow(
                activity = activity,
                onClose = { onClose(activity.id) },
                onReopen = { onReopen(activity.id) },
            )
            HorizontalDivider()
        }
    }
}

@Composable
fun ActivityRow(activity: Activity, onClose: () -> Unit, onReopen: () -> Unit) {
    ListItem(
        headlineContent = {
            Text(activity.title, fontWeight = FontWeight.SemiBold,
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        },
        supportingContent = {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    ActivityTypeChip(activity.activityType)
                    activity.priority?.let { PriorityChip(it) }
                }
                if (!activity.description.isNullOrBlank()) {
                    Text(activity.description, style = MaterialTheme.typography.bodySmall,
                        maxLines = 2, overflow = TextOverflow.Ellipsis,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                activity.followUpDate?.let { date ->
                    val isOverdue = date < LocalDate.now().toString()
                    Text(
                        "Follow-up: ${date.take(10)}",
                        style = MaterialTheme.typography.labelSmall,
                        color = if (isOverdue) MaterialTheme.colorScheme.error
                                else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        },
        trailingContent = {
            Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                // Status badge
                val isOpen = activity.status == "open"
                SuggestionChip(
                    onClick = {},
                    label = { Text(if (isOpen) "Open" else "Closed",
                        style = MaterialTheme.typography.labelSmall) },
                    colors = SuggestionChipDefaults.suggestionChipColors(
                        containerColor = if (isOpen) MaterialTheme.colorScheme.errorContainer
                                         else MaterialTheme.colorScheme.surfaceVariant
                    )
                )
                // Toggle button
                TextButton(
                    onClick = if (isOpen) onClose else onReopen,
                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp),
                ) {
                    Text(if (isOpen) "Close" else "Reopen",
                        style = MaterialTheme.typography.labelSmall)
                }
            }
        }
    )
}

@Composable
fun PriorityChip(priority: String) {
    val color = when (priority) {
        "urgent" -> MaterialTheme.colorScheme.errorContainer
        "high"   -> MaterialTheme.colorScheme.tertiaryContainer
        else     -> MaterialTheme.colorScheme.surfaceVariant
    }
    SuggestionChip(
        onClick = {},
        label = { Text(priority.replaceFirstChar { it.uppercase() }, style = MaterialTheme.typography.labelSmall) },
        colors = SuggestionChipDefaults.suggestionChipColors(containerColor = color),
    )
}
```

---

## 11. Documents Tab Content

```kotlin
fun LazyListScope.documentsTabContent(
    documents: List<Document>,
    isLoading: Boolean,
    onDownload: (Document) -> Unit,
) {
    if (isLoading) {
        item { LinearProgressIndicator(Modifier.fillMaxWidth()) }
    } else if (documents.isEmpty()) {
        item { EmptyState("No documents on file", Icons.Default.FolderOpen) }
    } else {
        items(documents, key = { it.id }) { doc ->
            DocumentRow(doc, onDownload = { onDownload(doc) })
            HorizontalDivider()
        }
    }
}

@Composable
fun DocumentRow(doc: Document, onDownload: () -> Unit) {
    ListItem(
        leadingContent = {
            Icon(docIcon(doc.filename), null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant)
        },
        headlineContent = {
            Text(doc.filename, fontWeight = FontWeight.SemiBold,
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        },
        supportingContent = {
            val category = doc.category?.name ?: doc.documentCategory?.name
            val policy = doc.policy?.policyNumber
            Text(
                buildString {
                    if (!category.isNullOrBlank()) append(category)
                    if (!policy.isNullOrBlank()) append("  ·  $policy")
                    val date = doc.uploadedAt ?: doc.createdAt
                    if (!date.isNullOrBlank()) append("  ·  ${date.take(10)}")
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        },
        trailingContent = {
            IconButton(onClick = onDownload) {
                Icon(Icons.Default.Download, "Download")
            }
        },
    )
}

fun docIcon(filename: String): ImageVector {
    val ext = filename.substringAfterLast('.').lowercase()
    return when (ext) {
        "pdf"         -> Icons.Default.PictureAsPdf
        "docx", "doc" -> Icons.Default.Article
        "xlsx", "xls" -> Icons.Default.TableChart
        "jpg", "jpeg", "png", "gif" -> Icons.Default.Image
        else          -> Icons.Default.InsertDriveFile
    }
}
```

---

## 12. Shared Composables

```kotlin
@Composable
fun InfoField(
    label: String,
    value: String?,
    modifier: Modifier = Modifier,
) {
    Column(modifier) {
        Text(label, style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value?.takeIf { it.isNotBlank() } ?: "—",
            style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
fun StatusBadge(active: Boolean) {
    SuggestionChip(
        onClick = {},
        label = { Text(if (active) "Active" else "Inactive",
            style = MaterialTheme.typography.labelSmall) },
        colors = SuggestionChipDefaults.suggestionChipColors(
            containerColor = if (active) MaterialTheme.colorScheme.primaryContainer
                             else MaterialTheme.colorScheme.errorContainer
        ),
    )
}

@Composable
fun PolicyStatusChip(status: String) {
    val color = when (status) {
        "active"      -> MaterialTheme.colorScheme.primaryContainer
        "cancelled"   -> MaterialTheme.colorScheme.errorContainer
        "lapsed"      -> MaterialTheme.colorScheme.tertiaryContainer
        "non_renewed" -> MaterialTheme.colorScheme.errorContainer
        "expired"     -> MaterialTheme.colorScheme.surfaceVariant
        "renewed"     -> MaterialTheme.colorScheme.secondaryContainer
        else          -> MaterialTheme.colorScheme.surfaceVariant
    }
    SuggestionChip(
        onClick = {},
        label = { Text(status.replace('_', ' ').replaceFirstChar { it.uppercase() },
            style = MaterialTheme.typography.labelSmall) },
        colors = SuggestionChipDefaults.suggestionChipColors(containerColor = color),
    )
}

@Composable
fun ActivityTypeChip(type: String) {
    SuggestionChip(
        onClick = {},
        label = { Text(type.replace('_', ' '), style = MaterialTheme.typography.labelSmall) },
    )
}

@Composable
fun EmptyState(message: String, icon: ImageVector) {
    Column(
        Modifier.fillMaxWidth().padding(32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(icon, null, Modifier.size(48.dp),
            tint = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.3f))
        Text(message, style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

fun formatCurrency(value: Double?): String {
    if (value == null) return "—"
    return NumberFormat.getCurrencyInstance(Locale.CANADA).format(value)
}

fun Double.formatDecimals(places: Int): String = "%.${places}f".format(this)
```

---

## 13. Navigation — additions to `NavGraph.kt`

```kotlin
sealed class Screen(val route: String) {
    // ... existing screens ...
    object ClientsList : Screen("clients")
    object ClientDetail : Screen("clients/{customerCode}") {
        fun createRoute(code: String) = "clients/$code"
    }
}

// In NavHost:
composable(Screen.ClientsList.route) {
    ClientsListScreen(
        onClientClick = { code ->
            navController.navigate(Screen.ClientDetail.createRoute(code))
        }
    )
}
composable(
    Screen.ClientDetail.route,
    arguments = listOf(navArgument("customerCode") { type = NavType.StringType })
) {
    ClientDetailScreen(onBack = { navController.popBackStack() })
}
```

Add to the bottom nav or drawer:

- **Clients** → `Screen.ClientsList.route`

---

## 14. API Reference Summary

| Feature                           | Method | Endpoint                        | Key Parameters                                              |
| --------------------------------- | ------ | ------------------------------- | ----------------------------------------------------------- |
| Typeahead search                  | GET    | `/api/clients/search`           | `q`, `limit`                                                |
| Client list                       | GET    | `/api/clients`                  | `page`, `limit`, `sort`, `order`, `filter[active_eq]`       |
| Client detail + policies + events | GET    | `/api/clients/{code}`           | `include=policies,events`                                   |
| Client activities                 | GET    | `/api/activities`               | `filter[client_customer_code_eq]`, `filter[status_eq]`      |
| Close/reopen activity             | PUT    | `/api/activities/{id}`          | body: `{ "status": "closed" }`                              |
| Create activity                   | POST   | `/api/activities`               | body: `CreateActivityRequest`                               |
| Client documents                  | GET    | `/api/clients/{code}/documents` | `category_id`, `policy_id`                                  |
| Download document                 | GET    | `/api/documents/{id}/download`  | —                                                           |
| Policy list (by client)           | GET    | `/api/policies`                 | `customer_code=XXXXXX` or `filter[client_customer_code_eq]` |

---

## 15. Notes & Caveats

- **Single fetch for policies**: `GET /api/clients/{code}?include=policies,events` returns the client object with an embedded `policies[]` array where each policy has an embedded `events[]` array. This is a single HTTP request — **do not** make a separate `/policies` call for the detail screen.

- **Quote vs. Issued**: The backend uses `issued_at == null` to indicate a quote. There is no separate quote model. The `Policy` model has `issued_at: String?`. Use `Policy.isQuote()` extension to split the list.

- **Phone/email fields**: Prefer `phones[]` / `emails[]` arrays (structured JSON). Fall back to legacy `phone` / `email` string if the arrays are empty. Most newer clients have structured data; older records may only have the legacy fields.

- **Premium display**: Always display `latestPremium` over `premium`. `latest_premium` is updated after PCH (policy change) and RII (reinstatement) events. `premium` is the original issue premium.

- **Policy status values**: `active`, `cancelled`, `lapsed`, `non_renewed`, `expired`, `renewed`. Styles: active=primary, cancelled/non_renewed=error, lapsed=tertiary, expired=surface, renewed=secondary.

- **Activity priority values**: `low`, `medium`, `high`, `urgent`. Overdue check: `follow_up_date < today && status == "open"`.

- **Document download**: The `/api/documents/{id}/download` endpoint returns the raw file bytes with appropriate `Content-Type`. Use `@Streaming` on the Retrofit interface and write the `ResponseBody` to disk before sharing or opening.

- **No write operations in Phase 1**: The detail screen is read-only except for activity close/reopen toggle. Policy actions (renew, cancel, etc.) are complex operations — defer to a later phase.

- **Pagination on client list**: The list endpoint supports cursor-style pagination via `page` + `limit`. Default `limit=50`, max `500`. Use infinite scroll — load next page when the user scrolls near the bottom.

- **Rate limits**: `/clients` = 300/hour, `/clients/search` = 120/hour, `/activities` and `/documents` = unrestricted. Do not poll.
