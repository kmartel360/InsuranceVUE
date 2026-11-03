--
-- PostgreSQL database dump
--

\restrict utCAfxOuOtF2EKtV3y76tOhzUJbzSds6fkhbmMnkWaaJialtqCLQ2fcauAwgCwY

-- Dumped from database version 18.6 (Debian 18.6-1.pgdg13+2)
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: public; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA public;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: account; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.account (
    customer_code character varying(6) NOT NULL,
    customer_type character varying(16),
    name character varying(128) NOT NULL,
    contact character varying(128),
    address1 character varying(256),
    address2 character varying(256),
    city character varying(128),
    province character varying(64),
    postal_code character varying(32),
    active boolean,
    created_at date,
    updated_at date,
    _version integer NOT NULL,
    phones json,
    emails json,
    brokerage_id integer,
    branch_id integer,
    writing_user_id integer,
    notes text,
    is_prospect boolean DEFAULT false NOT NULL,
    lifecycle_status character varying(32),
    source character varying(64),
    prospect_stage character varying(64),
    converted_from_prospect_id integer,
    do_not_solicit boolean DEFAULT false NOT NULL,
    follow_up_date date,
    estimated_annual_premium numeric(12,2),
    CONSTRAINT chk_customer_code_digits CHECK (((length((customer_code)::text) = 6) AND ((customer_code)::text >= '000000'::text) AND ((customer_code)::text <= '999999'::text)))
);


--
-- Name: account_member_links; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.account_member_links (
    id integer NOT NULL,
    customer_code character varying(6) NOT NULL,
    member_id integer NOT NULL,
    relationship character varying(64),
    is_primary boolean NOT NULL,
    end_date date,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    member_type character varying(16) DEFAULT 'contact'::character varying NOT NULL
);


--
-- Name: account_member_links_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.account_member_links_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: account_member_links_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.account_member_links_id_seq OWNED BY public.account_member_links.id;


--
-- Name: account_members; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.account_members (
    id integer NOT NULL,
    relationship character varying(64),
    first_name character varying(64),
    last_name character varying(64),
    dob date,
    phones json,
    emails json,
    is_primary boolean DEFAULT false NOT NULL,
    notes text,
    google_contact_id integer,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    addresses json DEFAULT '[]'::json,
    company_name character varying(128)
);


--
-- Name: account_members_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.account_members_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: account_members_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.account_members_id_seq OWNED BY public.account_members.id;


--
-- Name: additional_interests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.additional_interests (
    id integer NOT NULL,
    name character varying(256) NOT NULL,
    address1 character varying(512),
    address2 character varying(512),
    city character varying(128),
    province character varying(64),
    postal_code character varying(32),
    created_at date
);


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    id integer NOT NULL,
    operator character varying(128) NOT NULL,
    operation character varying(64) NOT NULL,
    entity_type character varying(64) NOT NULL,
    entity_id character varying(128) NOT NULL,
    changes text,
    note text,
    "timestamp" timestamp without time zone NOT NULL
);


--
-- Name: audit_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.audit_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: audit_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.audit_logs_id_seq OWNED BY public.audit_logs.id;


--
-- Name: auto_change_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auto_change_log (
    id integer NOT NULL,
    auto_policy_id integer NOT NULL,
    effective_date date NOT NULL,
    change_types json,
    before_state json,
    after_state json,
    change_summary json,
    notes text,
    requested_by character varying(255),
    change_document_id integer,
    linked_policy_event_id integer,
    created_at timestamp without time zone NOT NULL,
    premium_change numeric(10,2),
    premium_type character varying(20),
    premium_notes text
);


--
-- Name: auto_change_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.auto_change_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: auto_change_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.auto_change_log_id_seq OWNED BY public.auto_change_log.id;


--
-- Name: auto_driver; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auto_driver (
    id integer NOT NULL,
    auto_policy_id integer NOT NULL,
    first_name character varying(100) NOT NULL,
    last_name character varying(100) NOT NULL,
    date_of_birth date,
    gender character varying(16),
    marital_status character varying(20),
    licence_number character varying(20),
    licence_province character varying(5) DEFAULT 'ON'::character varying,
    licence_class character varying(10),
    g1_date date,
    g2_date date,
    g_date date,
    drivers_training boolean DEFAULT false NOT NULL,
    years_licensed integer,
    role character varying(20),
    principal_vehicle_id integer,
    added_date date NOT NULL,
    removed_date date,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    convictions json,
    claims json,
    lapses json,
    occupation character varying(100),
    relationship character varying(50),
    retired boolean DEFAULT false NOT NULL,
    continuously_insured_since date,
    current_company_since date,
    current_carrier character varying(255),
    created_in_change_log_id integer,
    removed_in_change_log_id integer,
    member_id integer NOT NULL
);


--
-- Name: auto_driver_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.auto_driver_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: auto_driver_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.auto_driver_id_seq OWNED BY public.auto_driver.id;


--
-- Name: auto_policy; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auto_policy (
    id integer NOT NULL,
    policy_number character varying(64) NOT NULL,
    insured_name character varying(255) NOT NULL,
    insurer_name character varying(255),
    broker_name character varying(255),
    broker_branch character varying(100),
    start_date date NOT NULL,
    expiry_date date,
    premium numeric(12,2),
    policy_status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    notes text,
    linked_policy_id integer,
    client_customer_code character varying(6),
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    insurance_company_id integer,
    branch_id integer,
    _version integer DEFAULT 1 NOT NULL
);


--
-- Name: auto_policy_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.auto_policy_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: auto_policy_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.auto_policy_id_seq OWNED BY public.auto_policy.id;


--
-- Name: auto_vehicle; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auto_vehicle (
    id integer NOT NULL,
    auto_policy_id integer NOT NULL,
    vehicle_uuid character varying(36) NOT NULL,
    year integer NOT NULL,
    make character varying(100) NOT NULL,
    model character varying(100) NOT NULL,
    "trim" character varying(100),
    vin character varying(17),
    plate character varying(15),
    use_code character varying(20),
    annual_km integer,
    purchase_price numeric(12,2),
    lienholder_name character varying(255),
    lienholder_address character varying(255),
    lienholder_postal character varying(10),
    added_date date NOT NULL,
    removed_date date,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    class_rating character varying(10),
    liability_star character varying(5),
    collision_star character varying(5),
    quoted_premium numeric(12,2),
    km_one_way integer,
    ownership character varying(20),
    is_commercial boolean DEFAULT false NOT NULL,
    use_class integer,
    pleasure_pct numeric(5,2),
    business_pct numeric(5,2),
    normal_radius integer,
    max_radius integer,
    gvw integer,
    purchase_date date,
    purchase_condition character varying(10),
    km_at_purchase integer,
    lienholder_city character varying(100),
    lienholder_province character varying(50),
    created_in_change_log_id integer,
    removed_in_change_log_id integer
);


--
-- Name: auto_vehicle_coverage; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auto_vehicle_coverage (
    id integer NOT NULL,
    auto_vehicle_id integer NOT NULL,
    coverage_code character varying(30) NOT NULL,
    limit_amount numeric(12,2),
    deductible numeric(10,2),
    is_waived boolean DEFAULT false NOT NULL,
    endorsements json,
    notes text,
    created_in_change_log_id integer,
    superseded_in_change_log_id integer
);


--
-- Name: auto_vehicle_coverage_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.auto_vehicle_coverage_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: auto_vehicle_coverage_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.auto_vehicle_coverage_id_seq OWNED BY public.auto_vehicle_coverage.id;


--
-- Name: auto_vehicle_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.auto_vehicle_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: auto_vehicle_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.auto_vehicle_id_seq OWNED BY public.auto_vehicle.id;


--
-- Name: billing_ledger; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.billing_ledger (
    id integer NOT NULL,
    policy_id integer NOT NULL,
    policy_event_id integer,
    insurance_company_id integer,
    entry_type character varying(30) NOT NULL,
    amount numeric(12,2) NOT NULL,
    entry_date date NOT NULL,
    statement_month character varying(7),
    reconciled boolean DEFAULT false NOT NULL,
    notes character varying(512),
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by integer
);


--
-- Name: billing_ledger_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.billing_ledger_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: billing_ledger_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.billing_ledger_id_seq OWNED BY public.billing_ledger.id;


--
-- Name: branches; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.branches (
    id integer NOT NULL,
    brokerage_id integer NOT NULL,
    office_code character varying(20) NOT NULL,
    name character varying(255) NOT NULL,
    address1 character varying(255),
    address2 character varying(255),
    city character varying(100),
    province character varying(2),
    postal_code character varying(10),
    phone character varying(20),
    email character varying(255),
    manager_user_id integer,
    commission_structure_id integer,
    branch_type character varying(20) DEFAULT 'standard'::character varying NOT NULL,
    parent_branch_id integer,
    cost_center_code character varying(50),
    region character varying(100),
    separate_accounting boolean DEFAULT false NOT NULL,
    bank_account character varying(100),
    operating_hours json,
    target_monthly_revenue numeric(12,2),
    target_monthly_policies integer,
    is_active boolean DEFAULT true NOT NULL,
    created_at date NOT NULL,
    updated_at date NOT NULL
);


--
-- Name: branches_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.branches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: branches_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.branches_id_seq OWNED BY public.branches.id;


--
-- Name: brokerage_branch_agreements; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.brokerage_branch_agreements (
    id integer NOT NULL,
    brokerage_id integer NOT NULL,
    branch_id integer NOT NULL,
    transaction_type character varying(10) NOT NULL,
    brokerage_percentage numeric(5,2) NOT NULL,
    effective_date date,
    end_date date,
    is_active boolean DEFAULT true NOT NULL,
    notes character varying(512),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by integer
);


--
-- Name: brokerage_branch_agreements_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.brokerage_branch_agreements_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: brokerage_branch_agreements_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.brokerage_branch_agreements_id_seq OWNED BY public.brokerage_branch_agreements.id;


--
-- Name: brokerages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.brokerages (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    legal_name character varying(255),
    tax_id character varying(50),
    address_line1 character varying(255),
    address_line2 character varying(255),
    city character varying(100),
    province character varying(2),
    postal_code character varying(10),
    country character varying(2) DEFAULT 'CA'::character varying NOT NULL,
    phone character varying(20),
    email character varying(255),
    website character varying(255),
    logo_url character varying(500),
    primary_color character varying(7),
    default_commission_structure_id integer,
    settings json,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: brokerages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.brokerages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: brokerages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.brokerages_id_seq OWNED BY public.brokerages.id;


--
-- Name: budget; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.budget (
    id integer NOT NULL,
    user_id integer NOT NULL,
    category character varying(128) NOT NULL,
    tax_category_id integer,
    year integer NOT NULL,
    is_deductible boolean,
    description character varying(256),
    created_at date,
    updated_at date,
    budget_type character varying(16) DEFAULT 'expense'::character varying NOT NULL,
    budget_group character varying(64)
);


--
-- Name: budget_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.budget_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: budget_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.budget_id_seq OWNED BY public.budget.id;


--
-- Name: budget_month; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.budget_month (
    id integer NOT NULL,
    budget_id integer NOT NULL,
    month integer NOT NULL,
    amount numeric(12,2) NOT NULL,
    notes character varying(512),
    created_at date,
    updated_at date,
    actual_amount numeric(12,2)
);


--
-- Name: budget_month_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.budget_month_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: budget_month_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.budget_month_id_seq OWNED BY public.budget_month.id;


--
-- Name: client_activities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.client_activities (
    id integer NOT NULL,
    activity_type character varying(32) NOT NULL,
    source character varying(16) NOT NULL,
    title character varying(256) NOT NULL,
    description text,
    status character varying(16) NOT NULL,
    priority character varying(16) NOT NULL,
    client_customer_code character varying(6) NOT NULL,
    related_policy_id integer,
    related_document_id integer,
    created_by_user_id integer,
    assigned_to_user_id integer,
    closed_at timestamp without time zone,
    closed_by_user_id integer,
    follow_up_date date,
    reminder_sent boolean DEFAULT false,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone,
    notes text
);


--
-- Name: client_activities_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.client_activities_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: client_activities_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.client_activities_id_seq OWNED BY public.client_activities.id;


--
-- Name: client_document; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.client_document (
    id integer NOT NULL,
    client_customer_code character varying(6) NOT NULL,
    policy_id integer,
    filename character varying(512) NOT NULL,
    original_filename character varying(512),
    certificate_holder_name character varying(256),
    certificate_holder_id character varying(64),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


--
-- Name: client_document_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.client_document_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: client_document_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.client_document_id_seq OWNED BY public.client_document.id;


--
-- Name: commapp_document_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commapp_document_templates (
    id integer NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    category character varying(100),
    file_path character varying(500) NOT NULL,
    file_size integer,
    mime_type character varying(100),
    version integer,
    is_active boolean,
    parent_template_id integer,
    placeholder_count integer,
    placeholders json,
    uploaded_by character varying(100),
    uploaded_at timestamp without time zone,
    updated_at timestamp without time zone,
    template_type character varying(20) DEFAULT 'docx'::character varying
);


--
-- Name: commapp_document_templates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commapp_document_templates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commapp_document_templates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commapp_document_templates_id_seq OWNED BY public.commapp_document_templates.id;


--
-- Name: commapp_form_components; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commapp_form_components (
    id integer NOT NULL,
    code character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    section_type character varying(50),
    vue_component_name character varying(200),
    field_schema json NOT NULL,
    placeholder_map json,
    usage_count integer,
    used_in_components json,
    icon character varying(50),
    default_props json,
    is_active boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    display_label character varying(200),
    category character varying(100)
);


--
-- Name: commapp_signoff_library; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commapp_signoff_library (
    id integer NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    category character varying(100) NOT NULL,
    stored_path text NOT NULL,
    original_filename character varying(255) NOT NULL,
    placeholders json,
    is_active boolean DEFAULT true NOT NULL,
    order_priority integer DEFAULT 0 NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL
);


--
-- Name: commapp_signoff_library_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commapp_signoff_library_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commapp_signoff_library_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commapp_signoff_library_id_seq OWNED BY public.commapp_signoff_library.id;


--
-- Name: commercial_coverage_change_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commercial_coverage_change_log (
    id integer NOT NULL,
    coverage_id integer NOT NULL,
    effective_date date NOT NULL,
    change_types json,
    before_state json,
    after_state json,
    change_summary json,
    notes text,
    requested_by character varying(255),
    change_document_id integer,
    linked_policy_event_id integer,
    created_at timestamp without time zone NOT NULL
);


--
-- Name: commercial_coverage_change_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commercial_coverage_change_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commercial_coverage_change_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commercial_coverage_change_log_id_seq OWNED BY public.commercial_coverage_change_log.id;


--
-- Name: commercial_policy_coverage; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commercial_policy_coverage (
    id integer NOT NULL,
    policy_id integer,
    client_customer_code character varying(6),
    status character varying(20) DEFAULT 'draft'::character varying NOT NULL,
    description_of_operations character varying(512),
    construction_type character varying(100),
    year_built integer,
    square_footage integer,
    number_of_employees integer,
    occupancy_type character varying(100),
    sprinklered boolean,
    insurance_company_id integer,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    application_type_id integer,
    attached_specialty_steps json,
    coverage_data json,
    _version integer DEFAULT 1 NOT NULL
);


--
-- Name: commercial_policy_coverage_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commercial_policy_coverage_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commercial_policy_coverage_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commercial_policy_coverage_id_seq OWNED BY public.commercial_policy_coverage.id;


--
-- Name: commercial_policy_coverage_location; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commercial_policy_coverage_location (
    id integer NOT NULL,
    coverage_id integer NOT NULL,
    order_position integer DEFAULT 0 NOT NULL,
    address_line1 character varying(255),
    city character varying(100),
    province character varying(50),
    postal_code character varying(10),
    broad_form_all_risk boolean DEFAULT false,
    named_perils boolean DEFAULT false,
    actual_cash_value boolean DEFAULT false,
    replacement_cost boolean DEFAULT false,
    delete_same_site_clause boolean DEFAULT false,
    sewer_backup boolean DEFAULT false,
    flood boolean DEFAULT false,
    earthquake boolean DEFAULT false,
    blanket_coverage boolean DEFAULT false,
    stated_amount_waiver boolean DEFAULT false,
    bylaws boolean DEFAULT false,
    extension_endorsement boolean DEFAULT false,
    building_coverage boolean DEFAULT false,
    building_deductible numeric(12,2),
    building_coinsurance character varying(10),
    building_limit numeric(12,2),
    contents_coverage boolean DEFAULT false,
    contents_deductible numeric(12,2),
    equipment_limit numeric(12,2),
    tenants_improvements_limit numeric(12,2),
    stock_acv_limit numeric(12,2),
    customers_goods_limit numeric(12,2),
    contents_total numeric(12,2),
    condo_coverage boolean DEFAULT false,
    condo_a_deductible numeric(12,2),
    condo_a_limit numeric(12,2),
    condo_b_deductible numeric(12,2),
    condo_b_limit numeric(12,2),
    condo_c_deductible numeric(12,2),
    condo_c_limit numeric(12,2),
    edp_coverage boolean DEFAULT false,
    edp_deductible numeric(12,2),
    edp_limit numeric(12,2),
    off_premises_laptops boolean DEFAULT false,
    number_of_laptops integer,
    laptop_value numeric(12,2),
    sign_floater boolean DEFAULT false,
    sign_floater_deductible numeric(12,2),
    sign_floater_limit numeric(12,2),
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL
);


--
-- Name: commercial_policy_coverage_location_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commercial_policy_coverage_location_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commercial_policy_coverage_location_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commercial_policy_coverage_location_id_seq OWNED BY public.commercial_policy_coverage_location.id;


--
-- Name: commission_allocations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commission_allocations (
    id integer NOT NULL,
    transaction_id integer NOT NULL,
    recipient_type character varying(20) NOT NULL,
    recipient_id integer,
    percentage numeric(5,2) NOT NULL,
    amount numeric(12,2) NOT NULL,
    allow_chargeback boolean DEFAULT true NOT NULL,
    agreement_snapshot json,
    calculated_at timestamp without time zone DEFAULT now() NOT NULL,
    calculated_by integer,
    notes text
);


--
-- Name: commission_allocations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commission_allocations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commission_allocations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commission_allocations_id_seq OWNED BY public.commission_allocations.id;


--
-- Name: commission_calculations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commission_calculations (
    id integer NOT NULL,
    policy_event_id integer,
    policy_id integer NOT NULL,
    commission_structure_id integer,
    premium numeric(12,2) NOT NULL,
    commission_rate numeric(5,4) NOT NULL,
    total_commission numeric(12,2) NOT NULL,
    brokerage_amount numeric(12,2) NOT NULL,
    branch_amount numeric(12,2) NOT NULL,
    user_amount numeric(12,2) NOT NULL,
    override_reason text,
    calculated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    calculated_by integer,
    notes text
);


--
-- Name: commission_calculations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commission_calculations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commission_calculations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commission_calculations_id_seq OWNED BY public.commission_calculations.id;


--
-- Name: commission_company_agreements; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commission_company_agreements (
    id integer NOT NULL,
    insurance_company_id integer NOT NULL,
    line_of_business_id integer NOT NULL,
    transaction_types character varying(100),
    commission_rate numeric(5,4) NOT NULL,
    criteria json,
    commission_structure_id integer,
    effective_date date NOT NULL,
    end_date date,
    priority integer DEFAULT 0 NOT NULL,
    notes text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by integer,
    label character varying(100)
);


--
-- Name: commission_company_agreements_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commission_company_agreements_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commission_company_agreements_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commission_company_agreements_id_seq OWNED BY public.commission_company_agreements.id;


--
-- Name: commission_structures; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.commission_structures (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    code character varying(50) NOT NULL,
    description text,
    brokerage_percentage numeric(5,2) NOT NULL,
    branch_percentage numeric(5,2) NOT NULL,
    user_percentage numeric(5,2) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    is_default boolean DEFAULT false NOT NULL,
    transaction_types character varying(100),
    user_id integer,
    branch_id integer,
    notes text,
    effective_date date,
    end_date date,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by integer,
    CONSTRAINT ck_commission_structure_total_100 CHECK ((((brokerage_percentage + branch_percentage) + user_percentage) = 100.00))
);


--
-- Name: commission_structures_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.commission_structures_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: commission_structures_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.commission_structures_id_seq OWNED BY public.commission_structures.id;


--
-- Name: component_library_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.component_library_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: component_library_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.component_library_id_seq OWNED BY public.commapp_form_components.id;


--
-- Name: contacts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.contacts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: contacts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.contacts_id_seq OWNED BY public.additional_interests.id;


--
-- Name: coverage_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.coverage_templates (
    id integer NOT NULL,
    code character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    template_id integer,
    enabled_components json NOT NULL,
    required_components json,
    optional_components json,
    available_coverages json,
    default_coverages json,
    step_order json,
    section_config json,
    is_active boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    category character varying(100),
    is_default boolean DEFAULT false NOT NULL
);


--
-- Name: coverage_templates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.coverage_templates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: coverage_templates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.coverage_templates_id_seq OWNED BY public.coverage_templates.id;


--
-- Name: debt; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.debt (
    id integer NOT NULL,
    user_id integer NOT NULL,
    name character varying(128) NOT NULL,
    debt_type character varying(32) DEFAULT 'credit_card'::character varying NOT NULL,
    balance numeric(12,2) NOT NULL,
    interest_rate numeric(6,4) NOT NULL,
    minimum_payment numeric(12,2) NOT NULL,
    credit_limit numeric(12,2),
    notes character varying(512),
    is_active boolean DEFAULT true NOT NULL,
    created_at date DEFAULT CURRENT_DATE,
    updated_at date DEFAULT CURRENT_DATE
);


--
-- Name: debt_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.debt_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: debt_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.debt_id_seq OWNED BY public.debt.id;


--
-- Name: document_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_categories (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    description text,
    category_type character varying(50) NOT NULL,
    requires_policy boolean,
    sort_order integer,
    is_active boolean,
    created_at date,
    updated_at date
);


--
-- Name: document_categories_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_categories_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_categories_id_seq OWNED BY public.document_categories.id;


--
-- Name: document_generation_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_generation_log (
    id integer NOT NULL,
    template_id integer NOT NULL,
    document_id integer,
    client_customer_code character varying(6),
    policy_id integer,
    generated_by character varying(128),
    generated_at timestamp without time zone NOT NULL,
    field_values_snapshot text,
    success boolean NOT NULL,
    error_message text
);


--
-- Name: document_generation_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_generation_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_generation_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_generation_log_id_seq OWNED BY public.document_generation_log.id;


--
-- Name: document_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_templates (
    id integer NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    category character varying(100),
    template_filename character varying(255) NOT NULL,
    template_path text NOT NULL,
    file_size integer,
    uploaded_at timestamp without time zone NOT NULL,
    uploaded_by character varying(128),
    is_active boolean NOT NULL,
    requires_policy boolean NOT NULL,
    default_filename_pattern character varying(255),
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    version integer NOT NULL,
    show_coverages boolean DEFAULT false NOT NULL,
    show_certificate_holder boolean DEFAULT false NOT NULL,
    show_named_insured boolean DEFAULT false NOT NULL,
    template_type character varying(20) DEFAULT 'docx'::character varying NOT NULL,
    policy_type character varying(50),
    template_purpose character varying(50),
    field_mappings json NOT NULL,
    coverage_template_id integer
);


--
-- Name: document_templates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_templates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_templates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_templates_id_seq OWNED BY public.document_templates.id;


--
-- Name: documents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.documents (
    id integer NOT NULL,
    client_customer_code character varying(6),
    policy_id integer,
    user_id integer,
    tax_category_id integer,
    expense_date date,
    expense_amount numeric(10,2),
    template_id integer,
    document_category_id integer NOT NULL,
    document_type character varying(50) NOT NULL,
    filename character varying(255) NOT NULL,
    stored_filename character varying(255) NOT NULL,
    file_path text NOT NULL,
    file_size integer,
    mime_type character varying(100),
    uploaded_by character varying(128),
    uploaded_at date NOT NULL,
    notes text,
    metadata_json text,
    pdf_version_path text,
    pdf_version_filename character varying(255),
    pdf_generated_at timestamp without time zone
);


--
-- Name: documents_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.documents_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: documents_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.documents_id_seq OWNED BY public.documents.id;


--
-- Name: earnings_adjustment; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.earnings_adjustment (
    id integer NOT NULL,
    payment_month character varying(7) NOT NULL,
    amount numeric(14,2) NOT NULL,
    description character varying(500),
    created_by character varying(200),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


--
-- Name: earnings_adjustment_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.earnings_adjustment_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: earnings_adjustment_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.earnings_adjustment_id_seq OWNED BY public.earnings_adjustment.id;


--
-- Name: email_template; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_template (
    id integer NOT NULL,
    key character varying(64) NOT NULL,
    name character varying(128) NOT NULL,
    subject character varying(256) NOT NULL,
    body text NOT NULL,
    is_system boolean DEFAULT false NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: email_template_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.email_template_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: email_template_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.email_template_id_seq OWNED BY public.email_template.id;


--
-- Name: google_contact; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.google_contact (
    id integer NOT NULL,
    user_id integer NOT NULL,
    google_resource_name character varying(256) NOT NULL,
    display_name character varying(256),
    given_name character varying(128),
    family_name character varying(128),
    organization character varying(256),
    photo_url character varying(512),
    emails json,
    phone_numbers json,
    synced_at timestamp without time zone,
    match_status character varying(32) DEFAULT 'pending'::character varying NOT NULL,
    match_score double precision,
    matched_client_id character varying(6),
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    google_address1 character varying(256),
    google_city character varying(128),
    google_province character varying(64),
    google_postal_code character varying(32),
    best_candidate_id character varying(6),
    matched_member_id integer,
    google_dob date,
    matched_insurance_company_id integer
);


--
-- Name: google_contact_clients; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.google_contact_clients (
    id integer NOT NULL,
    google_contact_id integer NOT NULL,
    customer_code character varying(6) NOT NULL,
    label character varying(64),
    created_at timestamp without time zone NOT NULL
);


--
-- Name: google_contact_clients_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.google_contact_clients_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: google_contact_clients_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.google_contact_clients_id_seq OWNED BY public.google_contact_clients.id;


--
-- Name: google_contact_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.google_contact_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: google_contact_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.google_contact_id_seq OWNED BY public.google_contact.id;


--
-- Name: home_office_expense; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.home_office_expense (
    id integer NOT NULL,
    user_id integer NOT NULL,
    year integer NOT NULL,
    home_type character varying(32),
    total_square_feet numeric(10,2),
    office_square_feet numeric(10,2),
    rent numeric(12,2),
    mortgage_interest numeric(12,2),
    property_tax numeric(12,2),
    home_insurance numeric(12,2),
    electricity numeric(12,2),
    heat numeric(12,2),
    water numeric(12,2),
    maintenance numeric(12,2),
    other_expenses numeric(12,2),
    created_at date,
    updated_at date
);


--
-- Name: home_office_expense_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.home_office_expense_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: home_office_expense_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.home_office_expense_id_seq OWNED BY public.home_office_expense.id;


--
-- Name: home_office_settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.home_office_settings (
    id integer NOT NULL,
    user_id integer,
    total_rooms numeric(5,2) NOT NULL,
    office_rooms numeric(5,2) NOT NULL,
    updated_at date
);


--
-- Name: home_office_settings_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.home_office_settings_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: home_office_settings_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.home_office_settings_id_seq OWNED BY public.home_office_settings.id;


--
-- Name: home_policy; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.home_policy (
    id integer NOT NULL,
    policy_number character varying(64) NOT NULL,
    insured_name character varying(255) NOT NULL,
    insurer_name character varying(255),
    insurance_company_id integer,
    broker_name character varying(255),
    broker_branch character varying(100),
    start_date date NOT NULL,
    expiry_date date,
    premium numeric(12,2),
    policy_status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    notes text,
    linked_policy_id integer,
    client_customer_code character varying(6),
    branch_id integer,
    _version integer DEFAULT 1 NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL
);


--
-- Name: home_policy_change_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.home_policy_change_log (
    id integer NOT NULL,
    effective_date date NOT NULL,
    before_state json,
    after_state json,
    change_summary json,
    notes text,
    requested_by character varying(255),
    premium_change numeric(10,2),
    premium_type character varying(20),
    premium_notes text,
    change_document_id integer,
    linked_policy_event_id integer,
    created_at timestamp without time zone NOT NULL,
    home_policy_id integer NOT NULL
);


--
-- Name: home_policy_change_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.home_policy_change_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: home_policy_change_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.home_policy_change_log_id_seq OWNED BY public.home_policy_change_log.id;


--
-- Name: home_policy_details; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.home_policy_details (
    id integer NOT NULL,
    policy_type character varying(20) NOT NULL,
    risk_address character varying(256),
    risk_city character varying(100),
    risk_province character varying(2) DEFAULT 'ON'::character varying,
    risk_postal_code character varying(10),
    year_built integer,
    construction_type character varying(50),
    roof_type character varying(50),
    roof_year integer,
    square_footage integer,
    num_stories integer,
    occupancy_type character varying(30),
    dwelling_limit numeric(12,2),
    detached_structures numeric(12,2),
    improvements_limit numeric(12,2),
    loss_assessment numeric(12,2),
    unit_owners_protection boolean,
    contents_limit numeric(12,2),
    contents_deductible numeric(10,2),
    liability_limit numeric(12,2),
    additional_living numeric(12,2),
    all_risk_contents boolean DEFAULT false NOT NULL,
    all_peril_deductible numeric(10,2),
    mortgagee_name character varying(255),
    mortgagee_address character varying(255),
    endorsements json,
    created_at date DEFAULT CURRENT_DATE,
    updated_at date DEFAULT CURRENT_DATE,
    home_policy_id integer NOT NULL
);


--
-- Name: home_policy_details_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.home_policy_details_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: home_policy_details_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.home_policy_details_id_seq OWNED BY public.home_policy_details.id;


--
-- Name: home_policy_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.home_policy_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: home_policy_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.home_policy_id_seq OWNED BY public.home_policy.id;


--
-- Name: insurance_company; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.insurance_company (
    id integer NOT NULL,
    name character varying(256) NOT NULL,
    address1 character varying(512),
    address2 character varying(512),
    city character varying(128),
    province character varying(64),
    postal_code character varying(32),
    phone character varying(32),
    emails json,
    created_at date,
    phones json,
    google_contact_id integer
);


--
-- Name: insurance_company_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.insurance_company_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: insurance_company_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.insurance_company_id_seq OWNED BY public.insurance_company.id;


--
-- Name: insurer_statements; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.insurer_statements (
    id integer NOT NULL,
    insurance_company_id integer NOT NULL,
    statement_month character varying(7) NOT NULL,
    statement_date date,
    reported_premium numeric(14,2),
    reported_commission numeric(14,2),
    status character varying(20) DEFAULT 'uploaded'::character varying NOT NULL,
    file_name character varying(255),
    notes text,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    uploaded_by integer,
    reconciled_at timestamp without time zone,
    reconciled_by integer
);


--
-- Name: insurer_statements_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.insurer_statements_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: insurer_statements_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.insurer_statements_id_seq OWNED BY public.insurer_statements.id;


--
-- Name: marketing_automation; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.marketing_automation (
    id integer NOT NULL,
    name character varying(128) NOT NULL,
    trigger_type character varying(32) NOT NULL,
    config json NOT NULL,
    email_template_id integer,
    segment_id integer,
    is_active boolean NOT NULL,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


--
-- Name: marketing_automation_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.marketing_automation_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: marketing_automation_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.marketing_automation_id_seq OWNED BY public.marketing_automation.id;


--
-- Name: marketing_automation_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.marketing_automation_log (
    id integer NOT NULL,
    automation_id integer NOT NULL,
    client_customer_code character varying(6),
    policy_id integer,
    trigger_date date NOT NULL,
    email_send_id integer,
    status character varying(20) NOT NULL,
    created_at timestamp without time zone
);


--
-- Name: marketing_automation_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.marketing_automation_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: marketing_automation_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.marketing_automation_log_id_seq OWNED BY public.marketing_automation_log.id;


--
-- Name: marketing_campaign; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.marketing_campaign (
    id integer NOT NULL,
    name character varying(256) NOT NULL,
    segment_id integer,
    email_template_id integer,
    subject_override character varying(256),
    status character varying(20) NOT NULL,
    scheduled_at timestamp without time zone,
    sent_at timestamp without time zone,
    total_recipients integer,
    total_sent integer,
    total_failed integer,
    created_by_user_id integer,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


--
-- Name: marketing_campaign_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.marketing_campaign_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: marketing_campaign_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.marketing_campaign_id_seq OWNED BY public.marketing_campaign.id;


--
-- Name: marketing_email_send; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.marketing_email_send (
    id integer NOT NULL,
    campaign_id integer,
    automation_id integer,
    client_customer_code character varying(6),
    email_address character varying(256) NOT NULL,
    subject character varying(256) NOT NULL,
    status character varying(20) NOT NULL,
    error_message text,
    sent_at timestamp without time zone,
    created_at timestamp without time zone,
    body text,
    sent_by character varying(256)
);


--
-- Name: marketing_email_send_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.marketing_email_send_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: marketing_email_send_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.marketing_email_send_id_seq OWNED BY public.marketing_email_send.id;


--
-- Name: marketing_segment; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.marketing_segment (
    id integer NOT NULL,
    name character varying(128) NOT NULL,
    description text,
    filters json NOT NULL,
    is_system boolean NOT NULL,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


--
-- Name: marketing_segment_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.marketing_segment_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: marketing_segment_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.marketing_segment_id_seq OWNED BY public.marketing_segment.id;


--
-- Name: member_relationship_types; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.member_relationship_types (
    id integer NOT NULL,
    code character varying(64) NOT NULL,
    label character varying(128) NOT NULL,
    member_type character varying(16) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    sort_order integer DEFAULT 0 NOT NULL
);


--
-- Name: member_relationship_types_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.member_relationship_types_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: member_relationship_types_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.member_relationship_types_id_seq OWNED BY public.member_relationship_types.id;


--
-- Name: personal_info; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.personal_info (
    id integer NOT NULL,
    user_id integer,
    business_name character varying(256),
    email character varying(256),
    phone character varying(64),
    address character varying(512),
    city character varying(128),
    province character varying(64),
    postal_code character varying(16),
    country character varying(64),
    timezone character varying(128),
    has_spouse boolean,
    num_dependent_children integer,
    tax_installments_2024 numeric(10,2),
    tax_installments_2025 numeric(10,2),
    tax_installments_2026 numeric(10,2),
    updated_at date,
    first_name character varying(128),
    middle_name character varying(128),
    last_name character varying(128)
);


--
-- Name: personal_info_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.personal_info_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: personal_info_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.personal_info_id_seq OWNED BY public.personal_info.id;


--
-- Name: policy; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.policy (
    id integer CONSTRAINT policy_identity_id_not_null NOT NULL,
    client_customer_code character varying(6) CONSTRAINT policy_identity_client_customer_code_not_null NOT NULL,
    current_term_id integer,
    created_at timestamp without time zone,
    policy_number character varying(64),
    insurance_company_id integer,
    line_of_business_id integer,
    policy_status character varying(20),
    is_active boolean,
    branch_id integer,
    writing_user_id integer
);


--
-- Name: policy_term; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.policy_term (
    id integer CONSTRAINT policy_id_not_null NOT NULL,
    client_customer_code character varying(6) CONSTRAINT policy_client_customer_code_not_null NOT NULL,
    policy_number character varying(64) CONSTRAINT policy_policy_number_not_null NOT NULL,
    line_of_business_id integer,
    start_date date CONSTRAINT policy_start_date_not_null NOT NULL,
    expiry_date date,
    is_renewal boolean,
    premium numeric(12,2),
    latest_premium numeric(12,2),
    is_active boolean,
    commission_rate numeric(5,4),
    last_statement_date date,
    created_at date,
    updated_at date,
    _version integer CONSTRAINT policy__version_not_null NOT NULL,
    insurance_company_id integer,
    actual_commission numeric(12,2),
    events_json json,
    branch_id integer,
    writing_user_id integer,
    servicing_user_id integer,
    commission_agreement_id integer,
    billing_type character varying(20) DEFAULT 'company_bill'::character varying CONSTRAINT policy_billing_type_not_null NOT NULL,
    policy_status character varying(20) DEFAULT 'active'::character varying CONSTRAINT policy_policy_status_not_null NOT NULL,
    cancellation_date date,
    term_type character varying(10),
    issued_at timestamp without time zone,
    renewal_status character varying(20) DEFAULT 'pending'::character varying CONSTRAINT policy_renewal_status_not_null NOT NULL,
    auto_policy_id integer,
    mailing_same_as_account boolean DEFAULT true CONSTRAINT policy_mailing_same_as_account_not_null NOT NULL,
    mailing_address1 character varying(256),
    mailing_address2 character varying(256),
    mailing_city character varying(128),
    mailing_province character varying(64),
    mailing_postal_code character varying(32),
    risk_same_as_mailing boolean DEFAULT true CONSTRAINT policy_risk_same_as_mailing_not_null NOT NULL,
    risk_address1 character varying(256),
    risk_address2 character varying(256),
    risk_city character varying(128),
    risk_province character varying(64),
    risk_postal_code character varying(32),
    policy_id integer CONSTRAINT policy_policy_identity_id_not_null NOT NULL,
    term_sequence integer,
    home_policy_id integer
);


--
-- Name: policy_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.policy_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: policy_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.policy_id_seq OWNED BY public.policy_term.id;


--
-- Name: policy_identity_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.policy_identity_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: policy_identity_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.policy_identity_id_seq OWNED BY public.policy.id;


--
-- Name: policy_insureds; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.policy_insureds (
    id integer NOT NULL,
    policy_id integer NOT NULL,
    member_id integer NOT NULL,
    role character varying(32) DEFAULT 'named_insured'::character varying NOT NULL
);


--
-- Name: policy_insureds_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.policy_insureds_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: policy_insureds_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.policy_insureds_id_seq OWNED BY public.policy_insureds.id;


--
-- Name: policy_transactions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.policy_transactions (
    id integer NOT NULL,
    policy_id integer NOT NULL,
    client_customer_code character varying(6),
    policy_number character varying(64),
    transaction_type character varying(32) NOT NULL,
    transaction_category character varying(20),
    transaction_date date,
    start_date date,
    expiry_date date,
    premium numeric(12,2),
    commission_rate numeric(5,4),
    gross_commission numeric(12,2),
    actual_commission numeric(12,2),
    statement_date date,
    statement_month character varying(7),
    status character varying(20) DEFAULT 'confirmed'::character varying NOT NULL,
    line_of_business_id integer,
    insurance_company_id integer,
    commission_agreement_id integer,
    branch_id integer,
    writing_user_id integer,
    processed_by_user_id integer,
    notes text,
    deleted_at date,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    reconciled boolean DEFAULT false NOT NULL,
    reconciled_at timestamp without time zone,
    reconciled_by integer
);


--
-- Name: policy_transactions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.policy_transactions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: policy_transactions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.policy_transactions_id_seq OWNED BY public.policy_transactions.id;


--
-- Name: policy_type; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.policy_type (
    id integer NOT NULL,
    name character varying(128) NOT NULL,
    commission_rate numeric(5,4),
    raw_lobs character varying(512),
    is_active boolean DEFAULT true NOT NULL,
    business_segment character varying(20),
    coverage_type character varying(20),
    coverage_template_id integer
);


--
-- Name: policy_type_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.policy_type_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: policy_type_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.policy_type_id_seq OWNED BY public.policy_type.id;


--
-- Name: referral; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.referral (
    id integer NOT NULL,
    referrer_customer_code character varying(10),
    prospect_name character varying(256) NOT NULL,
    prospect_phone character varying(32),
    prospect_email character varying(256),
    status character varying(32) NOT NULL,
    notes text,
    created_at date NOT NULL,
    updated_at date NOT NULL,
    converted_customer_code character varying(10)
);


--
-- Name: referral_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.referral_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: referral_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.referral_id_seq OWNED BY public.referral.id;


--
-- Name: refresh_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.refresh_tokens (
    id integer NOT NULL,
    user_id integer NOT NULL,
    issued_at timestamp without time zone NOT NULL,
    expires_at timestamp without time zone NOT NULL,
    revoked boolean NOT NULL,
    jti character varying(36) NOT NULL
);


--
-- Name: refresh_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.refresh_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: refresh_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.refresh_tokens_id_seq OWNED BY public.refresh_tokens.id;


--
-- Name: roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.roles (
    id integer NOT NULL,
    name character varying(80) NOT NULL,
    description character varying(255)
);


--
-- Name: roles_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.roles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: roles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.roles_id_seq OWNED BY public.roles.id;


--
-- Name: roles_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.roles_users (
    user_id integer NOT NULL,
    role_id integer NOT NULL
);


--
-- Name: sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sessions (
    id integer NOT NULL,
    session_id character varying(255),
    data bytea,
    expiry timestamp without time zone
);


--
-- Name: sessions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sessions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sessions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sessions_id_seq OWNED BY public.sessions.id;


--
-- Name: short_rate_cancellation_table; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.short_rate_cancellation_table (
    id integer NOT NULL,
    insurance_company_id integer NOT NULL,
    line_of_business_id integer,
    name character varying(200) NOT NULL,
    table_type character varying(32) NOT NULL,
    tiers json NOT NULL,
    is_active boolean NOT NULL,
    notes text,
    created_at timestamp without time zone
);


--
-- Name: short_rate_cancellation_table_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.short_rate_cancellation_table_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: short_rate_cancellation_table_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.short_rate_cancellation_table_id_seq OWNED BY public.short_rate_cancellation_table.id;


--
-- Name: statement_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.statement_items (
    id integer NOT NULL,
    statement_id integer NOT NULL,
    raw_policy_number character varying(64) NOT NULL,
    raw_transaction_type character varying(32),
    raw_premium numeric(12,2),
    raw_commission_rate numeric(5,4),
    raw_commission numeric(12,2) NOT NULL,
    raw_insured_name character varying(256),
    policy_id integer,
    policy_event_id integer,
    match_status character varying(20) DEFAULT 'unmatched'::character varying NOT NULL,
    discrepancy_amount numeric(12,2),
    ledger_entry_id integer,
    notes character varying(512),
    created_at timestamp without time zone DEFAULT now() NOT NULL
);


--
-- Name: statement_items_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.statement_items_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: statement_items_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.statement_items_id_seq OWNED BY public.statement_items.id;


--
-- Name: system_settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.system_settings (
    id integer NOT NULL,
    key character varying(128) NOT NULL,
    value text,
    value_type character varying(32) NOT NULL,
    category character varying(64) NOT NULL,
    description character varying(512),
    is_editable boolean NOT NULL,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


--
-- Name: system_settings_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.system_settings_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: system_settings_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.system_settings_id_seq OWNED BY public.system_settings.id;


--
-- Name: tax_bracket; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tax_bracket (
    id integer NOT NULL,
    year integer NOT NULL,
    jurisdiction character varying(32) NOT NULL,
    bracket_min numeric(12,2) NOT NULL,
    bracket_max numeric(12,2),
    rate numeric(5,4) NOT NULL,
    basic_personal_amount numeric(12,2),
    lowest_rate numeric(5,4),
    created_at date,
    updated_at date
);


--
-- Name: tax_bracket_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tax_bracket_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tax_bracket_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tax_bracket_id_seq OWNED BY public.tax_bracket.id;


--
-- Name: tax_category; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tax_category (
    id integer NOT NULL,
    value character varying(64) NOT NULL,
    label character varying(256) NOT NULL,
    category_group character varying(64),
    is_active boolean,
    display_order integer,
    created_at date,
    updated_at date
);


--
-- Name: tax_category_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tax_category_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tax_category_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tax_category_id_seq OWNED BY public.tax_category.id;


--
-- Name: tax_profile; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tax_profile (
    id integer NOT NULL,
    user_id integer NOT NULL,
    year integer NOT NULL,
    marital_status character varying(32),
    spouse_income numeric(12,2),
    number_of_children integer,
    children_under_7 integer,
    vehicle_business_percent numeric(5,2),
    home_office_business_percent numeric(5,2),
    advertising numeric(12,2),
    insurance numeric(12,2),
    interest_bank_charges numeric(12,2),
    professional_fees numeric(12,2),
    office_expenses numeric(12,2),
    supplies numeric(12,2),
    meals_entertainment numeric(12,2),
    rent numeric(12,2),
    salaries_wages numeric(12,2),
    telephone_utilities numeric(12,2),
    travel numeric(12,2),
    other_expenses numeric(12,2),
    cca numeric(12,2),
    vehicle_fuel numeric(12,2),
    vehicle_license numeric(12,2),
    vehicle_maintenance numeric(12,2),
    rrsp_contributions numeric(12,2),
    childcare_expenses numeric(12,2),
    medical_expenses numeric(12,2),
    tuition_fees numeric(12,2),
    other_income numeric(12,2),
    tax_installments_paid numeric(12,2),
    created_at date,
    updated_at date
);


--
-- Name: tax_profile_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tax_profile_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tax_profile_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tax_profile_id_seq OWNED BY public.tax_profile.id;


--
-- Name: template_section_components; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.template_section_components (
    id integer NOT NULL,
    form_component_id integer NOT NULL,
    wizard_step_id integer NOT NULL,
    order_position integer,
    is_required boolean,
    conditional_logic json
);


--
-- Name: template_section_components_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.template_section_components_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: template_section_components_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.template_section_components_id_seq OWNED BY public.template_section_components.id;


--
-- Name: template_sections; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.template_sections (
    id integer NOT NULL,
    code character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    category character varying(100),
    placeholder_map json,
    depends_on_components json,
    icon character varying(50),
    order_priority integer,
    is_active boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    is_specialty boolean DEFAULT false NOT NULL
);


--
-- Name: template_sections_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.template_sections_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: template_sections_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.template_sections_id_seq OWNED BY public.template_sections.id;


--
-- Name: token_blacklist; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.token_blacklist (
    id integer NOT NULL,
    jti character varying(36) NOT NULL,
    user_id integer NOT NULL,
    revoked_at timestamp without time zone DEFAULT now() NOT NULL,
    expires_at timestamp without time zone NOT NULL
);


--
-- Name: token_blacklist_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.token_blacklist_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: token_blacklist_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.token_blacklist_id_seq OWNED BY public.token_blacklist.id;


--
-- Name: user_commission_agreements; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_commission_agreements (
    id integer NOT NULL,
    branch_id integer NOT NULL,
    user_id integer NOT NULL,
    transaction_type character varying(10) NOT NULL,
    user_percentage numeric(5,2) NOT NULL,
    effective_date date,
    end_date date,
    is_active boolean DEFAULT true NOT NULL,
    notes character varying(512),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by integer,
    allow_chargeback boolean DEFAULT true NOT NULL
);


--
-- Name: user_commission_agreements_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_commission_agreements_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_commission_agreements_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_commission_agreements_id_seq OWNED BY public.user_commission_agreements.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id integer NOT NULL,
    email character varying(256) NOT NULL,
    username character varying(128),
    password character varying(255) NOT NULL,
    active boolean,
    confirmed_at timestamp without time zone,
    fs_uniquifier character varying(255),
    is_admin boolean,
    created_at date,
    brokerage_id integer,
    branch_id integer,
    user_level character varying(20),
    department character varying(100),
    employment_type character varying(20),
    hire_date date,
    termination_date date,
    employee_number character varying(50),
    reports_to_user_id integer,
    license_number character varying(50),
    license_expiry date,
    license_province character varying(2),
    base_salary numeric(12,2),
    default_commission_structure_id integer,
    can_manage_branches boolean DEFAULT false NOT NULL,
    can_view_all_clients boolean DEFAULT false NOT NULL,
    accessible_branch_ids json,
    monthly_target_policies integer,
    monthly_target_revenue numeric(12,2),
    google_calendar_access_token text,
    google_calendar_refresh_token text,
    google_calendar_token_expiry timestamp without time zone,
    google_calendar_email character varying(256),
    google_sub character varying(255),
    google_login_email character varying(256)
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: vehicle_expense; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.vehicle_expense (
    id integer NOT NULL,
    user_id integer NOT NULL,
    year integer NOT NULL,
    vehicle_description character varying(256),
    purchase_date date,
    purchase_price numeric(12,2),
    sale_date date,
    sale_price numeric(12,2),
    odometer_start integer,
    odometer_end integer,
    business_km integer,
    personal_km integer,
    cca_class character varying(16),
    cca_rate numeric(5,4),
    ucc_beginning numeric(12,2),
    cca_claimed numeric(12,2),
    ucc_ending numeric(12,2),
    fuel numeric(12,2),
    insurance numeric(12,2),
    license_registration numeric(12,2),
    maintenance_repairs numeric(12,2),
    lease_payments numeric(12,2),
    loan_interest numeric(12,2),
    created_at date,
    updated_at date
);


--
-- Name: vehicle_expense_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.vehicle_expense_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: vehicle_expense_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.vehicle_expense_id_seq OWNED BY public.vehicle_expense.id;


--
-- Name: account_member_links id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_member_links ALTER COLUMN id SET DEFAULT nextval('public.account_member_links_id_seq'::regclass);


--
-- Name: account_members id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_members ALTER COLUMN id SET DEFAULT nextval('public.account_members_id_seq'::regclass);


--
-- Name: additional_interests id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.additional_interests ALTER COLUMN id SET DEFAULT nextval('public.contacts_id_seq'::regclass);


--
-- Name: audit_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs ALTER COLUMN id SET DEFAULT nextval('public.audit_logs_id_seq'::regclass);


--
-- Name: auto_change_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_change_log ALTER COLUMN id SET DEFAULT nextval('public.auto_change_log_id_seq'::regclass);


--
-- Name: auto_driver id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver ALTER COLUMN id SET DEFAULT nextval('public.auto_driver_id_seq'::regclass);


--
-- Name: auto_policy id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_policy ALTER COLUMN id SET DEFAULT nextval('public.auto_policy_id_seq'::regclass);


--
-- Name: auto_vehicle id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle ALTER COLUMN id SET DEFAULT nextval('public.auto_vehicle_id_seq'::regclass);


--
-- Name: auto_vehicle_coverage id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle_coverage ALTER COLUMN id SET DEFAULT nextval('public.auto_vehicle_coverage_id_seq'::regclass);


--
-- Name: billing_ledger id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.billing_ledger ALTER COLUMN id SET DEFAULT nextval('public.billing_ledger_id_seq'::regclass);


--
-- Name: branches id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.branches ALTER COLUMN id SET DEFAULT nextval('public.branches_id_seq'::regclass);


--
-- Name: brokerage_branch_agreements id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerage_branch_agreements ALTER COLUMN id SET DEFAULT nextval('public.brokerage_branch_agreements_id_seq'::regclass);


--
-- Name: brokerages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerages ALTER COLUMN id SET DEFAULT nextval('public.brokerages_id_seq'::regclass);


--
-- Name: budget id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget ALTER COLUMN id SET DEFAULT nextval('public.budget_id_seq'::regclass);


--
-- Name: budget_month id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_month ALTER COLUMN id SET DEFAULT nextval('public.budget_month_id_seq'::regclass);


--
-- Name: client_activities id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities ALTER COLUMN id SET DEFAULT nextval('public.client_activities_id_seq'::regclass);


--
-- Name: client_document id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_document ALTER COLUMN id SET DEFAULT nextval('public.client_document_id_seq'::regclass);


--
-- Name: commapp_document_templates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_document_templates ALTER COLUMN id SET DEFAULT nextval('public.commapp_document_templates_id_seq'::regclass);


--
-- Name: commapp_form_components id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_form_components ALTER COLUMN id SET DEFAULT nextval('public.component_library_id_seq'::regclass);


--
-- Name: commapp_signoff_library id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_signoff_library ALTER COLUMN id SET DEFAULT nextval('public.commapp_signoff_library_id_seq'::regclass);


--
-- Name: commercial_coverage_change_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_coverage_change_log ALTER COLUMN id SET DEFAULT nextval('public.commercial_coverage_change_log_id_seq'::regclass);


--
-- Name: commercial_policy_coverage id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage ALTER COLUMN id SET DEFAULT nextval('public.commercial_policy_coverage_id_seq'::regclass);


--
-- Name: commercial_policy_coverage_location id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage_location ALTER COLUMN id SET DEFAULT nextval('public.commercial_policy_coverage_location_id_seq'::regclass);


--
-- Name: commission_allocations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_allocations ALTER COLUMN id SET DEFAULT nextval('public.commission_allocations_id_seq'::regclass);


--
-- Name: commission_calculations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_calculations ALTER COLUMN id SET DEFAULT nextval('public.commission_calculations_id_seq'::regclass);


--
-- Name: commission_company_agreements id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_company_agreements ALTER COLUMN id SET DEFAULT nextval('public.commission_company_agreements_id_seq'::regclass);


--
-- Name: commission_structures id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_structures ALTER COLUMN id SET DEFAULT nextval('public.commission_structures_id_seq'::regclass);


--
-- Name: coverage_templates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coverage_templates ALTER COLUMN id SET DEFAULT nextval('public.coverage_templates_id_seq'::regclass);


--
-- Name: debt id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt ALTER COLUMN id SET DEFAULT nextval('public.debt_id_seq'::regclass);


--
-- Name: document_categories id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_categories ALTER COLUMN id SET DEFAULT nextval('public.document_categories_id_seq'::regclass);


--
-- Name: document_generation_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_generation_log ALTER COLUMN id SET DEFAULT nextval('public.document_generation_log_id_seq'::regclass);


--
-- Name: document_templates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_templates ALTER COLUMN id SET DEFAULT nextval('public.document_templates_id_seq'::regclass);


--
-- Name: documents id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents ALTER COLUMN id SET DEFAULT nextval('public.documents_id_seq'::regclass);


--
-- Name: earnings_adjustment id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.earnings_adjustment ALTER COLUMN id SET DEFAULT nextval('public.earnings_adjustment_id_seq'::regclass);


--
-- Name: email_template id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_template ALTER COLUMN id SET DEFAULT nextval('public.email_template_id_seq'::regclass);


--
-- Name: google_contact id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact ALTER COLUMN id SET DEFAULT nextval('public.google_contact_id_seq'::regclass);


--
-- Name: google_contact_clients id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact_clients ALTER COLUMN id SET DEFAULT nextval('public.google_contact_clients_id_seq'::regclass);


--
-- Name: home_office_expense id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_expense ALTER COLUMN id SET DEFAULT nextval('public.home_office_expense_id_seq'::regclass);


--
-- Name: home_office_settings id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_settings ALTER COLUMN id SET DEFAULT nextval('public.home_office_settings_id_seq'::regclass);


--
-- Name: home_policy id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy ALTER COLUMN id SET DEFAULT nextval('public.home_policy_id_seq'::regclass);


--
-- Name: home_policy_change_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_change_log ALTER COLUMN id SET DEFAULT nextval('public.home_policy_change_log_id_seq'::regclass);


--
-- Name: home_policy_details id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_details ALTER COLUMN id SET DEFAULT nextval('public.home_policy_details_id_seq'::regclass);


--
-- Name: insurance_company id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurance_company ALTER COLUMN id SET DEFAULT nextval('public.insurance_company_id_seq'::regclass);


--
-- Name: insurer_statements id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurer_statements ALTER COLUMN id SET DEFAULT nextval('public.insurer_statements_id_seq'::regclass);


--
-- Name: marketing_automation id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation ALTER COLUMN id SET DEFAULT nextval('public.marketing_automation_id_seq'::regclass);


--
-- Name: marketing_automation_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation_log ALTER COLUMN id SET DEFAULT nextval('public.marketing_automation_log_id_seq'::regclass);


--
-- Name: marketing_campaign id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_campaign ALTER COLUMN id SET DEFAULT nextval('public.marketing_campaign_id_seq'::regclass);


--
-- Name: marketing_email_send id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_email_send ALTER COLUMN id SET DEFAULT nextval('public.marketing_email_send_id_seq'::regclass);


--
-- Name: marketing_segment id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_segment ALTER COLUMN id SET DEFAULT nextval('public.marketing_segment_id_seq'::regclass);


--
-- Name: member_relationship_types id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.member_relationship_types ALTER COLUMN id SET DEFAULT nextval('public.member_relationship_types_id_seq'::regclass);


--
-- Name: personal_info id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.personal_info ALTER COLUMN id SET DEFAULT nextval('public.personal_info_id_seq'::regclass);


--
-- Name: policy id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy ALTER COLUMN id SET DEFAULT nextval('public.policy_identity_id_seq'::regclass);


--
-- Name: policy_insureds id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_insureds ALTER COLUMN id SET DEFAULT nextval('public.policy_insureds_id_seq'::regclass);


--
-- Name: policy_term id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term ALTER COLUMN id SET DEFAULT nextval('public.policy_id_seq'::regclass);


--
-- Name: policy_transactions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions ALTER COLUMN id SET DEFAULT nextval('public.policy_transactions_id_seq'::regclass);


--
-- Name: policy_type id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_type ALTER COLUMN id SET DEFAULT nextval('public.policy_type_id_seq'::regclass);


--
-- Name: referral id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.referral ALTER COLUMN id SET DEFAULT nextval('public.referral_id_seq'::regclass);


--
-- Name: refresh_tokens id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens ALTER COLUMN id SET DEFAULT nextval('public.refresh_tokens_id_seq'::regclass);


--
-- Name: roles id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles ALTER COLUMN id SET DEFAULT nextval('public.roles_id_seq'::regclass);


--
-- Name: sessions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions ALTER COLUMN id SET DEFAULT nextval('public.sessions_id_seq'::regclass);


--
-- Name: short_rate_cancellation_table id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.short_rate_cancellation_table ALTER COLUMN id SET DEFAULT nextval('public.short_rate_cancellation_table_id_seq'::regclass);


--
-- Name: statement_items id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.statement_items ALTER COLUMN id SET DEFAULT nextval('public.statement_items_id_seq'::regclass);


--
-- Name: system_settings id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_settings ALTER COLUMN id SET DEFAULT nextval('public.system_settings_id_seq'::regclass);


--
-- Name: tax_bracket id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_bracket ALTER COLUMN id SET DEFAULT nextval('public.tax_bracket_id_seq'::regclass);


--
-- Name: tax_category id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_category ALTER COLUMN id SET DEFAULT nextval('public.tax_category_id_seq'::regclass);


--
-- Name: tax_profile id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_profile ALTER COLUMN id SET DEFAULT nextval('public.tax_profile_id_seq'::regclass);


--
-- Name: template_section_components id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_section_components ALTER COLUMN id SET DEFAULT nextval('public.template_section_components_id_seq'::regclass);


--
-- Name: template_sections id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_sections ALTER COLUMN id SET DEFAULT nextval('public.template_sections_id_seq'::regclass);


--
-- Name: token_blacklist id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_blacklist ALTER COLUMN id SET DEFAULT nextval('public.token_blacklist_id_seq'::regclass);


--
-- Name: user_commission_agreements id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_commission_agreements ALTER COLUMN id SET DEFAULT nextval('public.user_commission_agreements_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Name: vehicle_expense id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vehicle_expense ALTER COLUMN id SET DEFAULT nextval('public.vehicle_expense_id_seq'::regclass);


--
-- Name: template_section_components _step_component_uc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_section_components
    ADD CONSTRAINT _step_component_uc UNIQUE (wizard_step_id, form_component_id);


--
-- Name: account_member_links account_member_links_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_member_links
    ADD CONSTRAINT account_member_links_pkey PRIMARY KEY (id);


--
-- Name: account_members account_members_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_members
    ADD CONSTRAINT account_members_pkey PRIMARY KEY (id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: template_sections application_sections_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_sections
    ADD CONSTRAINT application_sections_pkey PRIMARY KEY (id);


--
-- Name: coverage_templates application_types_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coverage_templates
    ADD CONSTRAINT application_types_pkey PRIMARY KEY (id);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: auto_change_log auto_change_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_change_log
    ADD CONSTRAINT auto_change_log_pkey PRIMARY KEY (id);


--
-- Name: auto_driver auto_driver_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver
    ADD CONSTRAINT auto_driver_pkey PRIMARY KEY (id);


--
-- Name: auto_policy auto_policy_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_policy
    ADD CONSTRAINT auto_policy_pkey PRIMARY KEY (id);


--
-- Name: auto_vehicle_coverage auto_vehicle_coverage_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle_coverage
    ADD CONSTRAINT auto_vehicle_coverage_pkey PRIMARY KEY (id);


--
-- Name: auto_vehicle auto_vehicle_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle
    ADD CONSTRAINT auto_vehicle_pkey PRIMARY KEY (id);


--
-- Name: billing_ledger billing_ledger_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.billing_ledger
    ADD CONSTRAINT billing_ledger_pkey PRIMARY KEY (id);


--
-- Name: branches branches_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.branches
    ADD CONSTRAINT branches_pkey PRIMARY KEY (id);


--
-- Name: brokerage_branch_agreements brokerage_branch_agreements_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerage_branch_agreements
    ADD CONSTRAINT brokerage_branch_agreements_pkey PRIMARY KEY (id);


--
-- Name: brokerages brokerages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerages
    ADD CONSTRAINT brokerages_pkey PRIMARY KEY (id);


--
-- Name: budget_month budget_month_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_month
    ADD CONSTRAINT budget_month_pkey PRIMARY KEY (id);


--
-- Name: budget budget_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget
    ADD CONSTRAINT budget_pkey PRIMARY KEY (id);


--
-- Name: client_activities client_activities_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_pkey PRIMARY KEY (id);


--
-- Name: client_document client_document_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_document
    ADD CONSTRAINT client_document_pkey PRIMARY KEY (id);


--
-- Name: account client_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT client_pkey PRIMARY KEY (customer_code);


--
-- Name: commapp_signoff_library commapp_signoff_library_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_signoff_library
    ADD CONSTRAINT commapp_signoff_library_pkey PRIMARY KEY (id);


--
-- Name: commercial_coverage_change_log commercial_coverage_change_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_coverage_change_log
    ADD CONSTRAINT commercial_coverage_change_log_pkey PRIMARY KEY (id);


--
-- Name: commapp_document_templates commercial_document_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_document_templates
    ADD CONSTRAINT commercial_document_templates_pkey PRIMARY KEY (id);


--
-- Name: commercial_policy_coverage_location commercial_policy_coverage_location_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage_location
    ADD CONSTRAINT commercial_policy_coverage_location_pkey PRIMARY KEY (id);


--
-- Name: commercial_policy_coverage commercial_policy_coverage_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage
    ADD CONSTRAINT commercial_policy_coverage_pkey PRIMARY KEY (id);


--
-- Name: commercial_policy_coverage commercial_policy_coverage_policy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage
    ADD CONSTRAINT commercial_policy_coverage_policy_id_key UNIQUE (policy_id);


--
-- Name: commission_allocations commission_allocations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_allocations
    ADD CONSTRAINT commission_allocations_pkey PRIMARY KEY (id);


--
-- Name: commission_calculations commission_calculations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_calculations
    ADD CONSTRAINT commission_calculations_pkey PRIMARY KEY (id);


--
-- Name: commission_company_agreements commission_company_agreements_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_company_agreements
    ADD CONSTRAINT commission_company_agreements_pkey PRIMARY KEY (id);


--
-- Name: commission_structures commission_structures_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_structures
    ADD CONSTRAINT commission_structures_pkey PRIMARY KEY (id);


--
-- Name: commapp_form_components component_library_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_form_components
    ADD CONSTRAINT component_library_pkey PRIMARY KEY (id);


--
-- Name: additional_interests contacts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.additional_interests
    ADD CONSTRAINT contacts_pkey PRIMARY KEY (id);


--
-- Name: debt debt_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt
    ADD CONSTRAINT debt_pkey PRIMARY KEY (id);


--
-- Name: document_categories document_categories_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_categories
    ADD CONSTRAINT document_categories_name_key UNIQUE (name);


--
-- Name: document_categories document_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_categories
    ADD CONSTRAINT document_categories_pkey PRIMARY KEY (id);


--
-- Name: document_generation_log document_generation_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_generation_log
    ADD CONSTRAINT document_generation_log_pkey PRIMARY KEY (id);


--
-- Name: document_templates document_templates_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_templates
    ADD CONSTRAINT document_templates_name_key UNIQUE (name);


--
-- Name: document_templates document_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_templates
    ADD CONSTRAINT document_templates_pkey PRIMARY KEY (id);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: earnings_adjustment earnings_adjustment_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.earnings_adjustment
    ADD CONSTRAINT earnings_adjustment_pkey PRIMARY KEY (id);


--
-- Name: email_template email_template_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_template
    ADD CONSTRAINT email_template_pkey PRIMARY KEY (id);


--
-- Name: google_contact_clients google_contact_clients_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact_clients
    ADD CONSTRAINT google_contact_clients_pkey PRIMARY KEY (id);


--
-- Name: google_contact google_contact_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact
    ADD CONSTRAINT google_contact_pkey PRIMARY KEY (id);


--
-- Name: home_office_expense home_office_expense_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_expense
    ADD CONSTRAINT home_office_expense_pkey PRIMARY KEY (id);


--
-- Name: home_office_settings home_office_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_settings
    ADD CONSTRAINT home_office_settings_pkey PRIMARY KEY (id);


--
-- Name: home_policy_change_log home_policy_change_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_change_log
    ADD CONSTRAINT home_policy_change_log_pkey PRIMARY KEY (id);


--
-- Name: home_policy_details home_policy_details_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_details
    ADD CONSTRAINT home_policy_details_pkey PRIMARY KEY (id);


--
-- Name: home_policy home_policy_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy
    ADD CONSTRAINT home_policy_pkey PRIMARY KEY (id);


--
-- Name: insurance_company insurance_company_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurance_company
    ADD CONSTRAINT insurance_company_name_key UNIQUE (name);


--
-- Name: insurance_company insurance_company_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurance_company
    ADD CONSTRAINT insurance_company_pkey PRIMARY KEY (id);


--
-- Name: insurer_statements insurer_statements_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurer_statements
    ADD CONSTRAINT insurer_statements_pkey PRIMARY KEY (id);


--
-- Name: marketing_automation_log marketing_automation_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation_log
    ADD CONSTRAINT marketing_automation_log_pkey PRIMARY KEY (id);


--
-- Name: marketing_automation marketing_automation_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation
    ADD CONSTRAINT marketing_automation_pkey PRIMARY KEY (id);


--
-- Name: marketing_campaign marketing_campaign_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_campaign
    ADD CONSTRAINT marketing_campaign_pkey PRIMARY KEY (id);


--
-- Name: marketing_email_send marketing_email_send_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_email_send
    ADD CONSTRAINT marketing_email_send_pkey PRIMARY KEY (id);


--
-- Name: marketing_segment marketing_segment_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_segment
    ADD CONSTRAINT marketing_segment_pkey PRIMARY KEY (id);


--
-- Name: member_relationship_types member_relationship_types_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.member_relationship_types
    ADD CONSTRAINT member_relationship_types_pkey PRIMARY KEY (id);


--
-- Name: personal_info personal_info_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.personal_info
    ADD CONSTRAINT personal_info_pkey PRIMARY KEY (id);


--
-- Name: policy policy_identity_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_pkey PRIMARY KEY (id);


--
-- Name: policy_insureds policy_insureds_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_insureds
    ADD CONSTRAINT policy_insureds_pkey PRIMARY KEY (id);


--
-- Name: policy_term policy_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_pkey PRIMARY KEY (id);


--
-- Name: policy_transactions policy_transactions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_pkey PRIMARY KEY (id);


--
-- Name: policy_type policy_type_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_type
    ADD CONSTRAINT policy_type_name_key UNIQUE (name);


--
-- Name: policy_type policy_type_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_type
    ADD CONSTRAINT policy_type_pkey PRIMARY KEY (id);


--
-- Name: referral referral_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.referral
    ADD CONSTRAINT referral_pkey PRIMARY KEY (id);


--
-- Name: refresh_tokens refresh_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_pkey PRIMARY KEY (id);


--
-- Name: roles roles_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_name_key UNIQUE (name);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (id);


--
-- Name: roles_users roles_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles_users
    ADD CONSTRAINT roles_users_pkey PRIMARY KEY (user_id, role_id);


--
-- Name: template_section_components section_components_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_section_components
    ADD CONSTRAINT section_components_pkey PRIMARY KEY (id);


--
-- Name: sessions sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_pkey PRIMARY KEY (id);


--
-- Name: sessions sessions_session_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_session_id_key UNIQUE (session_id);


--
-- Name: short_rate_cancellation_table short_rate_cancellation_table_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.short_rate_cancellation_table
    ADD CONSTRAINT short_rate_cancellation_table_pkey PRIMARY KEY (id);


--
-- Name: statement_items statement_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.statement_items
    ADD CONSTRAINT statement_items_pkey PRIMARY KEY (id);


--
-- Name: system_settings system_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_settings
    ADD CONSTRAINT system_settings_pkey PRIMARY KEY (id);


--
-- Name: tax_bracket tax_bracket_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_bracket
    ADD CONSTRAINT tax_bracket_pkey PRIMARY KEY (id);


--
-- Name: tax_category tax_category_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_category
    ADD CONSTRAINT tax_category_pkey PRIMARY KEY (id);


--
-- Name: tax_profile tax_profile_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_profile
    ADD CONSTRAINT tax_profile_pkey PRIMARY KEY (id);


--
-- Name: token_blacklist token_blacklist_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_blacklist
    ADD CONSTRAINT token_blacklist_pkey PRIMARY KEY (id);


--
-- Name: budget_month uq_budget_month_budget_month; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_month
    ADD CONSTRAINT uq_budget_month_budget_month UNIQUE (budget_id, month);


--
-- Name: commission_allocations uq_commission_allocation_recipient; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_allocations
    ADD CONSTRAINT uq_commission_allocation_recipient UNIQUE (transaction_id, recipient_type);


--
-- Name: google_contact_clients uq_gc_client_link; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact_clients
    ADD CONSTRAINT uq_gc_client_link UNIQUE (google_contact_id, customer_code);


--
-- Name: google_contact uq_google_contact_user_resource; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact
    ADD CONSTRAINT uq_google_contact_user_resource UNIQUE (user_id, google_resource_name);


--
-- Name: home_office_expense uq_home_office_user_year; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_expense
    ADD CONSTRAINT uq_home_office_user_year UNIQUE (user_id, year);


--
-- Name: member_relationship_types uq_mrt_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.member_relationship_types
    ADD CONSTRAINT uq_mrt_code UNIQUE (code);


--
-- Name: policy_insureds uq_policy_insured; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_insureds
    ADD CONSTRAINT uq_policy_insured UNIQUE (policy_id, member_id);


--
-- Name: insurer_statements uq_statement_company_month; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurer_statements
    ADD CONSTRAINT uq_statement_company_month UNIQUE (insurance_company_id, statement_month);


--
-- Name: tax_bracket uq_tax_bracket; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_bracket
    ADD CONSTRAINT uq_tax_bracket UNIQUE (year, jurisdiction, bracket_min);


--
-- Name: tax_profile uq_tax_profile_user_year; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_profile
    ADD CONSTRAINT uq_tax_profile_user_year UNIQUE (user_id, year);


--
-- Name: vehicle_expense uq_vehicle_user_year_desc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vehicle_expense
    ADD CONSTRAINT uq_vehicle_user_year_desc UNIQUE (user_id, year, vehicle_description);


--
-- Name: user_commission_agreements user_commission_agreements_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_commission_agreements
    ADD CONSTRAINT user_commission_agreements_pkey PRIMARY KEY (id);


--
-- Name: users users_fs_uniquifier_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_fs_uniquifier_key UNIQUE (fs_uniquifier);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- Name: vehicle_expense vehicle_expense_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vehicle_expense
    ADD CONSTRAINT vehicle_expense_pkey PRIMARY KEY (id);


--
-- Name: ix_account_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_branch_id ON public.account USING btree (branch_id);


--
-- Name: ix_account_brokerage_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_brokerage_id ON public.account USING btree (brokerage_id);


--
-- Name: ix_account_is_prospect; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_is_prospect ON public.account USING btree (is_prospect);


--
-- Name: ix_account_member_links_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_member_links_customer_code ON public.account_member_links USING btree (customer_code);


--
-- Name: ix_account_member_links_member_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_member_links_member_id ON public.account_member_links USING btree (member_id);


--
-- Name: ix_account_writing_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_writing_user_id ON public.account USING btree (writing_user_id);


--
-- Name: ix_auto_change_log_auto_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_change_log_auto_policy_id ON public.auto_change_log USING btree (auto_policy_id);


--
-- Name: ix_auto_driver_auto_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_driver_auto_policy_id ON public.auto_driver USING btree (auto_policy_id);


--
-- Name: ix_auto_driver_created_in_change_log_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_driver_created_in_change_log_id ON public.auto_driver USING btree (created_in_change_log_id);


--
-- Name: ix_auto_driver_member_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_driver_member_id ON public.auto_driver USING btree (member_id);


--
-- Name: ix_auto_driver_removed_in_change_log_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_driver_removed_in_change_log_id ON public.auto_driver USING btree (removed_in_change_log_id);


--
-- Name: ix_auto_policy_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_policy_branch_id ON public.auto_policy USING btree (branch_id);


--
-- Name: ix_auto_policy_policy_number; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_policy_policy_number ON public.auto_policy USING btree (policy_number);


--
-- Name: ix_auto_vehicle_auto_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_auto_policy_id ON public.auto_vehicle USING btree (auto_policy_id);


--
-- Name: ix_auto_vehicle_coverage_auto_vehicle_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_coverage_auto_vehicle_id ON public.auto_vehicle_coverage USING btree (auto_vehicle_id);


--
-- Name: ix_auto_vehicle_coverage_created_in_change_log_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_coverage_created_in_change_log_id ON public.auto_vehicle_coverage USING btree (created_in_change_log_id);


--
-- Name: ix_auto_vehicle_coverage_superseded_in_change_log_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_coverage_superseded_in_change_log_id ON public.auto_vehicle_coverage USING btree (superseded_in_change_log_id);


--
-- Name: ix_auto_vehicle_created_in_change_log_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_created_in_change_log_id ON public.auto_vehicle USING btree (created_in_change_log_id);


--
-- Name: ix_auto_vehicle_policy_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_policy_active ON public.auto_vehicle USING btree (auto_policy_id, removed_date);


--
-- Name: ix_auto_vehicle_removed_in_change_log_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auto_vehicle_removed_in_change_log_id ON public.auto_vehicle USING btree (removed_in_change_log_id);


--
-- Name: ix_billing_ledger_entry_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_billing_ledger_entry_date ON public.billing_ledger USING btree (entry_date);


--
-- Name: ix_billing_ledger_policy_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_billing_ledger_policy_event_id ON public.billing_ledger USING btree (policy_event_id);


--
-- Name: ix_billing_ledger_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_billing_ledger_policy_id ON public.billing_ledger USING btree (policy_id);


--
-- Name: ix_billing_ledger_statement_month; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_billing_ledger_statement_month ON public.billing_ledger USING btree (statement_month);


--
-- Name: ix_branches_brokerage_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_branches_brokerage_id ON public.branches USING btree (brokerage_id);


--
-- Name: ix_branches_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_branches_is_active ON public.branches USING btree (is_active);


--
-- Name: ix_branches_office_code; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_branches_office_code ON public.branches USING btree (office_code);


--
-- Name: ix_brokerage_branch_agreements_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_brokerage_branch_agreements_branch_id ON public.brokerage_branch_agreements USING btree (branch_id);


--
-- Name: ix_brokerage_branch_agreements_brokerage_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_brokerage_branch_agreements_brokerage_id ON public.brokerage_branch_agreements USING btree (brokerage_id);


--
-- Name: ix_brokerages_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_brokerages_is_active ON public.brokerages USING btree (is_active);


--
-- Name: ix_brokerages_name; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_brokerages_name ON public.brokerages USING btree (name);


--
-- Name: ix_budget_month_budget_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_budget_month_budget_id ON public.budget_month USING btree (budget_id);


--
-- Name: ix_budget_month_month; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_budget_month_month ON public.budget_month USING btree (month);


--
-- Name: ix_budget_tax_category_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_budget_tax_category_id ON public.budget USING btree (tax_category_id);


--
-- Name: ix_budget_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_budget_user_id ON public.budget USING btree (user_id);


--
-- Name: ix_budget_year; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_budget_year ON public.budget USING btree (year);


--
-- Name: ix_client_activities_activity_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_activities_activity_type ON public.client_activities USING btree (activity_type);


--
-- Name: ix_client_activities_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_activities_client_customer_code ON public.client_activities USING btree (client_customer_code);


--
-- Name: ix_client_activities_priority; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_activities_priority ON public.client_activities USING btree (priority);


--
-- Name: ix_client_activities_related_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_activities_related_policy_id ON public.client_activities USING btree (related_policy_id);


--
-- Name: ix_client_activities_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_activities_status ON public.client_activities USING btree (status);


--
-- Name: ix_client_document_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_document_client_customer_code ON public.client_document USING btree (client_customer_code);


--
-- Name: ix_client_document_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_client_document_policy_id ON public.client_document USING btree (policy_id);


--
-- Name: ix_commapp_application_types_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_application_types_category ON public.coverage_templates USING btree (category);


--
-- Name: ix_commapp_application_types_code; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_commapp_application_types_code ON public.coverage_templates USING btree (code);


--
-- Name: ix_commapp_application_types_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_application_types_is_active ON public.coverage_templates USING btree (is_active);


--
-- Name: ix_commapp_application_types_is_default; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_application_types_is_default ON public.coverage_templates USING btree (is_default);


--
-- Name: ix_commapp_document_templates_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_document_templates_category ON public.commapp_document_templates USING btree (category);


--
-- Name: ix_commapp_document_templates_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_document_templates_is_active ON public.commapp_document_templates USING btree (is_active);


--
-- Name: ix_commapp_document_templates_uploaded_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_document_templates_uploaded_at ON public.commapp_document_templates USING btree (uploaded_at);


--
-- Name: ix_commapp_form_components_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_form_components_category ON public.commapp_form_components USING btree (category);


--
-- Name: ix_commapp_form_components_code; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_commapp_form_components_code ON public.commapp_form_components USING btree (code);


--
-- Name: ix_commapp_form_components_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_form_components_is_active ON public.commapp_form_components USING btree (is_active);


--
-- Name: ix_commapp_form_components_section_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_form_components_section_type ON public.commapp_form_components USING btree (section_type);


--
-- Name: ix_commapp_signoff_library_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_signoff_library_category ON public.commapp_signoff_library USING btree (category);


--
-- Name: ix_commapp_step_components_form_component_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_step_components_form_component_id ON public.template_section_components USING btree (form_component_id);


--
-- Name: ix_commapp_step_components_wizard_step_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_step_components_wizard_step_id ON public.template_section_components USING btree (wizard_step_id);


--
-- Name: ix_commapp_wizard_steps_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_wizard_steps_category ON public.template_sections USING btree (category);


--
-- Name: ix_commapp_wizard_steps_code; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_commapp_wizard_steps_code ON public.template_sections USING btree (code);


--
-- Name: ix_commapp_wizard_steps_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_wizard_steps_is_active ON public.template_sections USING btree (is_active);


--
-- Name: ix_commapp_wizard_steps_is_specialty; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commapp_wizard_steps_is_specialty ON public.template_sections USING btree (is_specialty);


--
-- Name: ix_commercial_coverage_change_log_coverage_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commercial_coverage_change_log_coverage_id ON public.commercial_coverage_change_log USING btree (coverage_id);


--
-- Name: ix_commercial_policy_coverage_location_coverage_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commercial_policy_coverage_location_coverage_id ON public.commercial_policy_coverage_location USING btree (coverage_id);


--
-- Name: ix_commercial_policy_coverage_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commercial_policy_coverage_policy_id ON public.commercial_policy_coverage USING btree (policy_id);


--
-- Name: ix_commission_allocations_transaction_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commission_allocations_transaction_id ON public.commission_allocations USING btree (transaction_id);


--
-- Name: ix_commission_calculations_calculated_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commission_calculations_calculated_at ON public.commission_calculations USING btree (calculated_at);


--
-- Name: ix_commission_calculations_policy_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commission_calculations_policy_event_id ON public.commission_calculations USING btree (policy_event_id);


--
-- Name: ix_commission_calculations_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commission_calculations_policy_id ON public.commission_calculations USING btree (policy_id);


--
-- Name: ix_commission_company_agreements_effective_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_commission_company_agreements_effective_date ON public.commission_company_agreements USING btree (effective_date);


--
-- Name: ix_commission_structures_code; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_commission_structures_code ON public.commission_structures USING btree (code);


--
-- Name: ix_debt_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_debt_user_id ON public.debt USING btree (user_id);


--
-- Name: ix_document_categories_category_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_categories_category_type ON public.document_categories USING btree (category_type);


--
-- Name: ix_document_categories_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_categories_is_active ON public.document_categories USING btree (is_active);


--
-- Name: ix_document_generation_log_generated_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_generation_log_generated_at ON public.document_generation_log USING btree (generated_at);


--
-- Name: ix_document_generation_log_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_generation_log_template_id ON public.document_generation_log USING btree (template_id);


--
-- Name: ix_document_templates_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_templates_category ON public.document_templates USING btree (category);


--
-- Name: ix_document_templates_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_templates_is_active ON public.document_templates USING btree (is_active);


--
-- Name: ix_document_templates_template_purpose; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_templates_template_purpose ON public.document_templates USING btree (template_purpose);


--
-- Name: ix_documents_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_client_customer_code ON public.documents USING btree (client_customer_code);


--
-- Name: ix_documents_document_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_document_type ON public.documents USING btree (document_type);


--
-- Name: ix_documents_expense_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_expense_date ON public.documents USING btree (expense_date);


--
-- Name: ix_documents_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_policy_id ON public.documents USING btree (policy_id);


--
-- Name: ix_documents_tax_category_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_tax_category_id ON public.documents USING btree (tax_category_id);


--
-- Name: ix_documents_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_template_id ON public.documents USING btree (template_id);


--
-- Name: ix_documents_uploaded_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_uploaded_at ON public.documents USING btree (uploaded_at);


--
-- Name: ix_documents_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_user_id ON public.documents USING btree (user_id);


--
-- Name: ix_earnings_adjustment_payment_month; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_earnings_adjustment_payment_month ON public.earnings_adjustment USING btree (payment_month);


--
-- Name: ix_email_template_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_email_template_key ON public.email_template USING btree (key);


--
-- Name: ix_google_contact_clients_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_clients_customer_code ON public.google_contact_clients USING btree (customer_code);


--
-- Name: ix_google_contact_clients_google_contact_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_clients_google_contact_id ON public.google_contact_clients USING btree (google_contact_id);


--
-- Name: ix_google_contact_match_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_match_status ON public.google_contact USING btree (match_status);


--
-- Name: ix_google_contact_matched_client_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_matched_client_id ON public.google_contact USING btree (matched_client_id);


--
-- Name: ix_google_contact_matched_insurance_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_matched_insurance_company_id ON public.google_contact USING btree (matched_insurance_company_id);


--
-- Name: ix_google_contact_matched_member_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_matched_member_id ON public.google_contact USING btree (matched_member_id);


--
-- Name: ix_google_contact_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_google_contact_user_id ON public.google_contact USING btree (user_id);


--
-- Name: ix_home_office_expense_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_home_office_expense_user_id ON public.home_office_expense USING btree (user_id);


--
-- Name: ix_home_office_expense_year; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_home_office_expense_year ON public.home_office_expense USING btree (year);


--
-- Name: ix_home_office_settings_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_home_office_settings_user_id ON public.home_office_settings USING btree (user_id);


--
-- Name: ix_home_policy_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_home_policy_branch_id ON public.home_policy USING btree (branch_id);


--
-- Name: ix_home_policy_change_log_home_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_home_policy_change_log_home_policy_id ON public.home_policy_change_log USING btree (home_policy_id);


--
-- Name: ix_home_policy_details_home_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_home_policy_details_home_policy_id ON public.home_policy_details USING btree (home_policy_id);


--
-- Name: ix_home_policy_policy_number; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_home_policy_policy_number ON public.home_policy USING btree (policy_number);


--
-- Name: ix_insurer_statements_insurance_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_insurer_statements_insurance_company_id ON public.insurer_statements USING btree (insurance_company_id);


--
-- Name: ix_insurer_statements_statement_month; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_insurer_statements_statement_month ON public.insurer_statements USING btree (statement_month);


--
-- Name: ix_marketing_automation_log_automation_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_marketing_automation_log_automation_id ON public.marketing_automation_log USING btree (automation_id);


--
-- Name: ix_marketing_automation_log_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_marketing_automation_log_client_customer_code ON public.marketing_automation_log USING btree (client_customer_code);


--
-- Name: ix_marketing_email_send_automation_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_marketing_email_send_automation_id ON public.marketing_email_send USING btree (automation_id);


--
-- Name: ix_marketing_email_send_campaign_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_marketing_email_send_campaign_id ON public.marketing_email_send USING btree (campaign_id);


--
-- Name: ix_marketing_email_send_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_marketing_email_send_client_customer_code ON public.marketing_email_send USING btree (client_customer_code);


--
-- Name: ix_personal_info_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_personal_info_user_id ON public.personal_info USING btree (user_id);


--
-- Name: ix_policy_auto_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_auto_policy_id ON public.policy_term USING btree (auto_policy_id);


--
-- Name: ix_policy_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_branch_id ON public.policy_term USING btree (branch_id);


--
-- Name: ix_policy_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_client_customer_code ON public.policy_term USING btree (client_customer_code);


--
-- Name: ix_policy_identity_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_identity_client_customer_code ON public.policy USING btree (client_customer_code);


--
-- Name: ix_policy_identity_policy_number; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_identity_policy_number ON public.policy USING btree (policy_number);


--
-- Name: ix_policy_insureds_member_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_insureds_member_id ON public.policy_insureds USING btree (member_id);


--
-- Name: ix_policy_insureds_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_insureds_policy_id ON public.policy_insureds USING btree (policy_id);


--
-- Name: ix_policy_policy_identity_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_policy_identity_id ON public.policy_term USING btree (policy_id);


--
-- Name: ix_policy_policy_number; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_policy_number ON public.policy_term USING btree (policy_number);


--
-- Name: ix_policy_start_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_start_date ON public.policy_term USING btree (start_date);


--
-- Name: ix_policy_term_home_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_term_home_policy_id ON public.policy_term USING btree (home_policy_id);


--
-- Name: ix_policy_transactions_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_branch_id ON public.policy_transactions USING btree (branch_id);


--
-- Name: ix_policy_transactions_client_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_client_customer_code ON public.policy_transactions USING btree (client_customer_code);


--
-- Name: ix_policy_transactions_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_policy_id ON public.policy_transactions USING btree (policy_id);


--
-- Name: ix_policy_transactions_policy_number; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_policy_number ON public.policy_transactions USING btree (policy_number);


--
-- Name: ix_policy_transactions_statement_month; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_statement_month ON public.policy_transactions USING btree (statement_month);


--
-- Name: ix_policy_transactions_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_status ON public.policy_transactions USING btree (status);


--
-- Name: ix_policy_transactions_transaction_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_policy_transactions_transaction_category ON public.policy_transactions USING btree (transaction_category);


--
-- Name: ix_policy_unique_active_identity; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_policy_unique_active_identity ON public.policy_term USING btree (policy_id) WHERE (is_active = true);


--
-- Name: ix_policy_unique_active_policy_number; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_policy_unique_active_policy_number ON public.policy_term USING btree (policy_number) WHERE (is_active = true);


--
-- Name: ix_referral_referrer_customer_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_referral_referrer_customer_code ON public.referral USING btree (referrer_customer_code);


--
-- Name: ix_referral_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_referral_status ON public.referral USING btree (status);


--
-- Name: ix_refresh_tokens_jti; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_refresh_tokens_jti ON public.refresh_tokens USING btree (jti);


--
-- Name: ix_refresh_tokens_revoked; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_refresh_tokens_revoked ON public.refresh_tokens USING btree (revoked);


--
-- Name: ix_refresh_tokens_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_refresh_tokens_user_id ON public.refresh_tokens USING btree (user_id);


--
-- Name: ix_short_rate_cancellation_table_insurance_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_short_rate_cancellation_table_insurance_company_id ON public.short_rate_cancellation_table USING btree (insurance_company_id);


--
-- Name: ix_short_rate_cancellation_table_line_of_business_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_short_rate_cancellation_table_line_of_business_id ON public.short_rate_cancellation_table USING btree (line_of_business_id);


--
-- Name: ix_statement_items_policy_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_statement_items_policy_event_id ON public.statement_items USING btree (policy_event_id);


--
-- Name: ix_statement_items_policy_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_statement_items_policy_id ON public.statement_items USING btree (policy_id);


--
-- Name: ix_statement_items_statement_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_statement_items_statement_id ON public.statement_items USING btree (statement_id);


--
-- Name: ix_system_settings_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_system_settings_category ON public.system_settings USING btree (category);


--
-- Name: ix_system_settings_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_system_settings_key ON public.system_settings USING btree (key);


--
-- Name: ix_tax_bracket_year; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tax_bracket_year ON public.tax_bracket USING btree (year);


--
-- Name: ix_tax_category_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tax_category_is_active ON public.tax_category USING btree (is_active);


--
-- Name: ix_tax_category_value; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_tax_category_value ON public.tax_category USING btree (value);


--
-- Name: ix_tax_profile_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tax_profile_user_id ON public.tax_profile USING btree (user_id);


--
-- Name: ix_tax_profile_year; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tax_profile_year ON public.tax_profile USING btree (year);


--
-- Name: ix_token_blacklist_jti; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_token_blacklist_jti ON public.token_blacklist USING btree (jti);


--
-- Name: ix_token_blacklist_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_token_blacklist_user_id ON public.token_blacklist USING btree (user_id);


--
-- Name: ix_user_commission_agreements_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_commission_agreements_branch_id ON public.user_commission_agreements USING btree (branch_id);


--
-- Name: ix_user_commission_agreements_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_commission_agreements_user_id ON public.user_commission_agreements USING btree (user_id);


--
-- Name: ix_users_branch_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_branch_id ON public.users USING btree (branch_id);


--
-- Name: ix_users_brokerage_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_brokerage_id ON public.users USING btree (brokerage_id);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_google_sub; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_google_sub ON public.users USING btree (google_sub);


--
-- Name: ix_vehicle_expense_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_vehicle_expense_user_id ON public.vehicle_expense USING btree (user_id);


--
-- Name: ix_vehicle_expense_year; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_vehicle_expense_year ON public.vehicle_expense USING btree (year);


--
-- Name: uq_auto_vehicle_coverage_current; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_auto_vehicle_coverage_current ON public.auto_vehicle_coverage USING btree (auto_vehicle_id, coverage_code) WHERE (superseded_in_change_log_id IS NULL);


--
-- Name: ux_account_member_links_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ux_account_member_links_active ON public.account_member_links USING btree (customer_code, member_id) WHERE (end_date IS NULL);


--
-- Name: account_member_links account_member_links_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_member_links
    ADD CONSTRAINT account_member_links_customer_code_fkey FOREIGN KEY (customer_code) REFERENCES public.account(customer_code) ON DELETE CASCADE;


--
-- Name: account_member_links account_member_links_member_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_member_links
    ADD CONSTRAINT account_member_links_member_id_fkey FOREIGN KEY (member_id) REFERENCES public.account_members(id) ON DELETE CASCADE;


--
-- Name: account_members account_members_google_contact_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_members
    ADD CONSTRAINT account_members_google_contact_id_fkey FOREIGN KEY (google_contact_id) REFERENCES public.google_contact(id) ON DELETE SET NULL;


--
-- Name: auto_change_log auto_change_log_auto_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_change_log
    ADD CONSTRAINT auto_change_log_auto_policy_id_fkey FOREIGN KEY (auto_policy_id) REFERENCES public.auto_policy(id) ON DELETE CASCADE;


--
-- Name: auto_change_log auto_change_log_change_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_change_log
    ADD CONSTRAINT auto_change_log_change_document_id_fkey FOREIGN KEY (change_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: auto_change_log auto_change_log_linked_policy_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_change_log
    ADD CONSTRAINT auto_change_log_linked_policy_event_id_fkey FOREIGN KEY (linked_policy_event_id) REFERENCES public.policy_transactions(id);


--
-- Name: auto_driver auto_driver_auto_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver
    ADD CONSTRAINT auto_driver_auto_policy_id_fkey FOREIGN KEY (auto_policy_id) REFERENCES public.auto_policy(id) ON DELETE CASCADE;


--
-- Name: auto_driver auto_driver_created_in_change_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver
    ADD CONSTRAINT auto_driver_created_in_change_log_id_fkey FOREIGN KEY (created_in_change_log_id) REFERENCES public.auto_change_log(id) ON DELETE SET NULL;


--
-- Name: auto_driver auto_driver_principal_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver
    ADD CONSTRAINT auto_driver_principal_vehicle_id_fkey FOREIGN KEY (principal_vehicle_id) REFERENCES public.auto_vehicle(id) ON DELETE SET NULL;


--
-- Name: auto_driver auto_driver_removed_in_change_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver
    ADD CONSTRAINT auto_driver_removed_in_change_log_id_fkey FOREIGN KEY (removed_in_change_log_id) REFERENCES public.auto_change_log(id) ON DELETE SET NULL;


--
-- Name: auto_policy auto_policy_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_policy
    ADD CONSTRAINT auto_policy_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE SET NULL;


--
-- Name: auto_policy auto_policy_linked_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_policy
    ADD CONSTRAINT auto_policy_linked_policy_id_fkey FOREIGN KEY (linked_policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: auto_vehicle auto_vehicle_auto_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle
    ADD CONSTRAINT auto_vehicle_auto_policy_id_fkey FOREIGN KEY (auto_policy_id) REFERENCES public.auto_policy(id) ON DELETE CASCADE;


--
-- Name: auto_vehicle_coverage auto_vehicle_coverage_auto_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle_coverage
    ADD CONSTRAINT auto_vehicle_coverage_auto_vehicle_id_fkey FOREIGN KEY (auto_vehicle_id) REFERENCES public.auto_vehicle(id) ON DELETE CASCADE;


--
-- Name: auto_vehicle_coverage auto_vehicle_coverage_created_in_change_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle_coverage
    ADD CONSTRAINT auto_vehicle_coverage_created_in_change_log_id_fkey FOREIGN KEY (created_in_change_log_id) REFERENCES public.auto_change_log(id) ON DELETE SET NULL;


--
-- Name: auto_vehicle_coverage auto_vehicle_coverage_superseded_in_change_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle_coverage
    ADD CONSTRAINT auto_vehicle_coverage_superseded_in_change_log_id_fkey FOREIGN KEY (superseded_in_change_log_id) REFERENCES public.auto_change_log(id) ON DELETE SET NULL;


--
-- Name: auto_vehicle auto_vehicle_created_in_change_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle
    ADD CONSTRAINT auto_vehicle_created_in_change_log_id_fkey FOREIGN KEY (created_in_change_log_id) REFERENCES public.auto_change_log(id) ON DELETE SET NULL;


--
-- Name: auto_vehicle auto_vehicle_removed_in_change_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_vehicle
    ADD CONSTRAINT auto_vehicle_removed_in_change_log_id_fkey FOREIGN KEY (removed_in_change_log_id) REFERENCES public.auto_change_log(id) ON DELETE SET NULL;


--
-- Name: billing_ledger billing_ledger_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.billing_ledger
    ADD CONSTRAINT billing_ledger_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: billing_ledger billing_ledger_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.billing_ledger
    ADD CONSTRAINT billing_ledger_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE SET NULL;


--
-- Name: billing_ledger billing_ledger_policy_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.billing_ledger
    ADD CONSTRAINT billing_ledger_policy_event_id_fkey FOREIGN KEY (policy_event_id) REFERENCES public.policy_transactions(id);


--
-- Name: billing_ledger billing_ledger_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.billing_ledger
    ADD CONSTRAINT billing_ledger_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE CASCADE;


--
-- Name: branches branches_brokerage_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.branches
    ADD CONSTRAINT branches_brokerage_id_fkey FOREIGN KEY (brokerage_id) REFERENCES public.brokerages(id) ON DELETE CASCADE;


--
-- Name: branches branches_commission_structure_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.branches
    ADD CONSTRAINT branches_commission_structure_id_fkey FOREIGN KEY (commission_structure_id) REFERENCES public.commission_structures(id);


--
-- Name: branches branches_manager_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.branches
    ADD CONSTRAINT branches_manager_user_id_fkey FOREIGN KEY (manager_user_id) REFERENCES public.users(id);


--
-- Name: branches branches_parent_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.branches
    ADD CONSTRAINT branches_parent_branch_id_fkey FOREIGN KEY (parent_branch_id) REFERENCES public.branches(id);


--
-- Name: brokerage_branch_agreements brokerage_branch_agreements_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerage_branch_agreements
    ADD CONSTRAINT brokerage_branch_agreements_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE CASCADE;


--
-- Name: brokerage_branch_agreements brokerage_branch_agreements_brokerage_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerage_branch_agreements
    ADD CONSTRAINT brokerage_branch_agreements_brokerage_id_fkey FOREIGN KEY (brokerage_id) REFERENCES public.brokerages(id) ON DELETE CASCADE;


--
-- Name: brokerage_branch_agreements brokerage_branch_agreements_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerage_branch_agreements
    ADD CONSTRAINT brokerage_branch_agreements_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: brokerages brokerages_default_commission_structure_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.brokerages
    ADD CONSTRAINT brokerages_default_commission_structure_id_fkey FOREIGN KEY (default_commission_structure_id) REFERENCES public.commission_structures(id);


--
-- Name: budget_month budget_month_budget_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_month
    ADD CONSTRAINT budget_month_budget_id_fkey FOREIGN KEY (budget_id) REFERENCES public.budget(id) ON DELETE CASCADE;


--
-- Name: budget budget_tax_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget
    ADD CONSTRAINT budget_tax_category_id_fkey FOREIGN KEY (tax_category_id) REFERENCES public.tax_category(id);


--
-- Name: budget budget_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget
    ADD CONSTRAINT budget_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: client_activities client_activities_assigned_to_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_assigned_to_user_id_fkey FOREIGN KEY (assigned_to_user_id) REFERENCES public.users(id);


--
-- Name: client_activities client_activities_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code);


--
-- Name: client_activities client_activities_closed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_closed_by_user_id_fkey FOREIGN KEY (closed_by_user_id) REFERENCES public.users(id);


--
-- Name: client_activities client_activities_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id);


--
-- Name: client_activities client_activities_related_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_related_document_id_fkey FOREIGN KEY (related_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: client_activities client_activities_related_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_activities
    ADD CONSTRAINT client_activities_related_policy_id_fkey FOREIGN KEY (related_policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: account client_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT client_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE SET NULL;


--
-- Name: account client_brokerage_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT client_brokerage_id_fkey FOREIGN KEY (brokerage_id) REFERENCES public.brokerages(id) ON DELETE SET NULL;


--
-- Name: client_document client_document_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_document
    ADD CONSTRAINT client_document_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code);


--
-- Name: client_document client_document_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.client_document
    ADD CONSTRAINT client_document_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id);


--
-- Name: account client_writing_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT client_writing_user_id_fkey FOREIGN KEY (writing_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: coverage_templates commapp_application_types_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coverage_templates
    ADD CONSTRAINT commapp_application_types_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.commapp_document_templates(id);


--
-- Name: template_section_components commapp_step_components_form_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_section_components
    ADD CONSTRAINT commapp_step_components_form_component_id_fkey FOREIGN KEY (form_component_id) REFERENCES public.commapp_form_components(id);


--
-- Name: template_section_components commapp_step_components_wizard_step_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_section_components
    ADD CONSTRAINT commapp_step_components_wizard_step_id_fkey FOREIGN KEY (wizard_step_id) REFERENCES public.template_sections(id) ON DELETE CASCADE;


--
-- Name: commercial_coverage_change_log commercial_coverage_change_log_change_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_coverage_change_log
    ADD CONSTRAINT commercial_coverage_change_log_change_document_id_fkey FOREIGN KEY (change_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: commercial_coverage_change_log commercial_coverage_change_log_coverage_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_coverage_change_log
    ADD CONSTRAINT commercial_coverage_change_log_coverage_id_fkey FOREIGN KEY (coverage_id) REFERENCES public.commercial_policy_coverage(id) ON DELETE CASCADE;


--
-- Name: commercial_coverage_change_log commercial_coverage_change_log_linked_policy_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_coverage_change_log
    ADD CONSTRAINT commercial_coverage_change_log_linked_policy_event_id_fkey FOREIGN KEY (linked_policy_event_id) REFERENCES public.policy_transactions(id);


--
-- Name: commapp_document_templates commercial_document_templates_parent_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commapp_document_templates
    ADD CONSTRAINT commercial_document_templates_parent_template_id_fkey FOREIGN KEY (parent_template_id) REFERENCES public.commapp_document_templates(id);


--
-- Name: commercial_policy_coverage commercial_policy_coverage_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage
    ADD CONSTRAINT commercial_policy_coverage_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id);


--
-- Name: commercial_policy_coverage_location commercial_policy_coverage_location_coverage_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage_location
    ADD CONSTRAINT commercial_policy_coverage_location_coverage_id_fkey FOREIGN KEY (coverage_id) REFERENCES public.commercial_policy_coverage(id) ON DELETE CASCADE;


--
-- Name: commercial_policy_coverage commercial_policy_coverage_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage
    ADD CONSTRAINT commercial_policy_coverage_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: commission_allocations commission_allocations_calculated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_allocations
    ADD CONSTRAINT commission_allocations_calculated_by_fkey FOREIGN KEY (calculated_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: commission_allocations commission_allocations_transaction_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_allocations
    ADD CONSTRAINT commission_allocations_transaction_id_fkey FOREIGN KEY (transaction_id) REFERENCES public.policy_transactions(id) ON DELETE CASCADE;


--
-- Name: commission_calculations commission_calculations_calculated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_calculations
    ADD CONSTRAINT commission_calculations_calculated_by_fkey FOREIGN KEY (calculated_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: commission_calculations commission_calculations_commission_structure_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_calculations
    ADD CONSTRAINT commission_calculations_commission_structure_id_fkey FOREIGN KEY (commission_structure_id) REFERENCES public.commission_structures(id);


--
-- Name: commission_calculations commission_calculations_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_calculations
    ADD CONSTRAINT commission_calculations_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE CASCADE;


--
-- Name: commission_company_agreements commission_company_agreements_commission_structure_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_company_agreements
    ADD CONSTRAINT commission_company_agreements_commission_structure_id_fkey FOREIGN KEY (commission_structure_id) REFERENCES public.commission_structures(id) ON DELETE SET NULL;


--
-- Name: commission_company_agreements commission_company_agreements_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_company_agreements
    ADD CONSTRAINT commission_company_agreements_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: commission_company_agreements commission_company_agreements_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_company_agreements
    ADD CONSTRAINT commission_company_agreements_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE CASCADE;


--
-- Name: commission_company_agreements commission_company_agreements_policy_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_company_agreements
    ADD CONSTRAINT commission_company_agreements_policy_type_id_fkey FOREIGN KEY (line_of_business_id) REFERENCES public.policy_type(id) ON DELETE CASCADE;


--
-- Name: commission_structures commission_structures_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_structures
    ADD CONSTRAINT commission_structures_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE CASCADE;


--
-- Name: commission_structures commission_structures_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_structures
    ADD CONSTRAINT commission_structures_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: commission_structures commission_structures_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commission_structures
    ADD CONSTRAINT commission_structures_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: debt debt_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt
    ADD CONSTRAINT debt_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: document_generation_log document_generation_log_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_generation_log
    ADD CONSTRAINT document_generation_log_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: document_generation_log document_generation_log_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_generation_log
    ADD CONSTRAINT document_generation_log_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.document_templates(id);


--
-- Name: documents documents_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code) ON DELETE CASCADE;


--
-- Name: documents documents_document_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_document_category_id_fkey FOREIGN KEY (document_category_id) REFERENCES public.document_categories(id);


--
-- Name: documents documents_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: documents documents_tax_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_tax_category_id_fkey FOREIGN KEY (tax_category_id) REFERENCES public.tax_category(id);


--
-- Name: documents documents_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.document_templates(id) ON DELETE SET NULL;


--
-- Name: documents documents_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: auto_driver fk_auto_driver_member_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_driver
    ADD CONSTRAINT fk_auto_driver_member_id FOREIGN KEY (member_id) REFERENCES public.account_members(id) ON DELETE RESTRICT;


--
-- Name: auto_policy fk_auto_policy_branch_id_branches; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auto_policy
    ADD CONSTRAINT fk_auto_policy_branch_id_branches FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE SET NULL;


--
-- Name: commercial_policy_coverage fk_commercial_policy_coverage_application_type_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.commercial_policy_coverage
    ADD CONSTRAINT fk_commercial_policy_coverage_application_type_id FOREIGN KEY (application_type_id) REFERENCES public.coverage_templates(id) ON DELETE SET NULL;


--
-- Name: document_templates fk_document_templates_coverage_template_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_templates
    ADD CONSTRAINT fk_document_templates_coverage_template_id FOREIGN KEY (coverage_template_id) REFERENCES public.coverage_templates(id) ON DELETE SET NULL;


--
-- Name: google_contact fk_google_contact_matched_insurance_company; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact
    ADD CONSTRAINT fk_google_contact_matched_insurance_company FOREIGN KEY (matched_insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE SET NULL;


--
-- Name: google_contact fk_google_contact_matched_member; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact
    ADD CONSTRAINT fk_google_contact_matched_member FOREIGN KEY (matched_member_id) REFERENCES public.account_members(id) ON DELETE SET NULL;


--
-- Name: home_policy_change_log fk_home_policy_change_log_home_policy_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_change_log
    ADD CONSTRAINT fk_home_policy_change_log_home_policy_id FOREIGN KEY (home_policy_id) REFERENCES public.home_policy(id) ON DELETE CASCADE;


--
-- Name: home_policy_details fk_home_policy_details_home_policy_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_details
    ADD CONSTRAINT fk_home_policy_details_home_policy_id FOREIGN KEY (home_policy_id) REFERENCES public.home_policy(id) ON DELETE CASCADE;


--
-- Name: insurance_company fk_insurance_company_google_contact; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurance_company
    ADD CONSTRAINT fk_insurance_company_google_contact FOREIGN KEY (google_contact_id) REFERENCES public.google_contact(id) ON DELETE SET NULL;


--
-- Name: policy_term fk_policy_term_home_policy_id_home_policy; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT fk_policy_term_home_policy_id_home_policy FOREIGN KEY (home_policy_id) REFERENCES public.home_policy(id) ON DELETE SET NULL;


--
-- Name: policy_type fk_policy_type_coverage_template_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_type
    ADD CONSTRAINT fk_policy_type_coverage_template_id FOREIGN KEY (coverage_template_id) REFERENCES public.coverage_templates(id) ON DELETE SET NULL;


--
-- Name: google_contact_clients google_contact_clients_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact_clients
    ADD CONSTRAINT google_contact_clients_customer_code_fkey FOREIGN KEY (customer_code) REFERENCES public.account(customer_code) ON DELETE CASCADE;


--
-- Name: google_contact_clients google_contact_clients_google_contact_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact_clients
    ADD CONSTRAINT google_contact_clients_google_contact_id_fkey FOREIGN KEY (google_contact_id) REFERENCES public.google_contact(id) ON DELETE CASCADE;


--
-- Name: google_contact google_contact_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_contact
    ADD CONSTRAINT google_contact_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: home_office_expense home_office_expense_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_expense
    ADD CONSTRAINT home_office_expense_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: home_office_settings home_office_settings_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_office_settings
    ADD CONSTRAINT home_office_settings_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: home_policy home_policy_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy
    ADD CONSTRAINT home_policy_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE SET NULL;


--
-- Name: home_policy_change_log home_policy_change_log_change_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_change_log
    ADD CONSTRAINT home_policy_change_log_change_document_id_fkey FOREIGN KEY (change_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: home_policy_change_log home_policy_change_log_linked_policy_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy_change_log
    ADD CONSTRAINT home_policy_change_log_linked_policy_event_id_fkey FOREIGN KEY (linked_policy_event_id) REFERENCES public.policy_transactions(id);


--
-- Name: home_policy home_policy_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy
    ADD CONSTRAINT home_policy_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE SET NULL;


--
-- Name: home_policy home_policy_linked_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_policy
    ADD CONSTRAINT home_policy_linked_policy_id_fkey FOREIGN KEY (linked_policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: insurer_statements insurer_statements_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurer_statements
    ADD CONSTRAINT insurer_statements_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE CASCADE;


--
-- Name: insurer_statements insurer_statements_reconciled_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurer_statements
    ADD CONSTRAINT insurer_statements_reconciled_by_fkey FOREIGN KEY (reconciled_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: insurer_statements insurer_statements_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.insurer_statements
    ADD CONSTRAINT insurer_statements_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: marketing_automation marketing_automation_email_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation
    ADD CONSTRAINT marketing_automation_email_template_id_fkey FOREIGN KEY (email_template_id) REFERENCES public.email_template(id) ON DELETE SET NULL;


--
-- Name: marketing_automation_log marketing_automation_log_automation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation_log
    ADD CONSTRAINT marketing_automation_log_automation_id_fkey FOREIGN KEY (automation_id) REFERENCES public.marketing_automation(id) ON DELETE CASCADE;


--
-- Name: marketing_automation_log marketing_automation_log_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation_log
    ADD CONSTRAINT marketing_automation_log_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code) ON DELETE SET NULL;


--
-- Name: marketing_automation_log marketing_automation_log_email_send_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation_log
    ADD CONSTRAINT marketing_automation_log_email_send_id_fkey FOREIGN KEY (email_send_id) REFERENCES public.marketing_email_send(id) ON DELETE SET NULL;


--
-- Name: marketing_automation_log marketing_automation_log_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation_log
    ADD CONSTRAINT marketing_automation_log_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: marketing_automation marketing_automation_segment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_automation
    ADD CONSTRAINT marketing_automation_segment_id_fkey FOREIGN KEY (segment_id) REFERENCES public.marketing_segment(id) ON DELETE SET NULL;


--
-- Name: marketing_campaign marketing_campaign_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_campaign
    ADD CONSTRAINT marketing_campaign_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: marketing_campaign marketing_campaign_email_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_campaign
    ADD CONSTRAINT marketing_campaign_email_template_id_fkey FOREIGN KEY (email_template_id) REFERENCES public.email_template(id) ON DELETE SET NULL;


--
-- Name: marketing_campaign marketing_campaign_segment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_campaign
    ADD CONSTRAINT marketing_campaign_segment_id_fkey FOREIGN KEY (segment_id) REFERENCES public.marketing_segment(id) ON DELETE SET NULL;


--
-- Name: marketing_email_send marketing_email_send_automation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_email_send
    ADD CONSTRAINT marketing_email_send_automation_id_fkey FOREIGN KEY (automation_id) REFERENCES public.marketing_automation(id) ON DELETE SET NULL;


--
-- Name: marketing_email_send marketing_email_send_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_email_send
    ADD CONSTRAINT marketing_email_send_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.marketing_campaign(id) ON DELETE CASCADE;


--
-- Name: marketing_email_send marketing_email_send_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.marketing_email_send
    ADD CONSTRAINT marketing_email_send_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code) ON DELETE SET NULL;


--
-- Name: personal_info personal_info_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.personal_info
    ADD CONSTRAINT personal_info_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: policy_term policy_auto_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_auto_policy_id_fkey FOREIGN KEY (auto_policy_id) REFERENCES public.auto_policy(id) ON DELETE SET NULL;


--
-- Name: policy_term policy_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id);


--
-- Name: policy_term policy_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code);


--
-- Name: policy_term policy_commission_agreement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_commission_agreement_id_fkey FOREIGN KEY (commission_agreement_id) REFERENCES public.commission_company_agreements(id) ON DELETE SET NULL;


--
-- Name: policy policy_identity_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE SET NULL;


--
-- Name: policy policy_identity_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code);


--
-- Name: policy policy_identity_current_term_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_current_term_id_fkey FOREIGN KEY (current_term_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: policy policy_identity_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id);


--
-- Name: policy policy_identity_line_of_business_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_line_of_business_id_fkey FOREIGN KEY (line_of_business_id) REFERENCES public.policy_type(id);


--
-- Name: policy policy_identity_writing_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy
    ADD CONSTRAINT policy_identity_writing_user_id_fkey FOREIGN KEY (writing_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: policy_term policy_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id);


--
-- Name: policy_insureds policy_insureds_member_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_insureds
    ADD CONSTRAINT policy_insureds_member_id_fkey FOREIGN KEY (member_id) REFERENCES public.account_members(id) ON DELETE CASCADE;


--
-- Name: policy_insureds policy_insureds_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_insureds
    ADD CONSTRAINT policy_insureds_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE CASCADE;


--
-- Name: policy_term policy_line_of_business_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_line_of_business_id_fkey FOREIGN KEY (line_of_business_id) REFERENCES public.policy_type(id);


--
-- Name: policy_term policy_policy_identity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_policy_identity_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy(id);


--
-- Name: policy_term policy_servicing_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_servicing_user_id_fkey FOREIGN KEY (servicing_user_id) REFERENCES public.users(id);


--
-- Name: policy_transactions policy_transactions_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE SET NULL;


--
-- Name: policy_transactions policy_transactions_client_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_client_customer_code_fkey FOREIGN KEY (client_customer_code) REFERENCES public.account(customer_code) ON DELETE SET NULL;


--
-- Name: policy_transactions policy_transactions_commission_agreement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_commission_agreement_id_fkey FOREIGN KEY (commission_agreement_id) REFERENCES public.commission_company_agreements(id) ON DELETE SET NULL;


--
-- Name: policy_transactions policy_transactions_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id);


--
-- Name: policy_transactions policy_transactions_line_of_business_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_line_of_business_id_fkey FOREIGN KEY (line_of_business_id) REFERENCES public.policy_type(id);


--
-- Name: policy_transactions policy_transactions_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE CASCADE;


--
-- Name: policy_transactions policy_transactions_processed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_processed_by_user_id_fkey FOREIGN KEY (processed_by_user_id) REFERENCES public.users(id);


--
-- Name: policy_transactions policy_transactions_reconciled_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_reconciled_by_fkey FOREIGN KEY (reconciled_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: policy_transactions policy_transactions_writing_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_transactions
    ADD CONSTRAINT policy_transactions_writing_user_id_fkey FOREIGN KEY (writing_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: policy_term policy_writing_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.policy_term
    ADD CONSTRAINT policy_writing_user_id_fkey FOREIGN KEY (writing_user_id) REFERENCES public.users(id);


--
-- Name: referral referral_converted_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.referral
    ADD CONSTRAINT referral_converted_customer_code_fkey FOREIGN KEY (converted_customer_code) REFERENCES public.account(customer_code);


--
-- Name: referral referral_referrer_customer_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.referral
    ADD CONSTRAINT referral_referrer_customer_code_fkey FOREIGN KEY (referrer_customer_code) REFERENCES public.account(customer_code);


--
-- Name: refresh_tokens refresh_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: roles_users roles_users_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles_users
    ADD CONSTRAINT roles_users_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: roles_users roles_users_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles_users
    ADD CONSTRAINT roles_users_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: short_rate_cancellation_table short_rate_cancellation_table_insurance_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.short_rate_cancellation_table
    ADD CONSTRAINT short_rate_cancellation_table_insurance_company_id_fkey FOREIGN KEY (insurance_company_id) REFERENCES public.insurance_company(id) ON DELETE CASCADE;


--
-- Name: short_rate_cancellation_table short_rate_cancellation_table_line_of_business_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.short_rate_cancellation_table
    ADD CONSTRAINT short_rate_cancellation_table_line_of_business_id_fkey FOREIGN KEY (line_of_business_id) REFERENCES public.policy_type(id) ON DELETE SET NULL;


--
-- Name: statement_items statement_items_ledger_entry_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.statement_items
    ADD CONSTRAINT statement_items_ledger_entry_id_fkey FOREIGN KEY (ledger_entry_id) REFERENCES public.billing_ledger(id) ON DELETE SET NULL;


--
-- Name: statement_items statement_items_policy_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.statement_items
    ADD CONSTRAINT statement_items_policy_event_id_fkey FOREIGN KEY (policy_event_id) REFERENCES public.policy_transactions(id);


--
-- Name: statement_items statement_items_policy_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.statement_items
    ADD CONSTRAINT statement_items_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.policy_term(id) ON DELETE SET NULL;


--
-- Name: statement_items statement_items_statement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.statement_items
    ADD CONSTRAINT statement_items_statement_id_fkey FOREIGN KEY (statement_id) REFERENCES public.insurer_statements(id) ON DELETE CASCADE;


--
-- Name: tax_profile tax_profile_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_profile
    ADD CONSTRAINT tax_profile_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: token_blacklist token_blacklist_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_blacklist
    ADD CONSTRAINT token_blacklist_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: user_commission_agreements user_commission_agreements_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_commission_agreements
    ADD CONSTRAINT user_commission_agreements_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE CASCADE;


--
-- Name: user_commission_agreements user_commission_agreements_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_commission_agreements
    ADD CONSTRAINT user_commission_agreements_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: user_commission_agreements user_commission_agreements_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_commission_agreements
    ADD CONSTRAINT user_commission_agreements_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: users users_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.branches(id);


--
-- Name: users users_brokerage_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_brokerage_id_fkey FOREIGN KEY (brokerage_id) REFERENCES public.brokerages(id);


--
-- Name: users users_default_commission_structure_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_default_commission_structure_id_fkey FOREIGN KEY (default_commission_structure_id) REFERENCES public.commission_structures(id);


--
-- Name: users users_reports_to_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_reports_to_user_id_fkey FOREIGN KEY (reports_to_user_id) REFERENCES public.users(id);


--
-- Name: vehicle_expense vehicle_expense_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vehicle_expense
    ADD CONSTRAINT vehicle_expense_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- PostgreSQL database dump complete
--

\unrestrict utCAfxOuOtF2EKtV3y76tOhzUJbzSds6fkhbmMnkWaaJialtqCLQ2fcauAwgCwY

