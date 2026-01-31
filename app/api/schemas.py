from marshmallow import Schema, fields, validate
from app.extensions import ma
import models


class ClientSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Client
        load_instance = True

    version = fields.Integer(dump_only=True, attribute='_version')

    customer_code = ma.auto_field(required=True)
    customer_type = ma.auto_field()
    name = ma.auto_field(required=True)
    first_name = ma.auto_field()
    last_name = ma.auto_field()
    first_name_2 = ma.auto_field()
    last_name_2 = ma.auto_field()
    company_name = ma.auto_field()
    contact = ma.auto_field()
    
    # New JSON fields (preferred)
    phones = fields.Raw()  # JSON array: [{"type":"primary","number":"555-1234"}]
    emails = fields.Raw()  # JSON array: [{"type":"primary","email":"test@example.com"}]
    
    # Helper properties for easy access
    primary_phone = fields.String(dump_only=True)
    primary_email = fields.String(dump_only=True)
    
    # Legacy fields (deprecated - keep for backward compatibility during transition)
    phone = ma.auto_field()
    email = ma.auto_field()
    
    address = ma.auto_field()
    address1 = ma.auto_field()
    address2 = ma.auto_field()
    city = ma.auto_field()
    province = ma.auto_field()
    postal_code = ma.auto_field()
    active = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class PolicySchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Policy
        load_instance = True

    id = ma.auto_field(dump_only=True)
    version = fields.Integer(dump_only=True, attribute='_version')
    client_customer_code = ma.auto_field(required=True)
    policy_number = ma.auto_field(required=True)
    line_of_business_id = ma.auto_field()
    line_of_business = fields.Method('get_line_of_business', dump_only=True)
    start_date = ma.auto_field(required=True)
    expiry_date = ma.auto_field()
    is_renewal = ma.auto_field()
    premium = ma.auto_field()
    latest_premium = ma.auto_field()
    is_active = ma.auto_field()
    commission_rate = ma.auto_field()
    statement_month = ma.auto_field()
    insurance_company_id = ma.auto_field()
    insurance_company = fields.Method('get_insurance_company', dump_only=True)
    actual_commission = ma.auto_field()
    has_commercial_coverage = fields.Method('get_has_commercial_coverage', dump_only=True)
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    
    def get_line_of_business(self, obj):
        """Get line of business name from relationship"""
        if obj.line_of_business_rel:
            return obj.line_of_business_rel.name
        return None
    
    def get_insurance_company(self, obj):
        """Get insurance company name from relationship"""
        if obj.insurance_company_rel:
            return obj.insurance_company_rel.name
        return None
    
    def get_has_commercial_coverage(self, obj):
        """Check if policy has commercial coverage"""
        return obj.has_commercial_coverage


class PolicyEventSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.PolicyEvent
        load_instance = True

    id = ma.auto_field(dump_only=True)
    policy_id = ma.auto_field(required=True)
    client_customer_code = ma.auto_field()
    transaction_type = ma.auto_field()
    start_date = ma.auto_field()
    expiry_date = ma.auto_field()
    transaction_date = ma.auto_field()
    premium = ma.auto_field()
    commission_rate = ma.auto_field()
    actual_commission = ma.auto_field()
    statement_month = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class InsuranceCompanySchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.InsuranceCompany
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True)
    address1 = ma.auto_field()
    address2 = ma.auto_field()
    city = ma.auto_field()
    province = ma.auto_field()
    postal_code = ma.auto_field()
    phone = ma.auto_field()
    emails = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)


class PolicyTypeSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Policy_Type
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True)
    commission_rate = ma.auto_field(required=True)
    raw_lobs = ma.auto_field()


class ContactSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Contact
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True)
    address1 = ma.auto_field()
    address2 = ma.auto_field()
    city = ma.auto_field()
    province = ma.auto_field()
    postal_code = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)


class TodoItemSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.TodoItem
        load_instance = True

    id = ma.auto_field(dump_only=True)
    note = ma.auto_field(required=True)
    description = ma.auto_field()
    follow_up_date = ma.auto_field()
    completed = ma.auto_field()
    completed_at = ma.auto_field()
    priority = ma.auto_field()
    category = ma.auto_field()
    client_customer_code = ma.auto_field()
    completed_by = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class UserSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.User
        load_instance = True

    id = ma.auto_field(dump_only=True)
    email = ma.auto_field(required=True)
    username = ma.auto_field()
    active = ma.auto_field()
    confirmed_at = ma.auto_field(dump_only=True)
    is_admin = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)


class BudgetSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Budget
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    category = ma.auto_field(required=True)
    tax_category_id = ma.auto_field()
    year = ma.auto_field(required=True)
    is_deductible = ma.auto_field()
    description = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class BudgetMonthSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.BudgetMonth
        load_instance = True

    id = ma.auto_field(dump_only=True)
    budget_id = ma.auto_field(dump_only=True)
    month = ma.auto_field(required=True)
    amount = ma.auto_field(required=True)
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class VehicleExpenseSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.VehicleExpense
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    year = ma.auto_field(required=True)
    vehicle_description = ma.auto_field()
    purchase_date = ma.auto_field()
    purchase_price = ma.auto_field()
    sale_date = ma.auto_field()
    sale_price = ma.auto_field()
    odometer_start = ma.auto_field()
    odometer_end = ma.auto_field()
    business_km = ma.auto_field()
    personal_km = ma.auto_field()
    cca_class = ma.auto_field()
    cca_rate = ma.auto_field()
    ucc_beginning = ma.auto_field()
    cca_claimed = ma.auto_field()
    ucc_ending = ma.auto_field()
    fuel = ma.auto_field()
    insurance = ma.auto_field()
    license_registration = ma.auto_field()
    maintenance_repairs = ma.auto_field()
    lease_payments = ma.auto_field()
    loan_interest = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class HomeOfficeExpenseSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.HomeOfficeExpense
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    year = ma.auto_field(required=True)
    home_type = ma.auto_field()
    total_square_feet = ma.auto_field()
    office_square_feet = ma.auto_field()
    rent = ma.auto_field()
    mortgage_interest = ma.auto_field()
    property_tax = ma.auto_field()
    home_insurance = ma.auto_field()
    electricity = ma.auto_field()
    heat = ma.auto_field()
    water = ma.auto_field()
    maintenance = ma.auto_field()
    other_expenses = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class DocumentTemplateSchema(ma.SQLAlchemySchema):
    """Schema for DocumentTemplate model"""
    class Meta:
        model = models.DocumentTemplate
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True)
    description = ma.auto_field()
    category = ma.auto_field()
    template_filename = ma.auto_field(required=True)
    template_path = ma.auto_field(required=True)
    file_size = ma.auto_field()
    uploaded_at = ma.auto_field(dump_only=True)
    uploaded_by = ma.auto_field()
    field_mappings = fields.Raw()  # JSON field
    custom_fields = fields.Raw()   # JSON field
    is_active = ma.auto_field()
    requires_policy = ma.auto_field()
    default_filename_pattern = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    version = ma.auto_field()


class DocumentGenerationLogSchema(ma.SQLAlchemySchema):
    """Schema for DocumentGenerationLog model"""
    class Meta:
        model = models.DocumentGenerationLog
        load_instance = True

    id = ma.auto_field(dump_only=True)
    template_id = ma.auto_field(required=True)
    document_id = ma.auto_field()
    client_customer_code = ma.auto_field()
    policy_id = ma.auto_field()
    generated_by = ma.auto_field(required=True)
    generated_at = ma.auto_field(dump_only=True)
    field_values_snapshot = fields.Raw()  # JSON field
    success = ma.auto_field()
    error_message = ma.auto_field()


# Note: Additional schemas should be created as needed based on actual model fields
# Refer to models.py for accurate field names before creating new schemas

