# Android App — Auth & Dashboard Implementation Guide

> **Agent**: Claude Sonnet 4.6 in GitHub Copilot Chat  
> **Platform**: Android (Kotlin + Jetpack Compose)  
> **Backend**: Existing Flask 3 REST API (this project)  
> **Scope**: Phase 1 — Server configuration, Authentication, Dashboard

---

## 1. Tech Stack & Dependencies

Add to `app/build.gradle.kts`:

```kotlin
// Core
implementation("androidx.core:core-ktx:1.13.1")
implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
implementation("androidx.activity:activity-compose:1.9.3")

// Jetpack Compose (BOM — single version pin)
implementation(platform("androidx.compose:compose-bom:2024.10.01"))
implementation("androidx.compose.ui:ui")
implementation("androidx.compose.ui:ui-tooling-preview")
implementation("androidx.compose.material3:material3")
implementation("androidx.compose.material:material-icons-extended")

// Navigation
implementation("androidx.navigation:navigation-compose:2.8.5")

// ViewModel + StateFlow
implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")

// Hilt (DI)
implementation("com.google.dagger:hilt-android:2.52")
kapt("com.google.dagger:hilt-compiler:2.52")
implementation("androidx.hilt:hilt-navigation-compose:1.2.0")

// Retrofit + OkHttp (networking)
implementation("com.squareup.retrofit2:retrofit:2.11.0")
implementation("com.squareup.retrofit2:converter-gson:2.11.0")
implementation("com.squareup.okhttp3:okhttp:4.12.0")
implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

// DataStore (secure token + settings storage)
implementation("androidx.datastore:datastore-preferences:1.1.1")

// Coroutines
implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

// Splash screen
implementation("androidx.core:core-splashscreen:1.0.1")
```

Also add to `build.gradle.kts` (project):

```kotlin
plugins {
    id("com.google.dagger.hilt.android") version "2.52" apply false
}
```

---

## 2. Project Structure

```
app/src/main/java/com/insuremanager/
├── InsureManagerApp.kt           // @HiltAndroidApp Application
├── MainActivity.kt               // Single activity, NavHost
│
├── core/
│   ├── network/
│   │   ├── ApiService.kt         // Retrofit interface (all endpoints)
│   │   ├── AuthInterceptor.kt    // Attaches Bearer token, handles 401 refresh
│   │   └── NetworkModule.kt      // Hilt @Module — Retrofit, OkHttp
│   ├── datastore/
│   │   ├── AppPreferences.kt     // DataStore keys + flow accessors
│   │   └── DataStoreModule.kt    // Hilt @Module — DataStore
│   └── model/                    // Shared data classes (DTOs)
│       ├── AuthModels.kt
│       └── DashboardModels.kt
│
├── feature/
│   ├── settings/
│   │   ├── ServerSettingsScreen.kt
│   │   └── ServerSettingsViewModel.kt
│   ├── auth/
│   │   ├── LoginScreen.kt
│   │   ├── LoginViewModel.kt
│   │   └── AuthRepository.kt
│   └── dashboard/
│       ├── DashboardScreen.kt
│       ├── DashboardViewModel.kt
│       └── DashboardRepository.kt
│
└── navigation/
    ├── NavGraph.kt
    └── Screen.kt
```

---

## 3. Backend API Reference

### Base URL

User-configured at runtime. Stored in DataStore. Example: `https://myserver.example.com`  
All API paths are prefixed with `/api`.

### Auth Endpoints (`/api/auth/*`)

| Method | Path                | Body                  | Response                        |
| ------ | ------------------- | --------------------- | ------------------------------- |
| `POST` | `/api/auth/login`   | `{ email, password }` | `{ user, message, csrf_token }` |
| `POST` | `/api/auth/logout`  | `{ refresh_token }`   | `{ message }`                   |
| `POST` | `/api/auth/refresh` | `{ refresh_token }`   | `{ message, csrf_token }`       |

**IMPORTANT — Mobile token flow (no cookies):**

- The backend supports both cookie-based and header-based auth.
- Android must use `Authorization: Bearer <access_token>` header (not cookies).
- For `/refresh` and `/logout`, send the refresh token in the **JSON body** (not cookie). The backend reads `data.get('refresh_token', '')`.
- Access token lifetime: **1 hour**.
- Refresh token lifetime: **30 days** (token rotation — each refresh invalidates the old token and issues a new pair).
- A revoked-token-reuse attempt invalidates **all** refresh tokens for that user (security measure).

**Login response shape:**

```json
{
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "jsmith",
    "active": true,
    "is_admin": false,
    "brokerage_id": 2,
    "branch_id": 3,
    "roles": [{ "id": 1, "name": "agent" }]
  },
  "message": "Login successful",
  "csrf_token": "..."
}
```

> The `csrf_token` is returned in the body for cookie-less clients. Android does not need to send it back — it is only relevant for browser-based CSRF protection.

**Refresh response shape:**

```json
{ "message": "Token refreshed", "csrf_token": "..." }
```

> The new access token is **not** returned in the body on refresh — it is only set in the `access_token` cookie. This means the Android client must re-read the `Authorization` header from the response, OR the backend needs a small modification.

**⚠️ Backend modification required for mobile refresh:**  
The `/api/auth/refresh` route currently only sets the new tokens as cookies. Add the tokens to the JSON body for mobile clients. Open `app/auth.py`, find the `refresh()` function, and change the response body to:

```python
resp.set_data(_json.dumps({
    'message': 'Token refreshed',
    'csrf_token': csrf,
    'access_token': new_access_token,      # ADD THIS
    'refresh_token': new_refresh_token,    # ADD THIS
}))
```

### Dashboard Endpoints

All protected — require `Authorization: Bearer <access_token>`.

| Endpoint                                                                                                                | Description                                                         | Android card        |
| ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- | ------------------- |
| `GET /api/dashboard/card-stats`                                                                                         | Counts: clients, policies, activities, overdue                      | KPI Stats           |
| `GET /api/dashboard/stats?month=YYYY-MM`                                                                                | Monthly premium + commission breakdown                              | Monthly Performance |
| `GET /api/clients?sort=created_at&order=desc&per_page=5`                                                                | Recent clients                                                      | Recent Clients      |
| `GET /api/policies?filter[is_active_eq]=true&sort=expiry_date&order=asc&per_page=100`                                   | Active policies (for renewals, LOB, top insurers, book of business) | Multiple cards      |
| `GET /api/activities?filter[status_eq]=open&sort=follow_up_date&order=asc&limit=8`                                      | Open activities                                                     | Open Activities     |
| `GET /api/activities?filter[status_eq]=open&filter[follow_up_date_lt]=YYYY-MM-DD&sort=follow_up_date&order=asc&limit=8` | Overdue activities                                                  | Overdue Activities  |
| `GET /api/dashboard/stats?month=YYYY-MM` _(multiple calls)_                                                             | Batch monthly stats for YTD                                         | YTD Earnings        |
| `GET /api/commercial-applications?limit=5`                                                                              | Recent commercial applications                                      | Commercial Apps     |

---

## 4. Data Models (Kotlin)

### `core/model/AuthModels.kt`

```kotlin
data class LoginRequest(val email: String, val password: String)

data class LoginResponse(
    val user: UserDto,
    val message: String,
    @SerializedName("csrf_token") val csrfToken: String,
)

data class UserDto(
    val id: Int,
    val email: String,
    val username: String?,
    val active: Boolean,
    @SerializedName("is_admin") val isAdmin: Boolean,
    @SerializedName("brokerage_id") val brokerageId: Int?,
    @SerializedName("branch_id") val branchId: Int?,
    val roles: List<RoleDto>,
)

data class RoleDto(val id: Int, val name: String)

data class LogoutRequest(@SerializedName("refresh_token") val refreshToken: String)

data class RefreshRequest(@SerializedName("refresh_token") val refreshToken: String)

data class RefreshResponse(
    val message: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("refresh_token") val refreshToken: String,
    @SerializedName("csrf_token") val csrfToken: String,
)
```

### `core/model/DashboardModels.kt`

```kotlin
data class CardStats(
    val totalClients: Int,
    val activeClients: Int,
    val totalPolicies: Int,
    val activePolicies: Int,
    val openActivities: Int,
    val overdueFollowups: Int,
)

data class MonthStats(
    val newbusinesspremium: Double,
    val newbusinesscommission: Double,
    val renewalpremium: Double,
    val renewalcommission: Double,
    val totalpremium: Double,
    val totalcommission: Double,
    val period: String,
)

data class DashClient(
    @SerializedName("customer_code") val customerCode: String,
    val name: String,
    val city: String?,
    val province: String?,
    @SerializedName("customer_type") val customerType: String?,
    @SerializedName("created_at") val createdAt: String?,
)

data class ClientsResponse(
    val clients: List<DashClient>?,
    val data: List<DashClient>?,
) {
    fun items() = clients ?: data ?: emptyList()
}

data class DashPolicy(
    val id: Int,
    @SerializedName("policy_number") val policyNumber: String,
    @SerializedName("client_customer_code") val clientCustomerCode: String,
    @SerializedName("client_name") val clientName: String?,
    @SerializedName("line_of_business") val lineOfBusiness: String?,
    @SerializedName("insurance_company") val insuranceCompany: String?,
    @SerializedName("expiry_date") val expiryDate: String?,
    val premium: String?,
    @SerializedName("latest_premium") val latestPremium: String?,
    @SerializedName("is_active") val isActive: Boolean,
)

data class PoliciesResponse(
    val policies: List<DashPolicy>?,
    val data: List<DashPolicy>?,
) {
    fun items() = policies ?: data ?: emptyList()
}

data class DashActivity(
    val id: Int,
    val title: String,
    @SerializedName("client_customer_code") val clientCustomerCode: String?,
    @SerializedName("client_name") val clientName: String?,
    @SerializedName("activity_type") val activityType: String?,
    val priority: String?,
    @SerializedName("follow_up_date") val followUpDate: String?,
    val status: String,
)

data class ActivitiesResponse(
    val data: List<DashActivity>?,
) {
    fun items() = data ?: emptyList()
}

data class CommercialApp(
    val id: Int,
    @SerializedName("client_customer_code") val clientCustomerCode: String,
    @SerializedName("client_name") val clientName: String?,
    @SerializedName("application_type") val applicationType: String,
    val status: String,
    @SerializedName("updated_at") val updatedAt: String?,
    @SerializedName("created_at") val createdAt: String?,
)

data class CommercialAppsResponse(
    val data: List<CommercialApp>?,
) {
    fun items() = data ?: emptyList()
}

// Derived/computed for UI
data class LobBreakdown(val lob: String, val count: Int)
data class TopCompany(val name: String, val count: Int)
data class YtdEarnings(
    val newBusinessCommission: Double,
    val renewalCommission: Double,
    val totalCommission: Double,
    val prevNewBusinessCommission: Double,
    val prevRenewalCommission: Double,
    val prevTotalCommission: Double,
    val monthsLabel: String,
    val year: Int,
)
```

---

## 5. DataStore — `core/datastore/AppPreferences.kt`

```kotlin
val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "app_prefs")

object PreferenceKeys {
    val SERVER_URL    = stringPreferencesKey("server_url")
    val ACCESS_TOKEN  = stringPreferencesKey("access_token")
    val REFRESH_TOKEN = stringPreferencesKey("refresh_token")
    val USER_EMAIL    = stringPreferencesKey("user_email")
    val USER_NAME     = stringPreferencesKey("user_name")
    val IS_ADMIN      = booleanPreferencesKey("is_admin")
    val USER_ID       = intPreferencesKey("user_id")
}

class AppPreferences @Inject constructor(
    @ApplicationContext private val context: Context,
) {
    val serverUrl: Flow<String> = context.dataStore.data.map { it[PreferenceKeys.SERVER_URL] ?: "" }
    val accessToken: Flow<String?> = context.dataStore.data.map { it[PreferenceKeys.ACCESS_TOKEN] }
    val refreshToken: Flow<String?> = context.dataStore.data.map { it[PreferenceKeys.REFRESH_TOKEN] }
    val isLoggedIn: Flow<Boolean> = accessToken.map { !it.isNullOrBlank() }

    suspend fun saveTokens(access: String, refresh: String) {
        context.dataStore.edit {
            it[PreferenceKeys.ACCESS_TOKEN] = access
            it[PreferenceKeys.REFRESH_TOKEN] = refresh
        }
    }

    suspend fun saveUser(user: UserDto) {
        context.dataStore.edit {
            it[PreferenceKeys.USER_ID]    = user.id
            it[PreferenceKeys.USER_EMAIL] = user.email
            it[PreferenceKeys.USER_NAME]  = user.username ?: user.email
            it[PreferenceKeys.IS_ADMIN]   = user.isAdmin
        }
    }

    suspend fun saveServerUrl(url: String) {
        context.dataStore.edit { it[PreferenceKeys.SERVER_URL] = url.trimEnd('/') }
    }

    suspend fun clearAuth() {
        context.dataStore.edit {
            it.remove(PreferenceKeys.ACCESS_TOKEN)
            it.remove(PreferenceKeys.REFRESH_TOKEN)
            it.remove(PreferenceKeys.USER_EMAIL)
            it.remove(PreferenceKeys.USER_NAME)
            it.remove(PreferenceKeys.IS_ADMIN)
            it.remove(PreferenceKeys.USER_ID)
        }
    }
}
```

---

## 6. Networking — `core/network/`

### `ApiService.kt`

```kotlin
interface ApiService {

    // ── Auth ──────────────────────────────────────────────────────────────────
    @POST("api/auth/login")
    suspend fun login(@Body body: LoginRequest): Response<LoginResponse>

    @POST("api/auth/logout")
    suspend fun logout(@Body body: LogoutRequest): Response<Unit>

    @POST("api/auth/refresh")
    suspend fun refresh(@Body body: RefreshRequest): Response<RefreshResponse>

    // ── Dashboard ─────────────────────────────────────────────────────────────
    @GET("api/dashboard/card-stats")
    suspend fun getCardStats(): Response<CardStats>

    @GET("api/dashboard/stats")
    suspend fun getDashboardStats(@Query("month") month: String): Response<MonthStats>

    @GET("api/clients")
    suspend fun getClients(
        @Query("sort") sort: String = "created_at",
        @Query("order") order: String = "desc",
        @Query("per_page") perPage: Int = 5,
    ): Response<ClientsResponse>

    @GET("api/policies")
    suspend fun getPolicies(
        @Query("filter[is_active_eq]") isActive: Boolean? = null,
        @Query("sort") sort: String? = null,
        @Query("order") order: String? = null,
        @Query("per_page") perPage: Int = 100,
    ): Response<PoliciesResponse>

    @GET("api/activities")
    suspend fun getActivities(
        @Query("filter[status_eq]") status: String? = null,
        @Query("filter[follow_up_date_lt]") followUpDateLt: String? = null,
        @Query("sort") sort: String = "follow_up_date",
        @Query("order") order: String = "asc",
        @Query("limit") limit: Int = 8,
    ): Response<ActivitiesResponse>

    @GET("api/commercial-applications")
    suspend fun getCommercialApps(@Query("limit") limit: Int = 5): Response<CommercialAppsResponse>
}
```

### `AuthInterceptor.kt`

```kotlin
class AuthInterceptor @Inject constructor(
    private val prefs: AppPreferences,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): okhttp3.Response {
        val token = runBlocking { prefs.accessToken.first() }
        val request = if (!token.isNullOrBlank()) {
            chain.request().newBuilder()
                .addHeader("Authorization", "Bearer $token")
                .build()
        } else chain.request()
        return chain.proceed(request)
    }
}
```

### `NetworkModule.kt`

```kotlin
@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    @Provides @Singleton
    fun provideAppPreferences(@ApplicationContext ctx: Context) = AppPreferences(ctx)

    @Provides @Singleton
    fun provideAuthInterceptor(prefs: AppPreferences) = AuthInterceptor(prefs)

    @Provides @Singleton
    fun provideOkHttpClient(authInterceptor: AuthInterceptor): OkHttpClient =
        OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(HttpLoggingInterceptor().apply {
                level = HttpLoggingInterceptor.Level.BODY
            })
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()

    @Provides @Singleton
    fun provideRetrofit(prefs: AppPreferences, client: OkHttpClient): Retrofit {
        // Use a dynamic base URL: read from DataStore at call time via custom BaseUrlInterceptor
        // or build Retrofit with a placeholder and use a custom interceptor to rewrite it.
        // Pattern: add a DynamicBaseUrlInterceptor that replaces the host on every request.
        return Retrofit.Builder()
            .baseUrl("http://localhost/")   // placeholder — overridden by interceptor
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }

    @Provides @Singleton
    fun provideApiService(retrofit: Retrofit): ApiService = retrofit.create(ApiService::class.java)
}
```

**Dynamic base URL interceptor** (add to `OkHttpClient` builder chain, before `authInterceptor`):

```kotlin
class DynamicBaseUrlInterceptor @Inject constructor(
    private val prefs: AppPreferences,
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): okhttp3.Response {
        val serverUrl = runBlocking { prefs.serverUrl.first() }
        val original = chain.request()
        return if (serverUrl.isNotBlank()) {
            val newUrl = original.url.newBuilder()
                .scheme(if (serverUrl.startsWith("https") ) "https" else "http")
                .host(serverUrl.removePrefix("https://").removePrefix("http://").trimEnd('/').split("/").first())
                .build()
            chain.proceed(original.newBuilder().url(newUrl).build())
        } else chain.proceed(original)
    }
}
```

> **Tip**: Alternatively, use OkHttp's `@Url` annotation on each `ApiService` method and pass the full URL. For a multi-screen app the interceptor approach is cleaner.

---

## 7. Server Settings Screen

### `feature/settings/ServerSettingsViewModel.kt`

```kotlin
@HiltViewModel
class ServerSettingsViewModel @Inject constructor(
    private val prefs: AppPreferences,
) : ViewModel() {

    val serverUrl: StateFlow<String> = prefs.serverUrl
        .stateIn(viewModelScope, SharingStarted.Eagerly, "")

    fun saveServerUrl(url: String) {
        viewModelScope.launch { prefs.saveServerUrl(url) }
    }
}
```

### `feature/settings/ServerSettingsScreen.kt`

```kotlin
@Composable
fun ServerSettingsScreen(
    viewModel: ServerSettingsViewModel = hiltViewModel(),
    onBack: () -> Unit,
) {
    val currentUrl by viewModel.serverUrl.collectAsStateWithLifecycle()
    var text by remember(currentUrl) { mutableStateOf(currentUrl) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Server Settings") },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, null) }
                }
            )
        }
    ) { padding ->
        Column(
            Modifier.padding(padding).padding(16.dp).fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text("Server URL", style = MaterialTheme.typography.titleMedium)
            Text(
                "Enter the full URL of your InsureManager server, e.g. https://myserver.example.com",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            OutlinedTextField(
                value = text,
                onValueChange = { text = it },
                label = { Text("Server URL") },
                placeholder = { Text("https://myserver.example.com") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Uri,
                    imeAction = ImeAction.Done,
                ),
            )
            Button(
                onClick = { viewModel.saveServerUrl(text); onBack() },
                modifier = Modifier.fillMaxWidth(),
                enabled = text.startsWith("http"),
            ) {
                Text("Save")
            }
        }
    }
}
```

---

## 8. Auth Feature

### `feature/auth/AuthRepository.kt`

```kotlin
@Singleton
class AuthRepository @Inject constructor(
    private val api: ApiService,
    private val prefs: AppPreferences,
) {
    suspend fun login(email: String, password: String): Result<UserDto> {
        return try {
            val resp = api.login(LoginRequest(email, password))
            if (resp.isSuccessful) {
                val body = resp.body()!!
                // The access token is NOT returned in the login JSON body —
                // it is only in the cookie. For mobile we need to read from
                // the Set-Cookie header.
                //
                // Two options:
                // A) Read from Set-Cookie (requires OkHttp cookie jar or manual parse)
                // B) Modify backend to also return access_token in the login JSON body (recommended)
                //
                // ** Recommended backend change in app/auth.py login(): **
                // Add 'access_token': access_token and 'refresh_token': refresh_token to the JSON body.
                //
                // Assuming backend has been updated:
                val accessToken  = resp.body()?.let {
                    // If backend mod is done, these fields exist; otherwise parse Set-Cookie
                    parseTokenFromCookie(resp.headers()["Set-Cookie"], "access_token")
                } ?: ""
                val refreshToken = parseTokenFromCookie(resp.headers()["Set-Cookie"], "refresh_token") ?: ""
                prefs.saveTokens(accessToken, refreshToken)
                prefs.saveUser(body.user)
                Result.success(body.user)
            } else {
                val errorBody = resp.errorBody()?.string() ?: "Login failed"
                Result.failure(Exception(parseErrorMessage(errorBody)))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun logout(): Result<Unit> {
        return try {
            val refreshToken = prefs.refreshToken.first() ?: ""
            api.logout(LogoutRequest(refreshToken))  // best-effort
            prefs.clearAuth()
            Result.success(Unit)
        } catch (e: Exception) {
            prefs.clearAuth()  // always clear locally
            Result.success(Unit)
        }
    }

    suspend fun refreshToken(): Result<Unit> {
        val refresh = prefs.refreshToken.first() ?: return Result.failure(Exception("No refresh token"))
        return try {
            val resp = api.refresh(RefreshRequest(refresh))
            if (resp.isSuccessful) {
                val body = resp.body()!!
                prefs.saveTokens(body.accessToken, body.refreshToken)
                Result.success(Unit)
            } else {
                prefs.clearAuth()
                Result.failure(Exception("Session expired, please log in again"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    private fun parseErrorMessage(json: String): String {
        return try {
            val obj = com.google.gson.JsonParser.parseString(json).asJsonObject
            obj["error"]?.asString ?: obj["message"]?.asString ?: "Unknown error"
        } catch (e: Exception) { json }
    }

    private fun parseTokenFromCookie(header: String?, name: String): String? {
        if (header == null) return null
        return header.split(";")
            .firstOrNull { it.trim().startsWith("$name=") }
            ?.substringAfter("=")?.trim()
    }
}
```

> **⚠️ Important — Backend modifications needed for mobile login:**  
> The current `/api/auth/login` endpoint only returns tokens as `Set-Cookie` headers.  
> For Android, modify `app/auth.py` `login()` to include tokens in the JSON body:
>
> ```python
> resp.set_data(jsonify({
>     'user': user_data,
>     'message': 'Login successful',
>     'csrf_token': csrf,
>     'access_token': access_token,    # ADD THIS
>     'refresh_token': refresh_token,  # ADD THIS
> }).get_data())
> ```
>
> Then update `LoginResponse` to include these fields and use them directly in `AuthRepository.login()`.

### `feature/auth/LoginViewModel.kt`

```kotlin
sealed class LoginState {
    object Idle : LoginState()
    object Loading : LoginState()
    data class Success(val user: UserDto) : LoginState()
    data class Error(val message: String) : LoginState()
}

@HiltViewModel
class LoginViewModel @Inject constructor(
    private val repo: AuthRepository,
    private val prefs: AppPreferences,
) : ViewModel() {

    private val _state = MutableStateFlow<LoginState>(LoginState.Idle)
    val state: StateFlow<LoginState> = _state.asStateFlow()

    val serverUrl: StateFlow<String> = prefs.serverUrl
        .stateIn(viewModelScope, SharingStarted.Eagerly, "")

    fun login(email: String, password: String) {
        if (email.isBlank() || password.isBlank()) {
            _state.value = LoginState.Error("Email and password are required")
            return
        }
        viewModelScope.launch {
            _state.value = LoginState.Loading
            repo.login(email.trim(), password).fold(
                onSuccess = { _state.value = LoginState.Success(it) },
                onFailure = { _state.value = LoginState.Error(it.message ?: "Login failed") },
            )
        }
    }
}
```

### `feature/auth/LoginScreen.kt`

```kotlin
@Composable
fun LoginScreen(
    viewModel: LoginViewModel = hiltViewModel(),
    onLoginSuccess: () -> Unit,
    onServerSettings: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val serverUrl by viewModel.serverUrl.collectAsStateWithLifecycle()

    var email by rememberSaveable { mutableStateOf("") }
    var password by rememberSaveable { mutableStateOf("") }
    var passwordVisible by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(state) {
        if (state is LoginState.Success) onLoginSuccess()
    }

    Scaffold { padding ->
        Column(
            Modifier
                .padding(padding)
                .padding(horizontal = 32.dp)
                .fillMaxSize(),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text("InsureManager", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(8.dp))
            Text("Sign in to your account", style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)

            Spacer(Modifier.height(32.dp))

            if (serverUrl.isBlank()) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                ) {
                    Row(Modifier.padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Icon(Icons.Default.Warning, null, tint = MaterialTheme.colorScheme.error)
                        Text("No server configured.", color = MaterialTheme.colorScheme.onErrorContainer, style = MaterialTheme.typography.bodySmall)
                    }
                }
                Spacer(Modifier.height(8.dp))
                OutlinedButton(onClick = onServerSettings, Modifier.fillMaxWidth()) {
                    Text("Configure Server")
                }
                Spacer(Modifier.height(24.dp))
            }

            OutlinedTextField(
                value = email,
                onValueChange = { email = it },
                label = { Text("Email") },
                modifier = Modifier.fillMaxWidth(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
                singleLine = true,
            )
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(
                value = password,
                onValueChange = { password = it },
                label = { Text("Password") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                visualTransformation = if (passwordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { viewModel.login(email, password) }),
                trailingIcon = {
                    IconButton(onClick = { passwordVisible = !passwordVisible }) {
                        Icon(if (passwordVisible) Icons.Default.VisibilityOff else Icons.Default.Visibility, null)
                    }
                },
            )

            if (state is LoginState.Error) {
                Spacer(Modifier.height(8.dp))
                Text(
                    (state as LoginState.Error).message,
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall,
                )
            }

            Spacer(Modifier.height(24.dp))
            Button(
                onClick = { viewModel.login(email, password) },
                modifier = Modifier.fillMaxWidth(),
                enabled = state !is LoginState.Loading && serverUrl.isNotBlank(),
            ) {
                if (state is LoginState.Loading) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp,
                        color = MaterialTheme.colorScheme.onPrimary)
                } else Text("Sign In")
            }

            Spacer(Modifier.height(24.dp))
            TextButton(onClick = onServerSettings) {
                Text("Server: ${serverUrl.ifBlank { "Not configured" }}", style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
```

---

## 9. Dashboard Feature

### `feature/dashboard/DashboardRepository.kt`

```kotlin
@Singleton
class DashboardRepository @Inject constructor(
    private val api: ApiService,
) {
    suspend fun getCardStats(): Result<CardStats> = safeCall { api.getCardStats() }

    suspend fun getMonthStats(month: String): Result<MonthStats> =
        safeCall { api.getDashboardStats(month) }

    suspend fun getRecentClients(): Result<List<DashClient>> =
        safeCall { api.getClients(sort = "created_at", order = "desc", perPage = 5) }
            .map { it.items() }

    suspend fun getUpcomingRenewals(): Result<List<DashPolicy>> =
        safeCall { api.getPolicies(isActive = true, sort = "expiry_date", order = "asc", perPage = 100) }
            .map { resp ->
                val today = LocalDate.now()
                val limit = today.plusDays(60)
                resp.items().filter { p ->
                    if (p.expiryDate == null) return@filter false
                    val exp = LocalDate.parse(p.expiryDate)
                    exp >= today && exp <= limit
                }.take(10)
            }

    suspend fun getOpenActivities(): Result<List<DashActivity>> =
        safeCall { api.getActivities(status = "open", sort = "follow_up_date", order = "asc", limit = 8) }
            .map { it.items() }

    suspend fun getOverdueActivities(): Result<List<DashActivity>> {
        val today = LocalDate.now().toString()
        return safeCall {
            api.getActivities(status = "open", followUpDateLt = today, sort = "follow_up_date", order = "asc", limit = 8)
        }.map { it.items() }
    }

    suspend fun getActivePoliciesSummary(): Result<List<DashPolicy>> =
        safeCall { api.getPolicies(isActive = true, perPage = 500) }.map { it.items() }

    suspend fun getYtdEarnings(): Result<YtdEarnings> {
        val now = LocalDate.now()
        val year = now.year
        val currentMonth = now.monthValue

        val months = mutableListOf<String>()
        months.add("${year - 1}-12")
        for (m in 1..currentMonth) months.add("$year-${m.toString().padStart(2, '0')}")
        val prevMonths = months.map { ym ->
            val (y, mo) = ym.split("-")
            "${y.toInt() - 1}-$mo"
        }

        return try {
            val currResults = months.map { api.getDashboardStats(it) }
            val prevResults = prevMonths.map { api.getDashboardStats(it) }
            if (currResults.any { !it.isSuccessful }) return Result.failure(Exception("YTD fetch failed"))

            fun sum(responses: List<Response<MonthStats>>) = responses.fold(
                Triple(0.0, 0.0, 0.0)  // newBiz, renewal, total
            ) { (nb, rn, tot), r ->
                val b = r.body()!!
                Triple(nb + b.newbusinesscommission, rn + b.renewalcommission, tot + b.totalcommission)
            }

            val (currNb, currRn, currTot) = sum(currResults)
            val (prevNb, prevRn, prevTot) = sum(prevResults)
            val monthNames = listOf("Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec")
            val label = "${monthNames[0]}–${monthNames[currentMonth % 12]}"

            Result.success(YtdEarnings(currNb, currRn, currTot, prevNb, prevRn, prevTot, label, year))
        } catch (e: Exception) { Result.failure(e) }
    }

    suspend fun getCommercialApps(): Result<List<CommercialApp>> =
        safeCall { api.getCommercialApps(5) }.map { it.items() }

    private suspend fun <T> safeCall(block: suspend () -> Response<T>): Result<T> = try {
        val resp = block()
        if (resp.isSuccessful) Result.success(resp.body()!!)
        else Result.failure(Exception("HTTP ${resp.code()}"))
    } catch (e: Exception) { Result.failure(e) }
}
```

### `feature/dashboard/DashboardViewModel.kt`

```kotlin
data class DashboardUiState(
    val cardStats: CardStats? = null,
    val monthStats: MonthStats? = null,
    val recentClients: List<DashClient> = emptyList(),
    val upcomingRenewals: List<DashPolicy> = emptyList(),
    val openActivities: List<DashActivity> = emptyList(),
    val overdueActivities: List<DashActivity> = emptyList(),
    val lobBreakdown: List<LobBreakdown> = emptyList(),
    val topCompanies: List<TopCompany> = emptyList(),
    val ytdEarnings: YtdEarnings? = null,
    val bookOfBusiness: Triple<Int, Double, Double> = Triple(0, 0.0, 0.0),  // count, premium, commission
    val commercialApps: List<CommercialApp> = emptyList(),
    val isLoading: Boolean = false,
    val error: String? = null,
)

@HiltViewModel
class DashboardViewModel @Inject constructor(
    private val repo: DashboardRepository,
) : ViewModel() {

    private val _state = MutableStateFlow(DashboardUiState(isLoading = true))
    val state: StateFlow<DashboardUiState> = _state.asStateFlow()

    init { loadAll() }

    fun refresh() { loadAll() }

    private fun loadAll() {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }

            val month = LocalDate.now().let { "${it.year}-${it.monthValue.toString().padStart(2, '0')}" }

            // Parallel load — fast endpoints first
            val cardStatsDeferred    = async { repo.getCardStats() }
            val monthStatsDeferred   = async { repo.getMonthStats(month) }
            val clientsDeferred      = async { repo.getRecentClients() }
            val renewalsDeferred     = async { repo.getUpcomingRenewals() }
            val openActDeferred      = async { repo.getOpenActivities() }
            val overdueActDeferred   = async { repo.getOverdueActivities() }
            val policySummaryDeferred = async { repo.getActivePoliciesSummary() }
            val ytdDeferred          = async { repo.getYtdEarnings() }
            val commercialDeferred   = async { repo.getCommercialApps() }

            // Await all
            val cardStats    = cardStatsDeferred.await().getOrNull()
            val monthStats   = monthStatsDeferred.await().getOrNull()
            val clients      = clientsDeferred.await().getOrDefault(emptyList())
            val renewals     = renewalsDeferred.await().getOrDefault(emptyList())
            val openAct      = openActDeferred.await().getOrDefault(emptyList())
            val overdueAct   = overdueActDeferred.await().getOrDefault(emptyList())
            val policies     = policySummaryDeferred.await().getOrDefault(emptyList())
            val ytd          = ytdDeferred.await().getOrNull()
            val commercialApps = commercialDeferred.await().getOrDefault(emptyList())

            // Compute LOB breakdown
            val lobMap = policies.groupingBy { it.lineOfBusiness ?: "Unknown" }.eachCount()
            val lobBreakdown = lobMap.entries.sortedByDescending { it.value }
                .take(10).map { LobBreakdown(it.key, it.value) }

            // Compute top companies
            val coMap = policies.groupingBy { it.insuranceCompany ?: "Unknown" }.eachCount()
            val topCompanies = coMap.entries.sortedByDescending { it.value }
                .take(8).map { TopCompany(it.key, it.value) }

            // Book of business
            val activePremium = policies.sumOf { p ->
                (p.latestPremium ?: p.premium)?.toDoubleOrNull() ?: 0.0
            }
            val bookOfBusiness = Triple(policies.size, activePremium, 0.0)

            _state.update {
                it.copy(
                    isLoading = false,
                    cardStats = cardStats,
                    monthStats = monthStats,
                    recentClients = clients,
                    upcomingRenewals = renewals,
                    openActivities = openAct,
                    overdueActivities = overdueAct,
                    lobBreakdown = lobBreakdown,
                    topCompanies = topCompanies,
                    ytdEarnings = ytd,
                    bookOfBusiness = bookOfBusiness,
                    commercialApps = commercialApps,
                )
            }
        }
    }
}
```

### `feature/dashboard/DashboardScreen.kt` — Layout Overview

The dashboard is a vertical scrolling list of **cards**. Implement each as a separate `@Composable` function. Use `LazyColumn` as the root:

```kotlin
@Composable
fun DashboardScreen(
    viewModel: DashboardViewModel = hiltViewModel(),
    onLogout: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Dashboard") },
                subtitle = { Text(currentMonthLabel()) },
                actions = {
                    IconButton(onClick = onLogout) { Icon(Icons.AutoMirrored.Filled.Logout, "Logout") }
                }
            )
        }
    ) { padding ->
        if (state.isLoading && state.cardStats == null) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
        } else {
            LazyColumn(
                Modifier.padding(padding),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                item { KpiStatsCard(state.cardStats) }
                item { MonthlyPerformanceCard(state.monthStats) }
                item { UpcomingRenewalsCard(state.upcomingRenewals) }
                item { OpenActivitiesCard(state.openActivities) }
                item { OverdueActivitiesCard(state.overdueActivities) }
                item { RecentClientsCard(state.recentClients) }
                item { LobBreakdownCard(state.lobBreakdown) }
                item { TopInsurersCard(state.topCompanies) }
                item { YtdEarningsCard(state.ytdEarnings) }
                item { BookOfBusinessCard(state.bookOfBusiness) }
                item { CommercialAppsCard(state.commercialApps) }
            }
        }
    }
}
```

#### Card component specifications

**KpiStatsCard** — 2×2 grid of `ElevatedCard`:

- "Total Clients" → `cardStats.totalClients`, subtitle: "N active"
- "Active Policies" → `cardStats.activePolicies`, subtitle: "N total"
- "Open Activities" → `cardStats.openActivities`
- "Overdue" → `cardStats.overdueFollowups`, red tint if > 0, subtitle: "Requires attention" / "All caught up"

**MonthlyPerformanceCard** — 3 rows (New Business / Renewals / Total):

- Each row: label + `Premium: $X` + `Commission: $Y`
- Commission colors: new biz = green, renewals = blue, total = primary

**UpcomingRenewalsCard** — `LazyColumn` capped at 10 items:

- Row: policy number (bold) + LOB + expiry date + client name

**OpenActivitiesCard / OverdueActivitiesCard** — list of 8 items:

- Row: title + activity type + client + follow-up date (red if overdue)

**RecentClientsCard** — list of 5 items:

- Row: client name (link style) + city

**LobBreakdownCard** — sorted list: LOB name + count badge

**TopInsurersCard** — ranked list: rank number + insurer name + count

**YtdEarningsCard** — 3-row table (New Biz / Renewals / Total) × 3 columns (current year / prev year / delta %):

- Delta: `+X%` green / `-X%` red

**BookOfBusinessCard** — 3 KPI values in a row:

- Active Policies (count) · Total Premium ($) · Annual Commission ($ primary color)

**CommercialAppsCard** — list of 5 apps:

- Client name + application type + status chip (draft=grey, submitted=blue, completed=orange, bound=green)

---

## 10. Navigation

### `navigation/Screen.kt`

```kotlin
sealed class Screen(val route: String) {
    object ServerSettings : Screen("server_settings")
    object Login : Screen("login")
    object Dashboard : Screen("dashboard")
}
```

### `navigation/NavGraph.kt`

```kotlin
@Composable
fun NavGraph(
    navController: NavHostController = rememberNavController(),
    prefs: AppPreferences,
) {
    val isLoggedIn by prefs.isLoggedIn.collectAsStateWithLifecycle(false)
    val serverUrl by prefs.serverUrl.collectAsStateWithLifecycle("")

    val startDestination = when {
        serverUrl.isBlank() -> Screen.ServerSettings.route
        isLoggedIn          -> Screen.Dashboard.route
        else                -> Screen.Login.route
    }

    NavHost(navController = navController, startDestination = startDestination) {
        composable(Screen.ServerSettings.route) {
            ServerSettingsScreen(
                onBack = { navController.navigate(Screen.Login.route) }
            )
        }
        composable(Screen.Login.route) {
            LoginScreen(
                onLoginSuccess = { navController.navigate(Screen.Dashboard.route) { popUpTo(0) } },
                onServerSettings = { navController.navigate(Screen.ServerSettings.route) },
            )
        }
        composable(Screen.Dashboard.route) {
            DashboardScreen(
                onLogout = {
                    navController.navigate(Screen.Login.route) { popUpTo(0) }
                }
            )
        }
    }
}
```

---

## 11. `MainActivity.kt`

```kotlin
@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject lateinit var prefs: AppPreferences

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        setContent {
            InsureManagerTheme {
                Surface(color = MaterialTheme.colorScheme.background) {
                    NavGraph(prefs = prefs)
                }
            }
        }
    }
}
```

---

## 12. Required Backend Modifications

Make these two changes to `app/auth.py` before testing the Android app:

### 1. `login()` — add tokens to JSON body

Locate the `resp.set_data(jsonify({...}).get_data())` block in the `login()` function and add the two new keys:

```python
resp.set_data(jsonify({
    'user': user_data,
    'message': 'Login successful',
    'csrf_token': csrf,
    'access_token': access_token,      # ADD
    'refresh_token': refresh_token,    # ADD
}).get_data())
```

### 2. `refresh()` — add tokens to JSON body

Locate the `resp.set_data(...)` block in the `refresh()` function:

```python
resp.set_data(_json.dumps({
    'message': 'Token refreshed',
    'csrf_token': csrf,
    'access_token': new_access_token,      # ADD
    'refresh_token': new_refresh_token,    # ADD
}))
```

These changes are backward-compatible — the web frontend ignores these extra fields.

---

## 13. Implementation Order for the Agent

Complete these steps in order. Verify each compiles before moving to the next.

1. **Create Android project** — Empty Activity, Kotlin, Compose, min SDK 26, package `com.insuremanager.app`
2. **Add all dependencies** to `build.gradle.kts`; sync Gradle
3. **Apply backend modifications** (section 12) and run a quick test with `curl` or Postman
4. **Create `InsureManagerApp.kt`** with `@HiltAndroidApp`; annotate `MainActivity` with `@AndroidEntryPoint`
5. **Create DataStore module** — `AppPreferences.kt` + `DataStoreModule.kt`
6. **Create model files** — `AuthModels.kt` + `DashboardModels.kt`
7. **Create `ApiService.kt`**
8. **Create interceptors** — `DynamicBaseUrlInterceptor.kt` + `AuthInterceptor.kt`
9. **Create `NetworkModule.kt`** — wire OkHttp + Retrofit + ApiService
10. **Create server settings** — `ServerSettingsViewModel.kt` + `ServerSettingsScreen.kt`
11. **Create auth feature** — `AuthRepository.kt` + `LoginViewModel.kt` + `LoginScreen.kt`
12. **Create dashboard feature** — `DashboardRepository.kt` + `DashboardViewModel.kt` + `DashboardScreen.kt` + all card composables
13. **Create `NavGraph.kt`** and update `MainActivity.kt`
14. **Run on device/emulator**, configure the server URL in settings, and verify login → dashboard loads all cards

---

## 14. Notes & Caveats

- **Token storage**: `DataStore<Preferences>` is **not encrypted** by default. For production, wrap it with `EncryptedSharedPreferences` or use the `security-crypto` library. For initial development DataStore is sufficient.
- **Token refresh timing**: The current implementation does not auto-refresh in `AuthInterceptor`. For production, add a 401-retry loop in the interceptor that calls `AuthRepository.refreshToken()` and retries the original request.
- **No self-registration**: `POST /api/auth/register` returns 403. Users must be created by an admin in the web UI.
- **Forgot password**: `POST /api/auth/forgot-password` sends an email with a web link (not a deep link). Not required in Phase 1.
- **Rate limits**: Login is rate-limited to 20/minute. Do not hammer the endpoint in testing.
- **LOB Breakdown / Top Insurers / Book of Business**: All computed client-side from the `GET /api/policies` bulk fetch (same approach as the web dashboard).
- **YTD Earnings**: Requires multiple sequential calls to `GET /api/dashboard/stats?month=YYYY-MM`. Run them in parallel with `async/await` in the `coroutineScope`.
- **HTTPS**: In production the server runs behind HTTPS. During local development on the same network you can use `http://192.168.x.x:5000`. Add `android:usesCleartextTraffic="true"` to `AndroidManifest.xml` for local HTTP only — remove before production build.
