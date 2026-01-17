-- PostgreSQL DDL Commands
-- Generated from models.py


CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	operator VARCHAR(128) NOT NULL, 
	operation VARCHAR(64) NOT NULL, 
	entity_type VARCHAR(64) NOT NULL, 
	entity_id VARCHAR(128) NOT NULL, 
	changes TEXT, 
	note TEXT, 
	timestamp TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
)

;


CREATE TABLE client (
	customer_code VARCHAR(6) NOT NULL, 
	customer_type VARCHAR(16), 
	name VARCHAR(128) NOT NULL, 
	first_name VARCHAR(64), 
	last_name VARCHAR(64), 
	first_name_2 VARCHAR(64), 
	last_name_2 VARCHAR(64), 
	company_name VARCHAR(128), 
	contact VARCHAR(128), 
	phone VARCHAR(64), 
	email VARCHAR(256), 
	address VARCHAR(512), 
	address1 VARCHAR(256), 
	address2 VARCHAR(256), 
	city VARCHAR(128), 
	province VARCHAR(64), 
	postal_code VARCHAR(32), 
	active BOOLEAN, 
	created_at DATE, 
	updated_at DATE, 
	_version INTEGER NOT NULL, 
	PRIMARY KEY (customer_code), 
	CONSTRAINT chk_customer_code_digits CHECK (length(customer_code) = 6 AND customer_code >= '000000' AND customer_code <= '999999')
)

;


CREATE TABLE contacts (
	id SERIAL NOT NULL, 
	name VARCHAR(256) NOT NULL, 
	address1 VARCHAR(512), 
	address2 VARCHAR(512), 
	city VARCHAR(128), 
	province VARCHAR(64), 
	postal_code VARCHAR(32), 
	created_at DATE, 
	PRIMARY KEY (id)
)

;


CREATE TABLE document_categories (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	description TEXT, 
	category_type VARCHAR(50) NOT NULL, 
	requires_policy BOOLEAN, 
	sort_order INTEGER, 
	is_active BOOLEAN, 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;


CREATE TABLE document_templates (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	description TEXT, 
	category VARCHAR(100), 
	template_filename VARCHAR(255) NOT NULL, 
	template_path TEXT NOT NULL, 
	file_size INTEGER, 
	uploaded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	uploaded_by VARCHAR(128), 
	field_mappings TEXT NOT NULL, 
	custom_fields TEXT, 
	is_active BOOLEAN NOT NULL, 
	requires_policy BOOLEAN NOT NULL, 
	default_filename_pattern VARCHAR(255), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	version INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;


CREATE TABLE email_template (
	id SERIAL NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	subject VARCHAR(256) NOT NULL, 
	body TEXT NOT NULL, 
	is_system BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	updated_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
)

;


CREATE TABLE insurance_company (
	id SERIAL NOT NULL, 
	name VARCHAR(256) NOT NULL, 
	address1 VARCHAR(512), 
	address2 VARCHAR(512), 
	city VARCHAR(128), 
	province VARCHAR(64), 
	postal_code VARCHAR(32), 
	phone VARCHAR(32), 
	emails JSON, 
	created_at DATE, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;


CREATE TABLE policy_type (
	id SERIAL NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	commission_rate NUMERIC(5, 4) NOT NULL, 
	raw_lobs VARCHAR(512), 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;


CREATE TABLE roles (
	id SERIAL NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	description VARCHAR(255), 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;


CREATE TABLE system_settings (
	id SERIAL NOT NULL, 
	key VARCHAR(128) NOT NULL, 
	value TEXT, 
	value_type VARCHAR(32) NOT NULL, 
	category VARCHAR(64) NOT NULL, 
	description VARCHAR(512), 
	is_editable BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	updated_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
)

;


CREATE TABLE tax_bracket (
	id SERIAL NOT NULL, 
	year INTEGER NOT NULL, 
	jurisdiction VARCHAR(32) NOT NULL, 
	bracket_min NUMERIC(12, 2) NOT NULL, 
	bracket_max NUMERIC(12, 2), 
	rate NUMERIC(5, 4) NOT NULL, 
	basic_personal_amount NUMERIC(12, 2), 
	lowest_rate NUMERIC(5, 4), 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_tax_bracket UNIQUE (year, jurisdiction, bracket_min)
)

;


CREATE TABLE tax_category (
	id SERIAL NOT NULL, 
	value VARCHAR(64) NOT NULL, 
	label VARCHAR(256) NOT NULL, 
	category_group VARCHAR(64), 
	is_active BOOLEAN, 
	display_order INTEGER, 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id)
)

;


CREATE TABLE users (
	id SERIAL NOT NULL, 
	email VARCHAR(256) NOT NULL, 
	username VARCHAR(128), 
	password VARCHAR(255) NOT NULL, 
	active BOOLEAN, 
	confirmed_at TIMESTAMP WITHOUT TIME ZONE, 
	fs_uniquifier VARCHAR(255), 
	is_admin BOOLEAN, 
	created_at DATE, 
	PRIMARY KEY (id), 
	UNIQUE (username), 
	UNIQUE (fs_uniquifier)
)

;


CREATE TABLE budget (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	category VARCHAR(128) NOT NULL, 
	tax_category_id INTEGER, 
	year INTEGER NOT NULL, 
	is_deductible BOOLEAN, 
	description VARCHAR(256), 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(tax_category_id) REFERENCES tax_category (id)
)

;


CREATE TABLE home_office_expense (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	year INTEGER NOT NULL, 
	home_type VARCHAR(32), 
	total_square_feet NUMERIC(10, 2), 
	office_square_feet NUMERIC(10, 2), 
	rent NUMERIC(12, 2), 
	mortgage_interest NUMERIC(12, 2), 
	property_tax NUMERIC(12, 2), 
	home_insurance NUMERIC(12, 2), 
	electricity NUMERIC(12, 2), 
	heat NUMERIC(12, 2), 
	water NUMERIC(12, 2), 
	maintenance NUMERIC(12, 2), 
	other_expenses NUMERIC(12, 2), 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_home_office_user_year UNIQUE (user_id, year), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE home_office_settings (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	total_rooms NUMERIC(5, 2) NOT NULL, 
	office_rooms NUMERIC(5, 2) NOT NULL, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE personal_info (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	full_name VARCHAR(256), 
	business_name VARCHAR(256), 
	email VARCHAR(256), 
	phone VARCHAR(64), 
	address VARCHAR(512), 
	city VARCHAR(128), 
	province VARCHAR(64), 
	postal_code VARCHAR(16), 
	country VARCHAR(64), 
	timezone VARCHAR(128), 
	has_spouse BOOLEAN, 
	num_dependent_children INTEGER, 
	tax_installments_2024 NUMERIC(10, 2), 
	tax_installments_2025 NUMERIC(10, 2), 
	tax_installments_2026 NUMERIC(10, 2), 
	updated_at DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE policy (
	id SERIAL NOT NULL, 
	client_customer_code VARCHAR(6) NOT NULL, 
	policy_number VARCHAR(64) NOT NULL, 
	line_of_business_id INTEGER, 
	start_date DATE NOT NULL, 
	expiry_date DATE, 
	is_renewal BOOLEAN, 
	premium NUMERIC(12, 2), 
	latest_premium NUMERIC(12, 2), 
	is_active BOOLEAN, 
	commission_rate NUMERIC(5, 4), 
	statement_month DATE, 
	created_at DATE, 
	updated_at DATE, 
	_version INTEGER NOT NULL, 
	insurance_company_id INTEGER, 
	actual_commission NUMERIC(12, 2), 
	events_json JSON, 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_customer_code) REFERENCES client (customer_code), 
	FOREIGN KEY(line_of_business_id) REFERENCES policy_type (id), 
	FOREIGN KEY(insurance_company_id) REFERENCES insurance_company (id)
)

;


CREATE TABLE referral (
	id SERIAL NOT NULL, 
	referrer_customer_code VARCHAR(10), 
	prospect_name VARCHAR(256) NOT NULL, 
	prospect_phone VARCHAR(32), 
	prospect_email VARCHAR(256), 
	status VARCHAR(32) NOT NULL, 
	notes TEXT, 
	created_at DATE NOT NULL, 
	updated_at DATE NOT NULL, 
	converted_customer_code VARCHAR(10), 
	PRIMARY KEY (id), 
	FOREIGN KEY(referrer_customer_code) REFERENCES client (customer_code), 
	FOREIGN KEY(converted_customer_code) REFERENCES client (customer_code)
)

;


CREATE TABLE refresh_tokens (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(128) NOT NULL, 
	issued_at DATE, 
	expires_at DATE, 
	revoked BOOLEAN, 
	replaced_by INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (token_hash), 
	FOREIGN KEY(replaced_by) REFERENCES refresh_tokens (id)
)

;


CREATE TABLE roles_users (
	user_id INTEGER NOT NULL, 
	role_id INTEGER NOT NULL, 
	PRIMARY KEY (user_id, role_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id)
)

;


CREATE TABLE tax_profile (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	year INTEGER NOT NULL, 
	marital_status VARCHAR(32), 
	spouse_income NUMERIC(12, 2), 
	number_of_children INTEGER, 
	children_under_7 INTEGER, 
	vehicle_business_percent NUMERIC(5, 2), 
	home_office_business_percent NUMERIC(5, 2), 
	advertising NUMERIC(12, 2), 
	insurance NUMERIC(12, 2), 
	interest_bank_charges NUMERIC(12, 2), 
	professional_fees NUMERIC(12, 2), 
	office_expenses NUMERIC(12, 2), 
	supplies NUMERIC(12, 2), 
	meals_entertainment NUMERIC(12, 2), 
	rent NUMERIC(12, 2), 
	salaries_wages NUMERIC(12, 2), 
	telephone_utilities NUMERIC(12, 2), 
	travel NUMERIC(12, 2), 
	other_expenses NUMERIC(12, 2), 
	cca NUMERIC(12, 2), 
	vehicle_fuel NUMERIC(12, 2), 
	vehicle_license NUMERIC(12, 2), 
	vehicle_maintenance NUMERIC(12, 2), 
	rrsp_contributions NUMERIC(12, 2), 
	childcare_expenses NUMERIC(12, 2), 
	medical_expenses NUMERIC(12, 2), 
	tuition_fees NUMERIC(12, 2), 
	other_income NUMERIC(12, 2), 
	tax_installments_paid NUMERIC(12, 2), 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_tax_profile_user_year UNIQUE (user_id, year), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE todo_items (
	id SERIAL NOT NULL, 
	note TEXT NOT NULL, 
	description TEXT, 
	follow_up_date DATE, 
	completed BOOLEAN, 
	completed_at DATE, 
	reminder_sent BOOLEAN, 
	created_at DATE, 
	updated_at DATE, 
	priority VARCHAR(16) NOT NULL, 
	category VARCHAR(32) NOT NULL, 
	client_customer_code VARCHAR(6), 
	completed_by VARCHAR(128), 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_customer_code) REFERENCES client (customer_code)
)

;


CREATE TABLE vehicle_expense (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	year INTEGER NOT NULL, 
	vehicle_description VARCHAR(256), 
	purchase_date DATE, 
	purchase_price NUMERIC(12, 2), 
	sale_date DATE, 
	sale_price NUMERIC(12, 2), 
	odometer_start INTEGER, 
	odometer_end INTEGER, 
	business_km INTEGER, 
	personal_km INTEGER, 
	cca_class VARCHAR(16), 
	cca_rate NUMERIC(5, 4), 
	ucc_beginning NUMERIC(12, 2), 
	cca_claimed NUMERIC(12, 2), 
	ucc_ending NUMERIC(12, 2), 
	fuel NUMERIC(12, 2), 
	insurance NUMERIC(12, 2), 
	license_registration NUMERIC(12, 2), 
	maintenance_repairs NUMERIC(12, 2), 
	lease_payments NUMERIC(12, 2), 
	loan_interest NUMERIC(12, 2), 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_vehicle_user_year_desc UNIQUE (user_id, year, vehicle_description), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE budget_month (
	id SERIAL NOT NULL, 
	budget_id INTEGER NOT NULL, 
	month INTEGER NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	notes VARCHAR(512), 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_budget_month_budget_month UNIQUE (budget_id, month), 
	FOREIGN KEY(budget_id) REFERENCES budget (id) ON DELETE CASCADE
)

;


CREATE TABLE client_document (
	id SERIAL NOT NULL, 
	client_customer_code VARCHAR(6) NOT NULL, 
	policy_id INTEGER, 
	filename VARCHAR(512) NOT NULL, 
	original_filename VARCHAR(512), 
	certificate_holder_name VARCHAR(256), 
	certificate_holder_id VARCHAR(64), 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	updated_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_customer_code) REFERENCES client (customer_code), 
	FOREIGN KEY(policy_id) REFERENCES policy (id)
)

;


CREATE TABLE commercial_coverage (
	id SERIAL NOT NULL, 
	policy_id INTEGER NOT NULL, 
	liability_data JSON, 
	property_data JSON, 
	additional_coverages JSON, 
	custom_coverages JSON, 
	description_of_operations VARCHAR(512), 
	insurance_company_id INTEGER, 
	created_at DATE, 
	updated_at DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(policy_id) REFERENCES policy (id), 
	FOREIGN KEY(insurance_company_id) REFERENCES insurance_company (id)
)

;


CREATE TABLE documents (
	id SERIAL NOT NULL, 
	client_customer_code VARCHAR(6), 
	policy_id INTEGER, 
	user_id INTEGER, 
	tax_category_id INTEGER, 
	expense_date DATE, 
	expense_amount NUMERIC(10, 2), 
	template_id INTEGER, 
	document_category_id INTEGER NOT NULL, 
	document_type VARCHAR(50) NOT NULL, 
	filename VARCHAR(255) NOT NULL, 
	stored_filename VARCHAR(255) NOT NULL, 
	file_path TEXT NOT NULL, 
	file_size INTEGER, 
	mime_type VARCHAR(100), 
	uploaded_by VARCHAR(128), 
	uploaded_at DATE NOT NULL, 
	notes TEXT, 
	metadata_json TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_customer_code) REFERENCES client (customer_code) ON DELETE CASCADE, 
	FOREIGN KEY(policy_id) REFERENCES policy (id) ON DELETE SET NULL, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(tax_category_id) REFERENCES tax_category (id), 
	FOREIGN KEY(template_id) REFERENCES document_templates (id) ON DELETE SET NULL, 
	FOREIGN KEY(document_category_id) REFERENCES document_categories (id)
)

;


CREATE TABLE policy_event (
	id SERIAL NOT NULL, 
	policy_id INTEGER NOT NULL, 
	client_customer_code VARCHAR(6), 
	policy_number VARCHAR(64), 
	transaction_type VARCHAR(32), 
	start_date DATE, 
	expiry_date DATE, 
	transaction_date DATE, 
	line_of_business_id INTEGER, 
	insurance_company_id INTEGER, 
	premium NUMERIC(12, 2), 
	commission_rate NUMERIC(5, 4), 
	actual_commission NUMERIC(12, 2), 
	statement_month VARCHAR(7), 
	created_at DATE, 
	updated_at DATE, 
	deleted_at DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(policy_id) REFERENCES policy (id), 
	FOREIGN KEY(client_customer_code) REFERENCES client (customer_code), 
	FOREIGN KEY(line_of_business_id) REFERENCES policy_type (id), 
	FOREIGN KEY(insurance_company_id) REFERENCES insurance_company (id)
)

;


CREATE TABLE document_generation_log (
	id SERIAL NOT NULL, 
	template_id INTEGER NOT NULL, 
	document_id INTEGER, 
	client_customer_code VARCHAR(6), 
	policy_id INTEGER, 
	generated_by VARCHAR(128), 
	generated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	field_values_snapshot TEXT, 
	success BOOLEAN NOT NULL, 
	error_message TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(template_id) REFERENCES document_templates (id), 
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE SET NULL
)

;


-- Alembic version table (if needed)

CREATE TABLE IF NOT EXISTS alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);


-- To mark migrations as complete, run:
-- INSERT INTO alembic_version (version_num) VALUES ('head');
