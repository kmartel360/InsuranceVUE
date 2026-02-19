# Insurance Client Management - Organizational Structure

## Commission Split Model

**Three-Level Structure:** Brokerage → Branch → User

**All splits are based on 100% of total commission.**

### Example:
- Premium: $2,000
- Commission Rate: 12.5%
- **Total Commission: $250** (this is the 100% base)

**Split Distribution:**
- Brokerage: 10% of $250 = **$25**
- Branch: 25% of $250 = **$62.50**
- User/Agent: 65% of $250 = **$162.50**
- **Total: $250** ✓

### Agreements:
1. **Brokerage-Branch Agreement**: Defines brokerage retention % (e.g., 10%)
2. **Branch-User Agreement**: Defines branch retention % (e.g., 25%) and user share % (e.g., 65%)
3. **All percentages must sum to 100%**

### Variations:
- Different branches can have different splits
- Different users can have different splits (e.g., 65% for NBS, 50% for RWL)
- Insurance companies can override commission rates per policy type
- Commission structures can be transaction-type specific

---

// =============================================================================
// COMMISSION STRUCTURES
// =============================================================================

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct CommissionStructure {
    pub id: i32,
    pub name: String,
    pub code: String,
    pub description: Option<String>,
    
    // Three-way split (must sum to 100%)
    pub brokerage_percentage: Decimal,  // e.g., 10.00
    pub branch_percentage: Decimal,      // e.g., 25.00
    pub user_percentage: Decimal,        // e.g., 65.00
    
    pub is_active: bool,
    pub is_default: bool,
    pub transaction_types: Option<String>, // Comma-separated transaction types (e.g., "NBS" or "RWL,RII,REW")
    pub user_id: Option<i32>, // Links to specific producer/agent (user-specific structure)
    pub branch_id: Option<i32>, // Links to specific branch (branch-specific structure)
    pub notes: Option<String>,
    pub effective_date: Option<NaiveDate>,
    pub end_date: Option<NaiveDate>,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

// REMOVED: CommissionSplit table - not needed with fixed three-way split

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct CommissionCalculation {
    pub id: i32,
    pub policy_event_id: Option<i32>,
    pub policy_id: i32,
    pub commission_structure_id: i32,
    
    // Calculation inputs
    pub premium: Decimal,
    pub commission_rate: Decimal,
    pub total_commission: Decimal,  // premium × commission_rate (the 100% base)
    
    // Three-way split (based on total_commission)
    pub brokerage_amount: Decimal,  // = total_commission × brokerage_percentage
    pub branch_amount: Decimal,     // = total_commission × branch_percentage
    pub user_amount: Decimal,       // = total_commission × user_percentage (agent/producer)
    
    // Audit
    pub calculated_at: DateTime<Utc>,
    pub calculated_by: Option<i32>,
    pub notes: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct CompanyCommissionAgreement {
    pub id: i32,
    pub insurance_company_id: i32,
    pub policy_type_id: i32,
    pub transaction_types: String,
    pub commission_rate: Decimal,
    pub criteria: Json<serde_json::Value>,
    pub commission_structure_id: Option<i32>,
    pub effective_date: NaiveDate,
    pub end_date: Option<NaiveDate>,
    pub priority: i32,
    pub notes: Option<String>,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub created_by: Option<i32>,
}

// =============================================================================
// ENUMS
// =============================================================================

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum UserLevel {
    Corporate,  // Works at brokerage level
    Branch,     // Works at specific branch
    Agent,      // Produces business
}

impl From<String> for UserLevel {
    fn from(s: String) -> Self {
        match s.to_lowercase().as_str() {
            "corporate" => UserLevel::Corporate,
            "agent" => UserLevel::Agent,
            _ => UserLevel::Branch,
        }
    }
}

impl ToString for UserLevel {
    fn to_string(&self) -> String {
        match self {
            UserLevel::Corporate => "corporate".to_string(),
            UserLevel::Branch => "branch".to_string(),
            UserLevel::Agent => "agent".to_string(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum BranchType {
    Standard,
    Satellite,
    Franchise,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum AccessType {
    Full,
    ReadOnly,
    Limited,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum EmploymentType {
    FullTime,
    PartTime,
    Contractor,
    Franchise,
}

// =============================================================================
// ORGANIZATIONAL STRUCTURE
// =============================================================================

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct Brokerage {
    pub id: i32,
    pub name: String,
    pub legal_name: Option<String>,
    pub tax_id: Option<String>,
    
    // Address
    pub address_line1: Option<String>,
    pub address_line2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub country: String,
    
    // Contact
    pub phone: Option<String>,
    pub email: Option<String>,
    pub website: Option<String>,
    
    // Branding
    pub logo_url: Option<String>,
    pub primary_color: Option<String>,
    
    pub default_commission_structure_id: Option<i32>,
    pub settings: Json<serde_json::Value>,
    pub is_active: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct Branch {
    pub id: i32,
    pub brokerage_id: i32,
    pub office_code: String,
    pub name: String,
    
    // Address
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    
    // Contact
    pub phone: Option<String>,
    pub email: Option<String>,
    
    // Management
    pub manager_user_id: Option<i32>,
    pub commission_structure_id: Option<i32>,
    
    // Organizational
    pub branch_type: String,
    pub parent_branch_id: Option<i32>,
    pub cost_center_code: Option<String>,
    pub region: Option<String>,
    
    // Financial
    pub separate_accounting: bool,
    pub bank_account: Option<String>,
    
    // Operations
    pub operating_hours: Option<Json<serde_json::Value>>,
    
    // Performance tracking
    pub target_monthly_revenue: Option<Decimal>,
    pub target_monthly_policies: Option<i32>,
    
    pub is_active: bool,
    pub created_at: NaiveDate,
    pub updated_at: NaiveDate,
}

// Type alias for backward compatibility
pub type Office = Branch;

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct UserBranchAccess {
    pub id: i32,
    pub user_id: i32,
    pub branch_id: i32,
    pub access_type: String,
    pub can_create_policies: bool,
    pub can_edit_policies: bool,
    pub can_view_commissions: bool,
    pub granted_at: DateTime<Utc>,
    pub granted_by: Option<i32>,
}

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct BranchCommissionAgreement {
    pub id: i32,
    pub branch_id: i32,
    pub commission_structure_id: i32,  // Links to CommissionStructure with the three percentages
    pub effective_date: NaiveDate,
    pub end_date: Option<NaiveDate>,
    pub notes: Option<String>,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct OrganizationalAuditLog {
    pub id: i32,
    pub entity_type: String,
    pub entity_id: i32,
    pub action: String,
    pub changes: Option<Json<serde_json::Value>>,
    pub performed_by: Option<i32>,
    pub performed_at: DateTime<Utc>,
    pub ip_address: Option<String>,
    pub notes: Option<String>,
}

// =============================================================================
// AUTHENTICATION & USER MANAGEMENT
// =============================================================================

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct User {
    pub id: i32,
    pub email: String,
    pub username: Option<String>,
    pub password: String, // Hashed password
    pub active: bool,
    pub confirmed_at: Option<DateTime<Utc>>,
    pub fs_uniquifier: Option<String>,
    pub is_admin: bool,
    pub office_id: Option<i32>, // FK to branches (formerly offices)
    pub brokerage_id: i32,
    pub created_at: NaiveDate,
    
    // User classification
    pub user_level: Option<String>,  // 'corporate', 'branch', 'agent'
    pub department: Option<String>,  // For corporate users
    
    // Employment details
    pub employment_type: Option<String>,
    pub hire_date: Option<NaiveDate>,
    pub termination_date: Option<NaiveDate>,
    pub employee_number: Option<String>,
    
    // Reporting structure
    pub reports_to_user_id: Option<i32>,
    
    // Licensing (for agents)
    pub license_number: Option<String>,
    pub license_expiry: Option<NaiveDate>,
    pub license_province: Option<String>,
    
    // Compensation
    pub base_salary: Option<Decimal>,
    pub default_commission_structure_id: Option<i32>,
    
    // Permissions
    pub can_manage_branches: bool,
    pub can_view_all_clients: bool,
    pub accessible_branch_ids: Option<Vec<i32>>,
    
    // Performance
    pub monthly_target_policies: Option<i32>,
    pub monthly_target_revenue: Option<Decimal>,
}

// DEPRECATED: Use Branch instead (kept for backward compatibility)
// This struct redirects to Branch which matches the renamed 'branches' table

#[derive(Debug, Clone, Serialize, Deserialize, FromRow)]
pub struct Role {
    pub id: i32,
    pub name: String,
    pub description: Option<String>,
}