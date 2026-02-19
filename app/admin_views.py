from flask_admin.contrib.sqla import ModelView
from wtforms import PasswordField


class UserAdminView(ModelView):
    # hide password in list view; exclude from model edit/create forms
    column_list = ('id', 'email', 'username', 'active', 'confirmed_at', 'is_admin', 'created_at')
    column_searchable_list = ('email', 'username')
    column_filters = ('active', 'is_admin')
    form_excluded_columns = ('password', 'refresh_tokens')
    can_view_details = True

    def scaffold_form(self):
        form = super().scaffold_form()
        # provide a password field on create only (admin may choose to set it externally)
        form.password = PasswordField('Password')
        return form


class RoleAdminView(ModelView):
    column_list = ('id', 'name', 'description')
    form_excluded_columns = ()


class ClientAdminView(ModelView):
    column_list = ('customer_code', 'name', 'email', 'phone', 'active', 'created_at')
    column_searchable_list = ('customer_code', 'name', 'email', 'phone')
    column_filters = ('active',)
    form_excluded_columns = ('policies',)


class PolicyAdminView(ModelView):
    column_list = ('id', 'policy_number', 'client_customer_code', 'start_date', 'expiry_date', 'latest_premium', 'is_active')
    column_searchable_list = ('policy_number', 'client_customer_code')
    column_filters = ('is_active', 'start_date')
    form_excluded_columns = ('events', 'commercial_coverage')


class PolicyEventAdminView(ModelView):
    column_list = ('id', 'policy_id', 'client_customer_code', 'transaction_type', 'transaction_date', 'premium')
    column_searchable_list = ('policy_id', 'client_customer_code')
    column_filters = ('transaction_type', 'statement_month')


class InsuranceCompanyAdminView(ModelView):
    column_list = ('id', 'name', 'phone', 'created_at')
    column_searchable_list = ('name',)
    form_excluded_columns = ()


class LineOfBusinessAdminView(ModelView):
    column_list = ('id', 'name', 'commission_rate', 'raw_lobs', 'is_active')
    column_searchable_list = ('name',)
    column_filters = ('is_active',)
    form_excluded_columns = ()


class ContactAdminView(ModelView):
    column_list = ('id', 'name', 'city', 'province', 'created_at')
    column_searchable_list = ('name',)
    form_excluded_columns = ()


class TodoItemAdminView(ModelView):
    column_list = ('id', 'note', 'priority', 'category', 'follow_up_date', 'completed', 'client_customer_code')
    column_searchable_list = ('note', 'description', 'client_customer_code')
    column_filters = ('completed', 'priority', 'category')
    form_excluded_columns = ()


class BudgetAdminView(ModelView):
    column_list = ('id', 'user_id', 'category', 'tax_category_id', 'year', 'is_deductible')
    column_searchable_list = ('category', 'description')
    column_filters = ('is_deductible', 'year', 'tax_category_id')
    form_excluded_columns = ('user', 'monthly_amounts')


class PersonalInfoAdminView(ModelView):
    column_list = ('id', 'first_name', 'middle_name', 'last_name', 'business_name', 'email', 'phone', 'user_id')
    column_searchable_list = ('first_name', 'last_name', 'business_name', 'email')
    form_excluded_columns = ('user',)


class HomeOfficeSettingsAdminView(ModelView):
    column_list = ('id', 'total_rooms', 'office_rooms', 'user_id', 'updated_at')
    form_excluded_columns = ('user',)


class CommercialCoverageAdminView(ModelView):
    column_list = ('id', 'policy_id', 'description_of_operations', 'insurance_company_id')
    column_searchable_list = ('description_of_operations',)
    form_excluded_columns = ('policy', 'insurance_company_rel')


class ClientDocumentAdminView(ModelView):
    column_list = ('id', 'client_customer_code', 'policy_id', 'filename', 'certificate_holder_name', 'created_at')
    column_searchable_list = ('filename', 'original_filename', 'certificate_holder_name', 'client_customer_code')
    form_excluded_columns = ('client', 'policy')


class TaxCategoryAdminView(ModelView):
    column_list = ('id', 'value', 'label', 'category_group', 'is_active', 'display_order')
    column_searchable_list = ('value', 'label')
    column_filters = ('is_active', 'category_group')
    form_excluded_columns = ()


class TaxBracketAdminView(ModelView):
    column_list = ('id', 'year', 'jurisdiction', 'bracket_min', 'bracket_max', 'rate')
    column_filters = ('year', 'jurisdiction')
    form_excluded_columns = ()


class RefreshTokenAdminView(ModelView):
    column_list = ('id', 'user_id', 'issued_at', 'expires_at', 'revoked')
    column_filters = ('revoked',)
    form_excluded_columns = ('user',)


class BillingLedgerAdminView(ModelView):
    column_list = ('id', 'policy_id', 'entry_type', 'amount', 'entry_date',
                   'statement_month', 'insurance_company_id', 'reconciled', 'created_at')
    column_searchable_list = ('entry_type', 'notes')
    column_filters = ('entry_type', 'reconciled', 'entry_date', 'statement_month')
    column_default_sort = ('entry_date', True)
    can_create = False  # entries are created by the system, not manually
    form_excluded_columns = ('policy', 'policy_event_rel', 'insurance_company_rel')


class InsurerStatementAdminView(ModelView):
    column_list = ('id', 'insurance_company_id', 'statement_month', 'status',
                   'reported_commission', 'created_at', 'reconciled_at')
    column_searchable_list = ('statement_month', 'file_name')
    column_filters = ('status', 'statement_month', 'insurance_company_id')
    column_default_sort = ('statement_month', True)
    form_excluded_columns = ('items', 'insurance_company')


class StatementItemAdminView(ModelView):
    column_list = ('id', 'statement_id', 'raw_policy_number', 'raw_transaction_type',
                   'raw_commission', 'match_status', 'discrepancy_amount')
    column_searchable_list = ('raw_policy_number', 'raw_insured_name')
    column_filters = ('match_status', 'statement_id')
    can_create = False
    form_excluded_columns = ('statement', 'policy_rel', 'policy_event_rel', 'ledger_entry_rel')


def init_admin(app, admin_ext, db):
    # Import models lazily to ensure they are defined with the shared `db`
    import models as app_models

    admin_ext.init_app(app)

    # Auth
    admin_ext.add_view(UserAdminView(app_models.User, db.session, category='Auth'))
    admin_ext.add_view(RoleAdminView(app_models.Role, db.session, category='Auth'))
    admin_ext.add_view(RefreshTokenAdminView(app_models.RefreshToken, db.session, category='Auth'))
    
    # Core
    admin_ext.add_view(ClientAdminView(app_models.Client, db.session, category='Core'))
    admin_ext.add_view(PolicyAdminView(app_models.Policy, db.session, category='Core'))
    admin_ext.add_view(PolicyEventAdminView(app_models.PolicyEvent, db.session, category='Core'))
    admin_ext.add_view(TodoItemAdminView(app_models.TodoItem, db.session, category='Core'))
    admin_ext.add_view(ClientDocumentAdminView(app_models.ClientDocument, db.session, category='Core'))
    admin_ext.add_view(CommercialCoverageAdminView(app_models.CommercialCoverage, db.session, category='Core'))
    
    # Reference
    admin_ext.add_view(InsuranceCompanyAdminView(app_models.InsuranceCompany, db.session, category='Reference'))
    admin_ext.add_view(LineOfBusinessAdminView(app_models.LineOfBusiness, db.session, category='Reference'))
    admin_ext.add_view(ContactAdminView(app_models.Contact, db.session, category='Reference'))
    
    # Billing & Ledger
    admin_ext.add_view(BillingLedgerAdminView(app_models.BillingLedger, db.session, category='Billing'))
    admin_ext.add_view(InsurerStatementAdminView(app_models.InsurerStatement, db.session, category='Billing'))
    admin_ext.add_view(StatementItemAdminView(app_models.StatementItem, db.session, category='Billing'))
    
    # Tax & Budget
    admin_ext.add_view(BudgetAdminView(app_models.Budget, db.session, category='Tax & Budget'))
    admin_ext.add_view(TaxCategoryAdminView(app_models.TaxCategory, db.session, category='Tax & Budget'))
    admin_ext.add_view(TaxBracketAdminView(app_models.TaxBracket, db.session, category='Tax & Budget'))
    
    # User Profile
    admin_ext.add_view(PersonalInfoAdminView(app_models.PersonalInfo, db.session, category='User Profile'))
    admin_ext.add_view(HomeOfficeSettingsAdminView(app_models.HomeOfficeSettings, db.session, category='User Profile'))
