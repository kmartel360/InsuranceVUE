-- Adminer 5.4.1 PostgreSQL 15.15 dump

DROP TABLE IF EXISTS "alembic_version";
CREATE TABLE "public"."alembic_version" (
    "version_num" character varying(32) NOT NULL,
    CONSTRAINT "alembic_version_pkc" PRIMARY KEY ("version_num")
)
WITH (oids = false);

INSERT INTO "alembic_version" ("version_num") VALUES
('ddffcde98e95');

DROP TABLE IF EXISTS "audit_logs";
DROP SEQUENCE IF EXISTS audit_logs_id_seq;
CREATE SEQUENCE audit_logs_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."audit_logs" (
    "id" integer DEFAULT nextval('audit_logs_id_seq') NOT NULL,
    "operator" character varying(128) NOT NULL,
    "operation" character varying(64) NOT NULL,
    "entity_type" character varying(64) NOT NULL,
    "entity_id" character varying(128) NOT NULL,
    "changes" text,
    "note" text,
    "timestamp" timestamp NOT NULL,
    CONSTRAINT "audit_logs_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

INSERT INTO "audit_logs" ("id", "operator", "operation", "entity_type", "entity_id", "changes", "note", "timestamp") VALUES
(1,	'system',	'update',	'client',	'158317',	'{"phone": {"old": "", "new": "2267892518"}, "email": {"old": "", "new": "kevin.martel360@gmail.com"}, "address": {"old": null, "new": "38 BIRMINGHAM DRIVE"}, "city": {"old": "", "new": "Cambridge"}, "postal_code": {"old": "", "new": "N1R 0C7"}}',	'Updated 5 field(s)',	'2026-01-08 18:50:45.485127'),
(2,	'system',	'update',	'client',	'834202',	'{"address": {"old": null, "new": "200 Dodson Road"}, "city": {"old": null, "new": "Barrie"}, "province": {"old": null, "new": "ON"}, "postal_code": {"old": null, "new": "L4N4K1"}}',	'Updated 4 field(s)',	'2026-01-09 19:47:30.316469'),
(3,	'system',	'update',	'client',	'261689',	'{"name": {"old": "Brod, Edit", "new": "Broci, Edit"}, "province": {"old": null, "new": "ON"}}',	'Updated 2 field(s)',	'2026-01-12 14:06:30.328817'),
(5,	'system',	'update',	'client',	'545589',	'{"name": {"old": "Belore, Chris", "new": "Belore, Chris & Lynn"}, "first_name_2": {"old": null, "new": "Lynn"}, "last_name_2": {"old": null, "new": "Belore"}, "province": {"old": null, "new": "ON"}}',	'Updated 4 field(s)',	'2026-01-13 21:45:34.456979'),
(6,	'kmartel@all-risks.com',	'update',	'client',	'158317',	'{"address1": {"old": "", "new": "38 Birmingham Drive"}}',	'Updated 1 field(s)',	'2026-01-14 14:41:34.411729'),
(7,	'system',	'update',	'client',	'676507',	'{"customer_type": {"old": "personal", "new": "commercial"}, "name": {"old": "Buric, Marinko", "new": "Marinko Buric"}, "company_name": {"old": null, "new": "Marinko Buric"}, "contact": {"old": null, "new": "Marinko"}, "phone": {"old": null, "new": "4168873855"}, "email": {"old": null, "new": "zrina15@hotmail.com"}, "address": {"old": null, "new": "305 Eaton St"}, "address1": {"old": null, "new": "305 Eaton St"}, "city": {"old": null, "new": "Georgetown"}, "province": {"old": null, "new": "ON"}, "postal_code": {"old": null, "new": "L7G6N7"}}',	'Updated 11 field(s)',	'2026-01-14 16:34:30.563475'),
(8,	'system',	'update',	'client',	'706308',	'{"customer_type": {"old": "personal", "new": "commercial"}, "name": {"old": "BRAD FURLONG", "new": "Brad Furlong"}, "company_name": {"old": null, "new": "Brad Furlong"}, "province": {"old": null, "new": "ON"}}',	'Updated 4 field(s)',	'2026-01-14 16:35:53.041552'),
(9,	'kmartel@all-risks.com',	'update',	'client',	'195387',	'{"first_name_2": {"old": null, "new": "Robert"}, "last_name_2": {"old": null, "new": "Coyle"}, "province": {"old": null, "new": "ON"}}',	'Updated 3 field(s)',	'2026-01-15 20:06:00.358241'),
(10,	'system',	'update',	'client',	'777465',	'{"address": {"old": null, "new": "386 Bering Ave"}, "address1": {"old": null, "new": "386 Bering Ave"}, "city": {"old": null, "new": "Etobicoke"}, "province": {"old": null, "new": "ON"}, "postal_code": {"old": null, "new": "M8Z3A9"}}',	'Updated 5 field(s)',	'2026-01-15 21:03:50.448958');

DROP TABLE IF EXISTS "budget";
DROP SEQUENCE IF EXISTS budget_id_seq;
CREATE SEQUENCE budget_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."budget" (
    "id" integer DEFAULT nextval('budget_id_seq') NOT NULL,
    "user_id" integer NOT NULL,
    "category" character varying(128) NOT NULL,
    "tax_category_id" integer,
    "year" integer NOT NULL,
    "is_deductible" boolean,
    "description" character varying(256),
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "budget_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_budget_user_id ON public.budget USING btree (user_id);

CREATE INDEX ix_budget_year ON public.budget USING btree (year);

CREATE INDEX ix_budget_tax_category_id ON public.budget USING btree (tax_category_id);

INSERT INTO "budget" ("id", "user_id", "category", "tax_category_id", "year", "is_deductible", "description", "created_at", "updated_at") VALUES
(1,	2,	'Auto',	19,	2025,	'1',	'GV70 Lease',	'2026-01-12',	'2026-01-12'),
(2,	2,	'Rent',	26,	2025,	'1',	'Rent',	'2026-01-12',	'2026-01-12'),
(3,	2,	'Auto Insurance',	15,	2025,	'1',	'CAA Auto Insurance',	'2026-01-12',	'2026-01-12'),
(4,	2,	'Heat',	20,	2025,	'1',	'Enbridge Gas',	'2026-01-12',	'2026-01-12'),
(5,	2,	'Electricity',	21,	2025,	'1',	'Grandbridge Energy',	'2026-01-12',	'2026-01-12'),
(6,	2,	'Internet',	27,	2025,	'1',	'Rogers Internet',	'2026-01-12',	'2026-01-12'),
(7,	2,	'Telus',	8,	2025,	'1',	'Cell Phone',	'2026-01-12',	'2026-01-12'),
(8,	2,	'Home Insurance',	22,	2025,	'1',	'CAA Home Insurance',	'2026-01-12',	'2026-01-12'),
(12,	2,	'Auto',	19,	2026,	'1',	'GV70 Lease',	'2026-01-12',	'2026-01-12'),
(13,	2,	'Rent',	26,	2026,	'1',	'Rent',	'2026-01-12',	'2026-01-12'),
(14,	2,	'Auto Insurance',	15,	2026,	'1',	'CAA Auto Insurance',	'2026-01-12',	'2026-01-12'),
(15,	2,	'Heat',	20,	2026,	'1',	'Enbridge Gas',	'2026-01-12',	'2026-01-12'),
(16,	2,	'Electricity',	21,	2026,	'1',	'Grandbridge Energy',	'2026-01-12',	'2026-01-12'),
(17,	2,	'Internet',	27,	2026,	'1',	'Rogers Internet',	'2026-01-12',	'2026-01-12'),
(18,	2,	'Telus',	8,	2026,	'1',	'Cell Phone',	'2026-01-12',	'2026-01-12'),
(19,	2,	'Home Insurance',	22,	2026,	'1',	'CAA Home Insurance',	'2026-01-12',	'2026-01-12');

DROP TABLE IF EXISTS "budget_month";
DROP SEQUENCE IF EXISTS budget_month_id_seq;
CREATE SEQUENCE budget_month_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."budget_month" (
    "id" integer DEFAULT nextval('budget_month_id_seq') NOT NULL,
    "budget_id" integer NOT NULL,
    "month" integer NOT NULL,
    "amount" numeric(12,2) NOT NULL,
    "notes" character varying(512),
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "budget_month_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX uq_budget_month_budget_month ON public.budget_month USING btree (budget_id, month);

CREATE INDEX ix_budget_month_budget_id ON public.budget_month USING btree (budget_id);

CREATE INDEX ix_budget_month_month ON public.budget_month USING btree (month);

INSERT INTO "budget_month" ("id", "budget_id", "month", "amount", "notes", "created_at", "updated_at") VALUES
(1,	1,	1,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(2,	1,	2,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(3,	1,	3,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(4,	1,	4,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(5,	1,	5,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(6,	1,	6,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(7,	1,	7,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(8,	1,	8,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(9,	1,	9,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(10,	1,	10,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(11,	1,	11,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(12,	1,	12,	880.30,	'',	'2026-01-12',	'2026-01-12'),
(13,	2,	1,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(14,	2,	2,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(15,	2,	3,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(16,	2,	4,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(17,	2,	5,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(18,	2,	6,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(19,	2,	7,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(20,	2,	8,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(21,	2,	9,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(22,	2,	10,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(23,	2,	11,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(24,	2,	12,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(25,	3,	1,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(26,	3,	2,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(27,	3,	3,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(28,	3,	4,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(29,	3,	5,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(30,	3,	6,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(31,	3,	7,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(32,	3,	8,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(33,	3,	9,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(34,	3,	10,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(35,	3,	11,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(36,	3,	12,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(37,	4,	1,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(38,	4,	2,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(39,	4,	3,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(40,	4,	4,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(41,	4,	5,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(42,	4,	6,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(43,	4,	7,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(44,	4,	8,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(45,	4,	9,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(46,	4,	10,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(47,	4,	11,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(48,	4,	12,	68.00,	'',	'2026-01-12',	'2026-01-12'),
(49,	5,	1,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(50,	5,	2,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(51,	5,	3,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(52,	5,	4,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(53,	5,	5,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(54,	5,	6,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(55,	5,	7,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(56,	5,	8,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(57,	5,	9,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(58,	5,	10,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(59,	5,	11,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(60,	5,	12,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(61,	6,	1,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(62,	6,	2,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(63,	6,	3,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(64,	6,	4,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(65,	6,	5,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(66,	6,	6,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(67,	6,	7,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(68,	6,	8,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(69,	6,	9,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(70,	6,	10,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(71,	6,	11,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(72,	6,	12,	135.38,	'',	'2026-01-12',	'2026-01-12'),
(73,	7,	1,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(74,	7,	2,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(75,	7,	3,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(76,	7,	4,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(77,	7,	5,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(78,	7,	6,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(79,	7,	7,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(80,	7,	8,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(81,	7,	9,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(82,	7,	10,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(83,	7,	11,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(84,	7,	12,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(85,	8,	1,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(86,	8,	2,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(87,	8,	3,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(88,	8,	4,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(89,	8,	5,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(90,	8,	6,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(91,	8,	7,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(92,	8,	8,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(93,	8,	9,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(94,	8,	10,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(95,	8,	11,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(96,	8,	12,	32.00,	'',	'2026-01-12',	'2026-01-12'),
(122,	12,	1,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(123,	12,	2,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(124,	12,	3,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(125,	12,	4,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(126,	12,	5,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(127,	12,	6,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(128,	12,	7,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(129,	12,	8,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(130,	12,	9,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(131,	12,	10,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(132,	12,	11,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(133,	12,	12,	880.83,	'',	'2026-01-12',	'2026-01-12'),
(134,	13,	1,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(135,	13,	2,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(136,	13,	3,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(137,	13,	4,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(138,	13,	5,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(139,	13,	6,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(140,	13,	7,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(141,	13,	8,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(142,	13,	9,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(143,	13,	10,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(144,	13,	11,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(145,	13,	12,	2900.00,	'',	'2026-01-12',	'2026-01-12'),
(146,	17,	1,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(147,	17,	2,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(148,	17,	3,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(149,	17,	4,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(150,	17,	5,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(151,	17,	6,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(152,	17,	7,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(153,	17,	8,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(154,	17,	9,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(155,	17,	10,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(156,	17,	11,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(157,	17,	12,	135.09,	'',	'2026-01-12',	'2026-01-12'),
(158,	14,	1,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(159,	14,	2,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(160,	14,	3,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(161,	14,	4,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(162,	14,	5,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(163,	14,	6,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(164,	14,	7,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(165,	14,	8,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(166,	14,	9,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(167,	14,	10,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(168,	14,	11,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(169,	14,	12,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(170,	16,	1,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(171,	16,	2,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(172,	16,	3,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(173,	16,	4,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(174,	16,	5,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(175,	16,	6,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(176,	16,	7,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(177,	16,	8,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(178,	16,	9,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(179,	16,	10,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(180,	16,	11,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(181,	16,	12,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(182,	15,	1,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(183,	15,	2,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(184,	15,	3,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(185,	15,	4,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(186,	15,	5,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(187,	15,	6,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(188,	15,	7,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(189,	15,	8,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(190,	15,	9,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(191,	15,	10,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(192,	15,	11,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(193,	15,	12,	145.00,	'',	'2026-01-12',	'2026-01-12'),
(194,	18,	1,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(195,	18,	2,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(196,	18,	3,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(197,	18,	4,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(198,	18,	5,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(199,	18,	6,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(200,	18,	7,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(201,	18,	8,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(202,	18,	9,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(203,	18,	10,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(204,	18,	11,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(205,	18,	12,	175.00,	'',	'2026-01-12',	'2026-01-12'),
(206,	19,	1,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(207,	19,	2,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(208,	19,	3,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(209,	19,	4,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(210,	19,	5,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(211,	19,	6,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(212,	19,	7,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(213,	19,	8,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(214,	19,	9,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(215,	19,	10,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(216,	19,	11,	26.00,	'',	'2026-01-12',	'2026-01-12'),
(217,	19,	12,	26.00,	'',	'2026-01-12',	'2026-01-12');

DROP TABLE IF EXISTS "client";
CREATE TABLE "public"."client" (
    "customer_code" character varying(6) NOT NULL,
    "customer_type" character varying(16),
    "name" character varying(128) NOT NULL,
    "first_name" character varying(64),
    "last_name" character varying(64),
    "first_name_2" character varying(64),
    "last_name_2" character varying(64),
    "company_name" character varying(128),
    "contact" character varying(128),
    "phone" character varying(64),
    "email" character varying(256),
    "address" character varying(512),
    "address1" character varying(256),
    "address2" character varying(256),
    "city" character varying(128),
    "province" character varying(64),
    "postal_code" character varying(32),
    "active" boolean,
    "created_at" date,
    "updated_at" date,
    "_version" integer NOT NULL,
    CONSTRAINT "client_pkey" PRIMARY KEY ("customer_code"),
    CONSTRAINT "chk_customer_code_digits" CHECK (((length((customer_code)::text) = 6) AND ((customer_code)::text >= '000000'::text) AND ((customer_code)::text <= '999999'::text)))
)
WITH (oids = false);

INSERT INTO "client" ("customer_code", "customer_type", "name", "first_name", "last_name", "first_name_2", "last_name_2", "company_name", "contact", "phone", "email", "address", "address1", "address2", "city", "province", "postal_code", "active", "created_at", "updated_at", "_version") VALUES
('500364',	'commercial',	'2740686 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	'2740686 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('422520',	'commercial',	'Aere Dynasty Services',	NULL,	NULL,	NULL,	NULL,	'Aere Dynasty Services',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('431234',	'personal',	'Ankenmann, Gary',	'Gary',	'Ankenmann',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('916887',	'commercial',	'Anu Raina Designs Inc.',	NULL,	NULL,	NULL,	NULL,	'Anu Raina Designs Inc.',	NULL,	'',	'',	NULL,	'',	'',	'',	'Ontario',	'',	'1',	'2026-01-02',	'2026-01-08',	2),
('957201',	'personal',	'Boldt, Larry',	'Larry',	'Boldt',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('152548',	'personal',	'Brown, Stephen',	'Stephen',	'Brown',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('862711',	'personal',	'Chislett, Trevor',	'Trevor',	'Chislett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('783599',	'commercial',	'Cipriano Construction Inc',	NULL,	NULL,	NULL,	NULL,	'Cipriano Construction Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('729390',	'personal',	'Dcruz, Clyde',	'Clyde',	'Dcruz',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('797678',	'personal',	'Duro, Ilirjan',	'Ilirjan',	'Duro',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('329611',	'personal',	'Facchini, Luigi',	'Luigi',	'Facchini',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('412413',	'personal',	'Findley, Christopher',	'Christopher',	'Findley',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('260209',	'personal',	'Gjoshi, Altin',	'Altin',	'Gjoshi',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('894487',	'personal',	'Grujic, Steve',	'Steve',	'Grujic',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('298562',	'personal',	'Milostivyi, Alexander',	'Alexander',	'Milostivyi',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('181926',	'personal',	'Nagy, Andrew',	'Andrew',	'Nagy',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('316834',	'personal',	'Najmullaha, Pacha',	'Pacha',	'Najmullaha',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('232111',	'personal',	'Petrov, Bodgan',	'Bodgan',	'Petrov',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('717394',	'commercial',	'Premium Construction Roofing',	NULL,	NULL,	NULL,	NULL,	'Premium Construction Roofing',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('937141',	'personal',	'Prieur, Jocelyn',	'Jocelyn',	'Prieur',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('624040',	'personal',	'Proulx, James',	'James',	'Proulx',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('797693',	'personal',	'Roy, Matt',	'Matt',	'Roy',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('616721',	'commercial',	'S-Force Autotech Inc',	NULL,	NULL,	NULL,	NULL,	'S-Force Autotech Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('277213',	'personal',	'Schuller, Leonard',	'Leonard',	'Schuller',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('260136',	'personal',	'Scott, William',	'William',	'Scott',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('328930',	'personal',	'Sufaj, Miro',	'Miro',	'Sufaj',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('619885',	'commercial',	'3394603 Canada Inc',	NULL,	NULL,	NULL,	NULL,	'3394603 Canada Inc',	NULL,	'',	'',	NULL,	'',	'',	'',	'Ontario',	'',	'1',	'2026-01-02',	'2026-01-08',	2),
('505584',	'personal',	'Ahmed, Rauf',	'Rauf',	'Ahmed',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('107070',	'personal',	'Bourgoin, Norm',	'Norm',	'Bourgoin',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('238110',	'personal',	'Cipriano, Johnathan',	'Johnathan',	'Cipriano',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('586138',	'personal',	'De Sousa, Paul',	'Paul',	'De Sousa',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('629895',	'commercial',	'Eclipse Home Building Ltd',	NULL,	NULL,	NULL,	NULL,	'Eclipse Home Building Ltd',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('300256',	'personal',	'Facchini, Ronald',	'Ronald',	'Facchini',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('425641',	'personal',	'Fonseca, Francisco',	'Francisco',	'Fonseca',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('899356',	'personal',	'Monterrosso, Luis',	'Luis',	'Monterrosso',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('353619',	'personal',	'moura, Adelia',	'Adelia',	'moura',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('139401',	'personal',	'Quartarone, Antonino',	'Antonino',	'Quartarone',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('487994',	'personal',	'Roke, Dorothy',	'Dorothy',	'Roke',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('833090',	'commercial',	'Sterling Restoration & PM Inc',	NULL,	NULL,	NULL,	NULL,	'Sterling Restoration & PM Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('769243',	'personal',	'Symdo, Angela',	'Angela',	'Symdo',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('468776',	'personal',	'Tawfik, Mark',	'Mark',	'Tawfik',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('617492',	'commercial',	'Viva Electrical Contractors',	NULL,	NULL,	NULL,	NULL,	'Viva Electrical Contractors',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('812628',	'commercial',	'2313296 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	'2313296 Ontario Inc.',	NULL,	'',	'',	NULL,	'',	'',	'',	'Ontario',	'',	'1',	'2026-01-02',	'2026-01-08',	2),
('587462',	'commercial',	'2548879 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	'2548879 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('204125',	'personal',	'Buchanan, Curtis',	'Curtis',	'Buchanan',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('742394',	'personal',	'Campbell, Rowan',	'Rowan',	'Campbell',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('221429',	'commercial',	'De Sousa Custom Builds Ltd',	NULL,	NULL,	NULL,	NULL,	'De Sousa Custom Builds Ltd',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('938609',	'personal',	'Fon, F',	'F',	'Fon',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('143308',	'personal',	'Fonseca, Laurie',	'Laurie',	'Fonseca',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('236984',	'personal',	'Fuller, Barb',	'Barb',	'Fuller',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('255682',	'personal',	'Hendrickson, Sherry',	'Sherry',	'Hendrickson',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('699631',	'personal',	'Jasinski, Jonathan',	'Jonathan',	'Jasinski',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('761363',	'personal',	'Mcewin, Sarah',	'Sarah',	'Mcewin',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('113502',	'personal',	'McGuire, Veronica',	'Veronica',	'McGuire',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('159777',	'personal',	'Naykalyk, Lawernce',	'Lawernce',	'Naykalyk',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('174085',	'personal',	'Pashollari, Alfons',	'Alfons',	'Pashollari',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('161562',	'commercial',	'Puppy Play Time Inc',	NULL,	NULL,	NULL,	NULL,	'Puppy Play Time Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('451114',	'personal',	'Rawn, David',	'David',	'Rawn',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('242711',	'commercial',	'RD Superior Mobile Services Inc.',	NULL,	NULL,	NULL,	NULL,	'RD Superior Mobile Services Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('756617',	'commercial',	'Tuy Nguyen',	NULL,	NULL,	NULL,	NULL,	'Tuy Nguyen',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('472362',	'commercial',	'Ultimate Fades Inc.',	NULL,	NULL,	NULL,	NULL,	'Ultimate Fades Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('449521',	'personal',	'Wafa, Tabish',	'Tabish',	'Wafa',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('121819',	'commercial',	'Xpress24 Restoration Inc',	NULL,	NULL,	NULL,	NULL,	'Xpress24 Restoration Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('650743',	'commercial',	'1893846 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	'1893846 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('235487',	'commercial',	'2253245 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	'2253245 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('939246',	'personal',	'Amaral, Eduardo',	'Eduardo',	'Amaral',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('312925',	'personal',	'Amaral, Liberio',	'Liberio',	'Amaral',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('458354',	'personal',	'Barnett, Allen',	'Allen',	'Barnett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('681660',	'personal',	'Careri, Teressa',	'Teressa',	'Careri',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('399567',	'commercial',	'Mirya Hardwood Floor and Stairs',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('935559',	'commercial',	'RC Stone Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('206779',	'commercial',	'WallTec 80 Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('989660',	'commercial',	'Kashish Kollections',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('119769',	'commercial',	'Raytech Forklift Service Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('868180',	'commercial',	'Kidz Korner Incorporated',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('777465',	'commercial',	'Eclipse Roofing Ltd.',	NULL,	NULL,	NULL,	NULL,	'Eclipse Roofing Ltd.',	NULL,	NULL,	NULL,	'386 Bering Ave',	'386 Bering Ave',	NULL,	'Etobicoke',	'ON',	'M8Z3A9',	'1',	'2026-01-02',	'2026-01-15',	0),
('202297',	'personal',	'Chivers, Darren',	'Darren',	'Chivers',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('585572',	'personal',	'Kitching, Sandra',	'Sandra',	'Kitching',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('320788',	'personal',	'Melo, Valdo',	'Valdo',	'Melo',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('611489',	'personal',	'Parsons, Robert',	'Robert',	'Parsons',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('995060',	'personal',	'Racki, Vlasta',	'Vlasta',	'Racki',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('973123',	'personal',	'Rieckelman, Edward',	'Edward',	'Rieckelman',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('576635',	'personal',	'Ruelas, Jonathan',	'Jonathan',	'Ruelas',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('343047',	'personal',	'Schumann, Bernd',	'Bernd',	'Schumann',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('730244',	'personal',	'Thompson, Alan',	'Alan',	'Thompson',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('480403',	'commercial',	'Ultra Weld',	NULL,	NULL,	NULL,	NULL,	'Ultra Weld',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('858432',	'personal',	'Wawrynchuk, Tish',	'Tish',	'Wawrynchuk',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('492267',	'personal',	'William Munroe',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('368298',	'commercial',	'1000654571 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	'1000654571 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('265320',	'personal',	'Amaral, Maria',	'Maria',	'Amaral',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('480082',	'personal',	'Balint, Thomas',	'Thomas',	'Balint',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('422714',	'personal',	'Bouma, Peter',	'Peter',	'Bouma',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('112307',	'personal',	'Brown, Steve',	'Steve',	'Brown',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('276842',	'personal',	'Chislett, Michael',	'Michael',	'Chislett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('246789',	'personal',	'Eliadis, Cassandra',	'Cassandra',	'Eliadis',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('101061',	'personal',	'Gjoshi, Eduart',	'Eduart',	'Gjoshi',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('581729',	'commercial',	'Imperial Forklift Equipment Inc.',	NULL,	NULL,	NULL,	NULL,	'Imperial Forklift Equipment Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('284769',	'commercial',	'Michael Schamber Audiology Profess5io0n1a5l9',	NULL,	NULL,	NULL,	NULL,	'Michael Schamber Audiology Profess5io0n1a5l9',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('404602',	'personal',	'Moloney, Mark',	'Mark',	'Moloney',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('176957',	'personal',	'Ronan, David',	'David',	'Ronan',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('169782',	'personal',	'Watts, Micaela',	'Micaela',	'Watts',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('945385',	'personal',	'Ylkos, Danny',	'Danny',	'Ylkos',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('705828',	'commercial',	'Alltech Aluminum Roofing Inc',	NULL,	NULL,	NULL,	NULL,	'Alltech Aluminum Roofing Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('163872',	'personal',	'Barnett, William',	'William',	'Barnett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('973715',	'commercial',	'Brad Furlong 0/A Rhino Waterproofi',	NULL,	NULL,	NULL,	NULL,	'Brad Furlong 0/A Rhino Waterproofi',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('200796',	'personal',	'Bui, Thanh',	'Thanh',	'Bui',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('771325',	'personal',	'Campbell, Vincent',	'Vincent',	'Campbell',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('606179',	'personal',	'Chapman, Laura',	'Laura',	'Chapman',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('969630',	'personal',	'Chislett, Patrica',	'Patrica',	'Chislett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('191146',	'personal',	'Cipriano, Alexandra',	'Alexandra',	'Cipriano',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('318810',	'commercial',	'Computer Paper Converters Inc',	NULL,	NULL,	NULL,	NULL,	'Computer Paper Converters Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('358827',	'personal',	'Coram, Natalie',	'Natalie',	'Coram',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('128348',	'personal',	'Dura, llirjan',	'llirjan',	'Dura',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('123778',	'commercial',	'Euro-tech Roofing Supplies Ltd',	NULL,	NULL,	NULL,	NULL,	'Euro-tech Roofing Supplies Ltd',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('472418',	'personal',	'Evans, Debra',	'Debra',	'Evans',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('751463',	'personal',	'Godinho, Amanda',	'Amanda',	'Godinho',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('757957',	'personal',	'Kirkpatrick, Ashley',	'Ashley',	'Kirkpatrick',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('876923',	'personal',	'Kitching, Dakota',	'Dakota',	'Kitching',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('991510',	'personal',	'Mcnutt, William',	'William',	'Mcnutt',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('524987',	'personal',	'Neufeld, Shirley',	'Shirley',	'Neufeld',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('525032',	'personal',	'Adams, Tyler',	'Tyler',	'Adams',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('488480',	'personal',	'Barnett, Melony',	'Melony',	'Barnett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('151254',	'personal',	'Benevides-Sousa, Helder',	'Helder',	'Benevides-Sousa',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('884120',	'personal',	'Broci, Edit',	'Edit',	'Broci',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('261689',	'personal',	'Broci, Edit',	'Edit',	'Brod',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'ON',	NULL,	'1',	'2026-01-02',	'2026-01-12',	0),
('797665',	'personal',	'Cipriano, Fernando',	'Fernando',	'Cipriano',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('119348',	'personal',	'Compton, Jonathan',	'Jonathan',	'Compton',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('770133',	'personal',	'Eliadis, Larry',	'Larry',	'Eliadis',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('381960',	'personal',	'Gailer, Colin',	'Colin',	'Gailer',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('805198',	'personal',	'Glynn, Allison',	'Allison',	'Glynn',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('608742',	'personal',	'Hoffmann, Karol',	'Karol',	'Hoffmann',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('300033',	'personal',	'Kovacs, Szendike & Lampert, Victo1',	'Szendike & Lampert, Victo1',	'Kovacs',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('622910',	'personal',	'Mortimer, David',	'David',	'Mortimer',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('978482',	'personal',	'Pflanzer, Siegfried',	'Siegfried',	'Pflanzer',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('379639',	'personal',	'Sousa, Antonio',	'Antonio',	'Sousa',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('834202',	'commercial',	'Terra Torque Contracting Ltd.',	NULL,	NULL,	NULL,	NULL,	'Terra Torque Contracting Ltd.',	NULL,	NULL,	NULL,	'200 Dodson Road',	NULL,	NULL,	'Barrie',	'ON',	'L4N4K1',	'1',	'2026-01-02',	'2026-01-09',	0),
('932166',	'commercial',	'TNM Polishing Inc',	NULL,	NULL,	NULL,	NULL,	'TNM Polishing Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('267717',	'personal',	'Toering, Jason',	'Jason',	'Toering',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('746287',	'personal',	'Vidhani, Emanuela',	'Emanuela',	'Vidhani',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('688675',	'personal',	'Yikes, Danny',	'Danny',	'Yikes',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('291320',	'commercial',	'2403057 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	'2403057 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('851803',	'personal',	'Amaral, Liberia',	'Liberia',	'Amaral',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('304937',	'commercial',	'ARED Construction Inc',	NULL,	NULL,	NULL,	NULL,	'ARED Construction Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('936282',	'commercial',	'Blue Zone Courts Inc',	NULL,	NULL,	NULL,	NULL,	'Blue Zone Courts Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('877447',	'personal',	'Cater, Vanessa',	'Vanessa',	'Cater',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('813382',	'personal',	'Correia, Denise',	'Denise',	'Correia',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('706308',	'commercial',	'Brad Furlong',	NULL,	NULL,	NULL,	NULL,	'Brad Furlong',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'ON',	NULL,	'1',	'2026-01-02',	'2026-01-14',	0),
('100809',	'commercial',	'Churchill McLaughlin Property Management',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('160681',	'commercial',	'Raytech Forklift Service Ltd',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('406232',	'commercial',	'Eclipse Home Buildings Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('188015',	'commercial',	'Premium Construction Roofing Ltd.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('288566',	'commercial',	'Trademasters Roofing Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('183271',	'commercial',	'NMK Foods Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('212563',	'commercial',	'Eurotech Roofing Ltd.',	NULL,	NULL,	NULL,	NULL,	'Eurotech Roofing Ltd.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('735900',	'personal',	'Hackett, John',	'John',	'Hackett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('255580',	'personal',	'Mangialardo, Michael',	'Michael',	'Mangialardo',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('335032',	'commercial',	'MBS Roofing LTD',	NULL,	NULL,	NULL,	NULL,	'MBS Roofing LTD',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('347926',	'commercial',	'Ray Jones',	NULL,	NULL,	NULL,	NULL,	'Ray Jones',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('500894',	'personal',	'Rusha, Alqi',	'Alqi',	'Rusha',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('538966',	'personal',	'Zelaya, Jose',	'Jose',	'Zelaya',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('803213',	'personal',	'Chislett, Patricia',	'Patricia',	'Chislett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('342200',	'personal',	'Helvoort, Nathan',	'Nathan',	'Helvoort',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('820040',	'commercial',	'I & V Holdings Inc',	NULL,	NULL,	NULL,	NULL,	'I & V Holdings Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('763542',	'personal',	'Mackay, Magdalena',	'Magdalena',	'Mackay',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('351049',	'personal',	'Norman, Charlotte',	'Charlotte',	'Norman',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('590780',	'personal',	'Ottaviano, Caterina',	'Caterina',	'Ottaviano',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('900904',	'personal',	'Paladino, Alessandro',	'Alessandro',	'Paladino',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('512224',	'personal',	'Parsons, Don',	'Don',	'Parsons',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('106868',	'personal',	'Platek, Adam',	'Adam',	'Platek',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('678679',	'personal',	'Renzulli, Domenico',	'Domenico',	'Renzulli',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('345070',	'commercial',	'RM Custom Display Inc.',	NULL,	NULL,	NULL,	NULL,	'RM Custom Display Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('583320',	'commercial',	'Safina Textiles Inc',	NULL,	NULL,	NULL,	NULL,	'Safina Textiles Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('891525',	'commercial',	'Steve Grujic',	NULL,	NULL,	NULL,	NULL,	'Steve Grujic',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('135065',	'personal',	'Trivedi, Bhupendra',	'Bhupendra',	'Trivedi',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('642505',	'personal',	'Wark, Scott & Sheri',	'Scott & Sheri',	'Wark',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('672279',	'commercial',	'1001222106 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	'1001222106 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('436718',	'commercial',	'1730745 Ontario Inc.',	NULL,	NULL,	NULL,	NULL,	'1730745 Ontario Inc.',	NULL,	'416-538-8484',	'diane_murie@hotmail.com',	NULL,	'305 Roncesvalles Ave',	'',	'Toronto',	'ON',	'M6R 2M3',	'1',	'2026-01-02',	'2026-01-08',	2),
('562056',	'personal',	'Addante, Jessica',	'Jessica',	'Addante',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('271685',	'personal',	'Bardales, Mariela',	'Mariela',	'Bardales',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('338424',	'personal',	'Cameron, Karlee',	'Karlee',	'Cameron',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('491189',	'personal',	'Curry, Carter',	'Carter',	'Curry',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('378648',	'personal',	'De Hart, Laura',	'Laura',	'De Hart',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('447037',	'personal',	'De Sousa, Joanne',	'Joanne',	'De Sousa',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('358753',	'personal',	'Deanovic, Daniel',	'Daniel',	'Deanovic',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('852784',	'personal',	'Florio, Carmine',	'Carmine',	'Florio',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('938028',	'personal',	'Foley, Phil',	'Phil',	'Foley',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('330188',	'personal',	'Gaiter, Colin',	'Colin',	'Gaiter',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('517006',	'personal',	'Hamilton, Andrew',	'Andrew',	'Hamilton',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('364322',	'personal',	'Kurtis Chong',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('277030',	'personal',	'Locz,John',	'John',	'Locz',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('268243',	'personal',	'Mcadam, Simone',	'Simone',	'Mcadam',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('534690',	'commercial',	'Michael Jones',	NULL,	NULL,	NULL,	NULL,	'Michael Jones',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('875123',	'commercial',	'MMMP Holding Inc',	NULL,	NULL,	NULL,	NULL,	'MMMP Holding Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('720496',	'personal',	'Pageau, Eva',	'Eva',	'Pageau',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('189674',	'personal',	'Potoczny, Wlodzimierz',	'Wlodzimierz',	'Potoczny',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('763281',	'personal',	'Upal, Aiysha',	'Aiysha',	'Upal',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('115409',	'personal',	'Villamere, Greg',	'Greg',	'Villamere',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('818135',	'personal',	'Chabilal Khan, Saleena',	'Saleena',	'Chabilal Khan',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('177622',	'personal',	'Davidson, Gavin',	'Gavin',	'Davidson',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('894557',	'personal',	'Day, Cassandra',	'Cassandra',	'Day',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('467391',	'personal',	'Del Mei, Natalie',	'Natalie',	'Del Mei',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('251675',	'personal',	'Del Rosario, Nellie',	'Nellie',	'Del Rosario',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('753948',	'personal',	'Evans, Clive',	'Clive',	'Evans',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('464723',	'personal',	'Karen Grujic',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('731696',	'personal',	'Lancaster, Dakota',	'Dakota',	'Lancaster',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('613833',	'personal',	'Mackay, Jason',	'Jason',	'Mackay',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('166108',	'personal',	'Nuri, Oguzhan',	'Oguzhan',	'Nuri',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('504712',	'commercial',	'2533219 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	'2533219 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('556319',	'commercial',	'Andrew''s Kitchen Renovation',	NULL,	NULL,	NULL,	NULL,	'Andrew''s Kitchen Renovation',	NULL,	'',	'',	NULL,	'',	'',	'',	'Ontario',	'',	'1',	'2026-01-02',	'2026-01-08',	2),
('646711',	'personal',	'Chislett, Tracey',	'Tracey',	'Chislett',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('508367',	'personal',	'Duro, Santiago',	'Santiago',	'Duro',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('994545',	'personal',	'Elezi, Etna',	'Etna',	'Elezi',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('225563',	'commercial',	'Freshly Made Inc.',	NULL,	NULL,	NULL,	NULL,	'Freshly Made Inc.',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('252780',	'personal',	'Lancaster, Krista',	'Krista',	'Lancaster',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('667027',	'personal',	'Pinheiro, Jennifer',	'Jennifer',	'Pinheiro',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('403137',	'commercial',	'Realty Pros Real Estate Inc',	NULL,	NULL,	NULL,	NULL,	'Realty Pros Real Estate Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('517849',	'personal',	'Watts, Ron & Elizabeth',	'Ron & Elizabeth',	'Watts',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('713225',	'personal',	'Whalen, William',	'William',	'Whalen',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('785885',	'personal',	'Cruz Alverez, Carlos',	'Carlos',	'Cruz Alverez',	'',	'',	'',	'',	'',	'',	'',	'',	'',	'',	'ON',	'',	'1',	'2026-01-11',	'2026-01-11',	1),
('545589',	'personal',	'Belore, Chris & Lynn',	'Chris',	'Belore',	'Lynn',	'Belore',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'ON',	NULL,	'1',	'2026-01-02',	'2026-01-13',	0),
('158317',	'personal',	'Martel, Kevin',	'Kevin',	'Martel',	'Stephanie',	'Martel',	NULL,	NULL,	'2267892518',	'kevin.martel360@gmail.com',	'38 BIRMINGHAM DRIVE',	'38 Birmingham Drive',	'',	'Cambridge',	'Ontario',	'N1R 0C7',	'1',	'2026-01-02',	'2026-01-14',	3),
('676507',	'commercial',	'Marinko Buric',	'Marinko',	'Buric',	NULL,	NULL,	'Marinko Buric',	'Marinko',	'4168873855',	'zrina15@hotmail.com',	'305 Eaton St',	'305 Eaton St',	NULL,	'Georgetown',	'ON',	'L7G6N7',	'1',	'2026-01-02',	'2026-01-14',	0),
('771991',	'commercial',	'DNA Drains and Plumbing Services In',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('859859',	'commercial',	'Ultra Stainless Process Welding & C',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('137811',	'commercial',	'Rego''s Building Maintenance',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('547678',	'commercial',	'2206364 Ontario Inc',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('611437',	'commercial',	'DNA Drains And Plumbers Services',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('563068',	'commercial',	'Zachery Boldt',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'1',	'2026-01-02',	'2026-01-08',	0),
('195387',	'personal',	'Bell, Mandy',	'Mandy',	'Bell',	'Robert',	'Coyle',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'ON',	NULL,	'1',	'2026-01-02',	'2026-01-15',	0);

DROP TABLE IF EXISTS "client_document";
DROP SEQUENCE IF EXISTS client_document_id_seq;
CREATE SEQUENCE client_document_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."client_document" (
    "id" integer DEFAULT nextval('client_document_id_seq') NOT NULL,
    "client_customer_code" character varying(6) NOT NULL,
    "policy_id" integer,
    "filename" character varying(512) NOT NULL,
    "original_filename" character varying(512),
    "certificate_holder_name" character varying(256),
    "certificate_holder_id" character varying(64),
    "created_at" timestamp,
    "updated_at" timestamp,
    CONSTRAINT "client_document_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_client_document_policy_id ON public.client_document USING btree (policy_id);

CREATE INDEX ix_client_document_client_customer_code ON public.client_document USING btree (client_customer_code);

INSERT INTO "client_document" ("id", "client_customer_code", "policy_id", "filename", "original_filename", "certificate_holder_name", "certificate_holder_id", "created_at", "updated_at") VALUES
(40,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113022841.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113022841.docx',	'',	NULL,	'2026-01-13 02:28:41.988633',	NULL),
(42,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113025035.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113025035.docx',	'',	NULL,	'2026-01-13 02:50:35.775226',	NULL),
(43,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113030420.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113030420.docx',	'',	NULL,	'2026-01-13 03:04:20.002052',	NULL),
(45,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113032857.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113032857.docx',	'',	NULL,	'2026-01-13 03:28:57.658526',	NULL),
(46,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260114151032.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260114151032.docx',	'',	NULL,	'2026-01-14 15:10:32.199703',	NULL),
(49,	'436718',	280,	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'',	NULL,	'2026-01-14 17:14:28.798958',	NULL),
(51,	'436718',	280,	'Auto_Binder_1730745_Ontario_Inc._10043822_20260114174836.docx',	'Auto_Binder_1730745_Ontario_Inc._10043822_20260114174836.docx',	NULL,	NULL,	'2026-01-14 17:48:36.465618',	NULL),
(52,	'436718',	280,	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'',	NULL,	'2026-01-14 17:48:57.461717',	NULL),
(54,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_Hyundai_Captial_Lease_20260114180243.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_Hyundai_Captial_Lease_20260114180243.docx',	'Hyundai Captial Lease',	'2',	'2026-01-14 18:02:43.455947',	NULL),
(58,	'777465',	14,	'Liability_Slip_Eclipse_Roofing_Ltd._20260115210424.docx',	'Liability_Slip_Eclipse_Roofing_Ltd._20260115210424.docx',	NULL,	NULL,	'2026-01-15 21:04:24.920383',	NULL),
(41,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113022938.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113022938.docx',	'',	NULL,	'2026-01-13 02:29:38.700389',	NULL),
(44,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113030532.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113030532.docx',	'',	NULL,	'2026-01-13 03:05:32.604041',	NULL),
(47,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260114171127.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260114171127.docx',	'',	NULL,	'2026-01-14 17:11:27.877165',	NULL),
(48,	'436718',	280,	'Auto_Binder_1730745_Ontario_Inc._10043822_20260114171339.docx',	'Auto_Binder_1730745_Ontario_Inc._10043822_20260114171339.docx',	NULL,	NULL,	'2026-01-14 17:13:39.7775',	NULL),
(50,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260114174756.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260114174756.docx',	'',	NULL,	'2026-01-14 17:47:56.683852',	NULL),
(53,	'436718',	280,	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'',	NULL,	'2026-01-14 17:49:03.716801',	NULL),
(55,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_Hyundai_Captial_Lease_20260114180302.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_Hyundai_Captial_Lease_20260114180302.docx',	'Hyundai Captial Lease',	'2',	'2026-01-14 18:03:02.471205',	NULL),
(56,	'436718',	280,	'Auto_Binder_1730745_Ontario_Inc._10043822_20260114180322.docx',	'Auto_Binder_1730745_Ontario_Inc._10043822_20260114180322.docx',	NULL,	NULL,	'2026-01-14 18:03:22.680627',	NULL),
(57,	'436718',	280,	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'Home_Binder_1730745_Ontario_Inc._10043822.docx',	'Hyundai Captial Lease',	'2',	'2026-01-14 18:03:46.358946',	NULL),
(39,	'436718',	280,	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113022459.docx',	'Commercial_Certificate_1730745_Ontario_Inc._10043822_20260113022459.docx',	'',	NULL,	'2026-01-13 02:24:59.642361',	NULL);

DROP TABLE IF EXISTS "commercial_coverage";
DROP SEQUENCE IF EXISTS commercial_coverage_id_seq;
CREATE SEQUENCE commercial_coverage_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."commercial_coverage" (
    "id" integer DEFAULT nextval('commercial_coverage_id_seq') NOT NULL,
    "policy_id" integer NOT NULL,
    "liability_data" json,
    "property_data" json,
    "additional_coverages" json,
    "custom_coverages" json,
    "description_of_operations" character varying(512),
    "insurance_company_id" integer,
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "commercial_coverage_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

INSERT INTO "commercial_coverage" ("id", "policy_id", "liability_data", "property_data", "additional_coverages", "custom_coverages", "description_of_operations", "insurance_company_id", "created_at", "updated_at") VALUES
(1,	280,	'{"general_aggregate": "$2,000,000", "each_occurrence": "$2,000,000", "products_and_completed_operations_aggregate": "$2,000,000", "personal_and_advertising_injury_liability": "$2,000,000", "medical_payments": "$50,000", "tenants_legal_liability": "$2,000,000", "non_owned_automobiles": "$2,000,000", "hired_automobiles": "$75,000"}',	'{"building_limit": null, "business_personal_property": null, "building_deductible": null, "bpp_deductible": null}',	'{"deductibles": {"each_occurrence_deductible": "$1000", "products_and_completed_operations_aggregate_deductible": "$1000", "personal_and_advertising_injury_liability_deductible": "$1000", "tenants_legal_liability_deductible": "$1000", "non_owned_automobiles_deductible": "$1000", "hired_automobiles_deductible": "$1000"}, "checkboxes": {"chk_products_and_completed_operations_aggregate": true, "chk_personal_and_advertising_injury_liability": true, "chk_medical_payments": true, "chk_tenants_legal_liability": true, "chk_non_owned_automobiles": true, "chk_hired_automobiles": true, "chk_claims_made": false, "chk_occurrence": true, "chk_productions_and_completed_operations": false, "chk_employers_liability": true, "chk_cross_liability": true, "chk_waiver_of_subrogation": false, "chk_excess_liability": true}, "checkbox_only_fields": {"claims_made": "", "occurrence": "", "employers_liability": "", "cross_liability": "", "waiver_of_subrogation": ""}, "excess_liability": {"amount": "$3,000,000", "insurance_company": "Totten", "start_date": "2025-11-15", "end_date": "2026-11-15"}}',	'{"coverages": []}',	'Restaurant',	NULL,	'2026-01-08',	'2026-01-09'),
(2,	228,	'{"general_aggregate": "$10,000,000", "each_occurrence": "$10,000,000", "products_and_completed_operations_aggregate": "$10,000,000", "personal_and_advertising_injury_liability": "$10,000,000", "medical_payments": "$25,000", "tenants_legal_liability": "$500,000", "non_owned_automobiles": "$5,000,000", "hired_automobiles": "$50,000"}',	'{"building_limit": null, "business_personal_property": null, "building_deductible": null, "bpp_deductible": null}',	'{"deductibles": {"each_occurrence_deductible": "$10,000", "products_and_completed_operations_aggregate_deductible": "$10,000", "personal_and_advertising_injury_liability_deductible": "$10,000", "tenants_legal_liability_deductible": "$1000", "non_owned_automobiles_deductible": "$1000", "hired_automobiles_deductible": "$1000"}, "checkboxes": {"chk_products_and_completed_operations_aggregate": true, "chk_personal_and_advertising_injury_liability": true, "chk_medical_payments": true, "chk_tenants_legal_liability": true, "chk_non_owned_automobiles": true, "chk_hired_automobiles": true, "chk_claims_made": false, "chk_occurrence": true, "chk_productions_and_completed_operations": true, "chk_employers_liability": true, "chk_cross_liability": true, "chk_waiver_of_subrogation": false, "chk_excess_liability": false}, "checkbox_only_fields": {"claims_made": "", "occurrence": "", "employers_liability": "", "cross_liability": "", "waiver_of_subrogation": ""}, "excess_liability": {"amount": "", "insurance_company": "", "start_date": "", "end_date": ""}}',	'{"coverages": []}',	'Operations Normal to the insured',	NULL,	'2026-01-09',	'2026-01-09');

DROP TABLE IF EXISTS "contacts";
DROP SEQUENCE IF EXISTS contacts_id_seq;
CREATE SEQUENCE contacts_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."contacts" (
    "id" integer DEFAULT nextval('contacts_id_seq') NOT NULL,
    "name" character varying(256) NOT NULL,
    "address1" character varying(512),
    "address2" character varying(512),
    "city" character varying(128),
    "province" character varying(64),
    "postal_code" character varying(32),
    "created_at" date,
    CONSTRAINT "contacts_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

INSERT INTO "contacts" ("id", "name", "address1", "address2", "city", "province", "postal_code", "created_at") VALUES
(1,	'Honda Canada Finance',	'600-175 Commerce Valley Drive West',	NULL,	'Thornhill',	'ON',	'L3T7P6',	'2026-01-06'),
(2,	'Hyundai Captial Lease',	'600-175 Commerce Valley Dr West',	NULL,	'Thornhill',	'ON',	'L3T7P6',	'2026-01-06'),
(3,	'Royal Bank of Canada',	'10 York Mills Road',	NULL,	'Toronto',	'ON',	'M2P0A2',	'2026-01-06'),
(4,	'The Bank of Nova Scotia',	'4715 Tahoe Blvd',	NULL,	'Mississauga',	'ON',	'L4W0B4',	'2026-01-06'),
(5,	'HYUNDAI CAPITAL CANADA INC',	'601-175 COMMERCE VALLEY DR. W',	NULL,	'Thornhill',	'ON',	'L3T7P6',	'2026-01-06'),
(6,	'Vault Credit Corporation',	'41 Scarsdale Road Unit 5',	NULL,	'Toronto',	'ON',	'M3B2R2',	'2026-01-06'),
(7,	'CIBC Auto Finance',	'PO BOX 700 STN A',	NULL,	'Toronto',	'ON',	'M5W1G2',	'2026-01-06'),
(8,	'Mercedes-Benz Financial Services',	'2680 Matheson Blvd East Suite 500',	NULL,	'Mississauga',	'ON',	'L4W0A5',	'2026-01-06'),
(9,	'GM Financial Canada Leasing Ltd.',	'Box 9550 STN T CSC',	NULL,	'Ottawa',	'ON',	'K1G3V2',	'2026-01-06'),
(10,	'TD Auto Finance',	'PO BOX 4086 STN A',	NULL,	'Toronto',	'ON',	'M5W5K3',	'2026-01-06'),
(12,	'FirstService Residential Ontario Inc',	'6190 Taylor Drive Suite B',	'',	'Flint',	'MI',	'48507',	'2026-01-12'),
(11,	'Aecon and Trailroad BESS Inc.',	'278 Pinebush Rd Unit 101',	'test',	'Cambridge',	'ON',	'N1T1Z6',	'2026-01-09');

DROP TABLE IF EXISTS "document_categories";
DROP SEQUENCE IF EXISTS document_categories_id_seq;
CREATE SEQUENCE document_categories_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."document_categories" (
    "id" integer DEFAULT nextval('document_categories_id_seq') NOT NULL,
    "name" character varying(100) NOT NULL,
    "description" text,
    "category_type" character varying(50) NOT NULL,
    "requires_policy" boolean,
    "sort_order" integer,
    "is_active" boolean,
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "document_categories_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX document_categories_name_key ON public.document_categories USING btree (name);


DROP TABLE IF EXISTS "document_generation_log";
DROP SEQUENCE IF EXISTS document_generation_log_id_seq;
CREATE SEQUENCE document_generation_log_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."document_generation_log" (
    "id" integer DEFAULT nextval('document_generation_log_id_seq') NOT NULL,
    "template_id" integer NOT NULL,
    "document_id" integer,
    "client_customer_code" character varying(6),
    "policy_id" integer,
    "generated_by" character varying(128),
    "generated_at" timestamp NOT NULL,
    "field_values_snapshot" text,
    "success" boolean NOT NULL,
    "error_message" text,
    CONSTRAINT "document_generation_log_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);


DROP TABLE IF EXISTS "document_templates";
DROP SEQUENCE IF EXISTS document_templates_id_seq;
CREATE SEQUENCE document_templates_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."document_templates" (
    "id" integer DEFAULT nextval('document_templates_id_seq') NOT NULL,
    "name" character varying(200) NOT NULL,
    "description" text,
    "category" character varying(100),
    "template_filename" character varying(255) NOT NULL,
    "template_path" text NOT NULL,
    "file_size" integer,
    "uploaded_at" timestamp NOT NULL,
    "uploaded_by" character varying(128),
    "field_mappings" text NOT NULL,
    "custom_fields" text,
    "is_active" boolean NOT NULL,
    "requires_policy" boolean NOT NULL,
    "default_filename_pattern" character varying(255),
    "created_at" timestamp NOT NULL,
    "updated_at" timestamp NOT NULL,
    "version" integer NOT NULL,
    CONSTRAINT "document_templates_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX document_templates_name_key ON public.document_templates USING btree (name);


DROP TABLE IF EXISTS "documents";
DROP SEQUENCE IF EXISTS documents_id_seq;
CREATE SEQUENCE documents_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."documents" (
    "id" integer DEFAULT nextval('documents_id_seq') NOT NULL,
    "client_customer_code" character varying(6),
    "policy_id" integer,
    "user_id" integer,
    "tax_category_id" integer,
    "expense_date" date,
    "expense_amount" numeric(10,2),
    "template_id" integer,
    "document_category_id" integer NOT NULL,
    "document_type" character varying(50) NOT NULL,
    "filename" character varying(255) NOT NULL,
    "stored_filename" character varying(255) NOT NULL,
    "file_path" text NOT NULL,
    "file_size" integer,
    "mime_type" character varying(100),
    "uploaded_by" character varying(128),
    "uploaded_at" date NOT NULL,
    "notes" text,
    "metadata_json" text,
    CONSTRAINT "documents_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);


DROP TABLE IF EXISTS "email_template";
DROP SEQUENCE IF EXISTS email_template_id_seq;
CREATE SEQUENCE email_template_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."email_template" (
    "id" integer DEFAULT nextval('email_template_id_seq') NOT NULL,
    "key" character varying(64) NOT NULL,
    "name" character varying(128) NOT NULL,
    "subject" character varying(256) NOT NULL,
    "body" text NOT NULL,
    "is_system" boolean DEFAULT false NOT NULL,
    "created_at" timestamp DEFAULT CURRENT_TIMESTAMP,
    "updated_at" timestamp DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "email_template_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX ix_email_template_key ON public.email_template USING btree (key);

INSERT INTO "email_template" ("id", "key", "name", "subject", "body", "is_system", "created_at", "updated_at") VALUES
(1,	'renewal',	'Renewal Reminder',	'Your Policy Renewal - Action Required',	'Dear {client_name},

I hope this message finds you well. I wanted to reach out to you regarding your upcoming policy renewal.

Your policy is scheduled to expire soon, and I want to ensure you have continuous coverage without any gaps. I''ve been reviewing your account and would like to discuss:

• Your current coverage and any changes in your needs
• Potential discounts or savings opportunities
• Updates to your policy details if needed

Could we schedule a brief call this week to go over your renewal? I''m available at your convenience and want to make sure you have the best coverage at the best rate.

Please reply to this email or give me a call at your earliest convenience.

Thank you for your continued trust in our services.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',	'1',	'2026-01-13 13:27:47.93931',	'2026-01-13 13:27:47.93931'),
(2,	'crossSellAuto',	'Cross-Sell Auto Insurance',	'Save More by Bundling Your Auto Insurance',	'Dear {client_name},

I hope you''re enjoying your current home insurance coverage with us. I wanted to reach out with an opportunity that could save you money.

Did you know that by bundling your auto insurance with your existing home policy, you could save up to 20% on your premiums?

Benefits of bundling with us:
• Multi-policy discount (typically 15-20% savings)
• Single renewal date for easier management
• One point of contact for all your insurance needs
• Streamlined claims process

I''d love to provide you with a no-obligation quote to show you exactly how much you could save. It only takes a few minutes, and there''s no pressure to switch.

Would you be interested in a quick quote comparison? Just reply to this email or give me a call.

Thank you for being a valued client!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',	'1',	'2026-01-13 13:27:47.93931',	'2026-01-13 13:27:47.93931'),
(3,	'crossSellHome',	'Cross-Sell Home Insurance',	'Protect Your Home - Special Bundle Discount Available',	'Dear {client_name},

Thank you for trusting us with your auto insurance. I wanted to reach out about an important coverage opportunity for your home.

As one of our valued auto insurance clients, you''re eligible for a special bundle discount on home insurance:

• Save up to 20% when you add home insurance
• Comprehensive coverage for your most valuable asset
• One convenient payment and renewal date
• Priority service for bundled clients

Home insurance protects you from:
✓ Fire, theft, and natural disasters
✓ Liability claims from injuries on your property
✓ Additional living expenses if your home becomes uninhabitable
✓ Personal property coverage

I''d be happy to prepare a personalized quote based on your specific needs. There''s no obligation, and it typically takes just 10 minutes.

Would you like me to put together some options for you?

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',	'1',	'2026-01-13 13:27:47.93931',	'2026-01-13 13:27:47.93931'),
(4,	'commercial',	'Commercial Insurance Review',	'Time for Your Annual Commercial Insurance Review',	'Dear {client_name},

I hope your business at {company_name} is thriving. As we approach your policy renewal period, I''d like to schedule a comprehensive review of your commercial insurance coverage.

Business needs change, and it''s important to ensure your coverage keeps pace:

What we''ll review:
• Current coverage adequacy for your business operations
• Any new assets or equipment that need protection
• Changes in your business activities or locations
• Risk management strategies
• Potential cost-saving opportunities

I''ve reserved some time this week for policy reviews. A brief 15-20 minute conversation can help ensure your business is properly protected and you''re getting the best value.

Would Tuesday or Thursday work better for a quick call?

Thank you for trusting us with your business insurance needs.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',	'1',	'2026-01-13 13:27:47.93931',	'2026-01-13 13:27:47.93931'),
(5,	'referralRequest',	'Referral Request',	'Could You Help Someone You Know?',	'Dear {client_name},

I hope you''re happy with the service and coverage we''ve provided for your insurance needs. Your satisfaction means everything to us.

If you know someone who might benefit from the same level of service and competitive rates you receive, I would truly appreciate the opportunity to help them as well.

Many of my best client relationships started with referrals from satisfied clients like you. Whether it''s:
• A friend or family member
• A colleague or business associate
• Someone who mentioned needing better insurance coverage

I promise to provide them with the same attention and care that you receive.

If someone comes to mind, you can:
• Reply to this email with their contact information
• Have them mention your name when they reach out
• Forward this email to them directly

As a thank you, I''d like to offer you [gift card/discount/other incentive] for each referral that results in a policy.

Thank you for your continued trust and support!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',	'1',	'2026-01-13 13:27:47.93931',	'2026-01-13 13:27:47.93931');

DROP TABLE IF EXISTS "home_office_expense";
DROP SEQUENCE IF EXISTS home_office_expense_id_seq;
CREATE SEQUENCE home_office_expense_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."home_office_expense" (
    "id" integer DEFAULT nextval('home_office_expense_id_seq') NOT NULL,
    "user_id" integer NOT NULL,
    "year" integer NOT NULL,
    "home_type" character varying(32),
    "total_square_feet" numeric(10,2),
    "office_square_feet" numeric(10,2),
    "rent" numeric(12,2),
    "mortgage_interest" numeric(12,2),
    "property_tax" numeric(12,2),
    "home_insurance" numeric(12,2),
    "electricity" numeric(12,2),
    "heat" numeric(12,2),
    "water" numeric(12,2),
    "maintenance" numeric(12,2),
    "other_expenses" numeric(12,2),
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "home_office_expense_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX uq_home_office_user_year ON public.home_office_expense USING btree (user_id, year);

CREATE INDEX ix_home_office_expense_year ON public.home_office_expense USING btree (year);

CREATE INDEX ix_home_office_expense_user_id ON public.home_office_expense USING btree (user_id);


DROP TABLE IF EXISTS "home_office_settings";
DROP SEQUENCE IF EXISTS home_office_settings_id_seq;
CREATE SEQUENCE home_office_settings_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."home_office_settings" (
    "id" integer DEFAULT nextval('home_office_settings_id_seq') NOT NULL,
    "user_id" integer,
    "total_rooms" numeric(5,2) NOT NULL,
    "office_rooms" numeric(5,2) NOT NULL,
    "updated_at" date,
    CONSTRAINT "home_office_settings_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_home_office_settings_user_id ON public.home_office_settings USING btree (user_id);


DROP TABLE IF EXISTS "insurance_company";
DROP SEQUENCE IF EXISTS insurance_company_id_seq;
CREATE SEQUENCE insurance_company_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."insurance_company" (
    "id" integer DEFAULT nextval('insurance_company_id_seq') NOT NULL,
    "name" character varying(256) NOT NULL,
    "address1" character varying(512),
    "address2" character varying(512),
    "city" character varying(128),
    "province" character varying(64),
    "postal_code" character varying(32),
    "phone" character varying(32),
    "emails" json,
    "created_at" date,
    CONSTRAINT "insurance_company_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX insurance_company_name_key ON public.insurance_company USING btree (name);

INSERT INTO "insurance_company" ("id", "name", "address1", "address2", "city", "province", "postal_code", "phone", "emails", "created_at") VALUES
(2,	'Heartland',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(3,	'Intact',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(4,	'SGI',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(5,	'Coachman',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(6,	'CAA',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(7,	'Gore Mutual',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(8,	'Pembridge',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(9,	'Economical Insurance',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(10,	'Echelon',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(11,	'Pafco',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(12,	'Wawanesa',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(13,	'Totten',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(14,	'Unique Underwriting',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(15,	'Max Insurance',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(16,	'SWG Insurance',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(17,	'Wynward Insurance',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(18,	'SRIM Insurance Managers',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(19,	'Forward Insurance',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(20,	'Premier Marine',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(21,	'Chutter',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(22,	'PMU Speciality',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(23,	'Excess Underwriting',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(24,	'Vailo',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[]',	'2026-01-06'),
(1,	'Aviva',	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	'[{"type": "Commercial New Business", "email": "uw@brownstoneinsurance.ca", "primary": false}, {"type": "Commercial Renewals and Endorsements", "email": "CMP@brownstoneinsurance.ca ", "primary": false}, {"type": "Commercial Billing", "email": "commercialbilling.canada@aviva.com ", "primary": false}]',	'2026-01-06');

DROP TABLE IF EXISTS "personal_info";
DROP SEQUENCE IF EXISTS personal_info_id_seq;
CREATE SEQUENCE personal_info_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."personal_info" (
    "id" integer DEFAULT nextval('personal_info_id_seq') NOT NULL,
    "user_id" integer,
    "full_name" character varying(256),
    "business_name" character varying(256),
    "email" character varying(256),
    "phone" character varying(64),
    "address" character varying(512),
    "city" character varying(128),
    "province" character varying(64),
    "postal_code" character varying(16),
    "country" character varying(64),
    "timezone" character varying(128),
    "has_spouse" boolean,
    "num_dependent_children" integer,
    "tax_installments_2024" numeric(10,2),
    "tax_installments_2025" numeric(10,2),
    "tax_installments_2026" numeric(10,2),
    "updated_at" date,
    CONSTRAINT "personal_info_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_personal_info_user_id ON public.personal_info USING btree (user_id);

INSERT INTO "personal_info" ("id", "user_id", "full_name", "business_name", "email", "phone", "address", "city", "province", "postal_code", "country", "timezone", "has_spouse", "num_dependent_children", "tax_installments_2024", "tax_installments_2025", "tax_installments_2026", "updated_at") VALUES
(1,	2,	'Kevin Martel',	NULL,	NULL,	'2267892518',	'38 Birmingham Drive',	'Cambridge',	'Ontario',	'N1R 0C7',	'Canada',	'America/Toronto',	'0',	0,	0.00,	0.00,	0.00,	'2026-01-14');

DROP TABLE IF EXISTS "policy";
DROP SEQUENCE IF EXISTS policy_id_seq;
CREATE SEQUENCE policy_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."policy" (
    "id" integer DEFAULT nextval('policy_id_seq') NOT NULL,
    "client_customer_code" character varying(6) NOT NULL,
    "policy_number" character varying(64) NOT NULL,
    "line_of_business_id" integer,
    "start_date" date NOT NULL,
    "expiry_date" date,
    "is_renewal" boolean,
    "premium" numeric(12,2),
    "latest_premium" numeric(12,2),
    "is_active" boolean,
    "commission_rate" numeric(5,4),
    "statement_month" date,
    "created_at" date,
    "updated_at" date,
    "_version" integer NOT NULL,
    "insurance_company_id" integer,
    "actual_commission" numeric(12,2),
    "events_json" json,
    CONSTRAINT "policy_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_policy_policy_number ON public.policy USING btree (policy_number);

CREATE INDEX ix_policy_start_date ON public.policy USING btree (start_date);

CREATE INDEX ix_policy_client_customer_code ON public.policy USING btree (client_customer_code);

INSERT INTO "policy" ("id", "client_customer_code", "policy_number", "line_of_business_id", "start_date", "expiry_date", "is_renewal", "premium", "latest_premium", "is_active", "commission_rate", "statement_month", "created_at", "updated_at", "_version", "insurance_company_id", "actual_commission", "events_json") VALUES
(1,	'500364',	'501482593',	4,	'2024-11-11',	'2025-11-11',	'1',	NULL,	10284.15,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	835.59,	'{}'),
(2,	'500364',	'81960253',	3,	'2025-04-13',	'2026-04-13',	'1',	NULL,	4979.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	647.27,	'{}'),
(3,	'422520',	'10039401',	1,	'2024-10-28',	'2025-10-28',	'1',	NULL,	25250.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	13,	2051.56,	'{}'),
(4,	'431234',	'A96806758PLA',	4,	'2025-01-13',	'2026-01-13',	'1',	NULL,	2787.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	226.45,	'{}'),
(5,	'916887',	'040287869',	3,	'2024-11-22',	'2025-11-22',	'1',	NULL,	-2308.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	-300.04,	'{}'),
(8,	'957201',	'A97063833PLA',	4,	'2025-04-21',	'2026-04-21',	'1',	NULL,	3935.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	319.73,	'{}'),
(9,	'152548',	'KR76DS644A',	4,	'2025-02-28',	'2026-02-28',	'1',	NULL,	2308.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	187.53,	'{}'),
(10,	'862711',	'X321553730',	4,	'2025-03-24',	'2026-03-24',	'1',	NULL,	3905.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	10,	317.28,	'{}'),
(11,	'783599',	'V901146729',	3,	'2024-10-01',	'2025-10-01',	'1',	NULL,	-1652.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	-214.76,	'{}'),
(12,	'729390',	'500261182',	4,	'2025-02-01',	'2026-02-01',	'1',	NULL,	8057.88,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	654.71,	'{}'),
(13,	'797678',	'4M7934840H',	7,	'2024-11-09',	'2025-11-09',	'1',	NULL,	1811.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	235.43,	'{}'),
(14,	'777465',	'500534723',	4,	'2025-03-02',	'2026-03-02',	'1',	NULL,	37567.39,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	3052.36,	'{}'),
(15,	'777465',	'X400119855',	4,	'2025-04-11',	'2026-04-11',	'0',	NULL,	7010.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	10,	569.56,	'{}'),
(16,	'777465',	'10019002',	2,	'2025-09-12',	'2026-09-12',	'1',	NULL,	18300.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-08',	0,	13,	1784.25,	'{}'),
(18,	'329611',	'501089506',	4,	'2024-12-17',	'2025-12-17',	'1',	NULL,	2480.20,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	201.53,	'{}'),
(19,	'329611',	'501089509',	4,	'2024-12-17',	'2025-12-17',	'1',	NULL,	2136.67,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-11',	0,	9,	179.12,	'{"events": [{"id": 37, "policy_number": "501089509", "transaction_type": "PCH", "start_date": "2023-12-17", "expiry_date": "2024-12-16", "transaction_date": null, "premium": 14.3, "commission_rate": 0.125, "actual_commission": 1.16, "statement_month": "2024-11", "line_of_business_id": null, "insurance_company_id": null}, {"id": 42, "policy_number": "501089509", "transaction_type": "RWL", "start_date": "2024-12-17", "expiry_date": "2025-12-17", "transaction_date": null, "premium": 2048.0, "commission_rate": 0.125, "actual_commission": 166.4, "statement_month": "2024-12", "line_of_business_id": null, "insurance_company_id": null}, {"id": 43, "policy_number": "501089509", "transaction_type": "PCH", "start_date": "2024-12-17", "expiry_date": "2025-12-17", "transaction_date": null, "premium": 87.0, "commission_rate": 0.125, "actual_commission": 7.07, "statement_month": "2025-05", "line_of_business_id": null, "insurance_company_id": null}, {"id": 44, "policy_number": "501089509", "transaction_type": "PCH", "start_date": "2024-12-17", "expiry_date": "2025-12-17", "transaction_date": null, "premium": 16.92, "commission_rate": 0.125, "actual_commission": 1.37, "statement_month": "2025-10", "line_of_business_id": null, "insurance_company_id": null}, {"id": 523, "policy_number": "501089509", "transaction_type": "PCH", "start_date": "2024-12-17", "expiry_date": null, "transaction_date": null, "premium": 38.37, "commission_rate": 0.125, "actual_commission": 3.1175625, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 9}], "is_active": false, "latest_premium": 2136.67}'),
(20,	'329611',	'501089404',	7,	'2024-12-17',	'2025-12-17',	'1',	NULL,	2946.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	382.98,	'{}'),
(21,	'412413',	'A96451229PLA',	4,	'2025-09-08',	'2026-09-08',	'1',	NULL,	1249.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	101.48,	'{}'),
(22,	'412413',	'P96654166HAB',	7,	'2025-09-08',	'2026-09-08',	'1',	NULL,	795.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	103.35,	'{}'),
(23,	'260209',	'501066144',	7,	'2024-11-18',	'2025-11-18',	'1',	NULL,	519.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	67.47,	'{}'),
(24,	'894487',	'KV66PG673H',	7,	'2024-08-30',	'2025-08-30',	'1',	NULL,	6940.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	902.20,	'{}'),
(25,	'894487',	'A97331388PLA',	4,	'2024-12-11',	'2025-12-11',	'0',	NULL,	6161.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	500.58,	'{}'),
(26,	'894487',	'502677528',	7,	'2025-09-05',	'2026-09-05',	'0',	NULL,	7273.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	945.49,	'{}'),
(27,	'989660',	'40115269',	3,	'2024-11-20',	'2025-11-20',	'1',	NULL,	1765.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	229.45,	'{}'),
(29,	'158317',	'258610668',	4,	'2024-07-12',	'2025-07-12',	'1',	NULL,	-1169.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	-94.98,	'{}'),
(30,	'158317',	'P000566884',	7,	'2024-11-20',	'2025-11-20',	'1',	NULL,	283.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	110.37,	'{"events": [{"id": 65, "policy_number": "P000566884", "transaction_type": "RWL", "start_date": "2024-11-20", "expiry_date": "2025-11-20", "transaction_date": null, "premium": 283.0, "commission_rate": 0.2, "actual_commission": 36.79, "statement_month": "2024-11-01", "line_of_business_id": null, "insurance_company_id": null}, {"id": 488, "policy_number": "P000566884", "transaction_type": "RWL", "start_date": "2025-11-20", "expiry_date": "2026-11-20", "transaction_date": null, "premium": 283.0, "commission_rate": 0.2, "actual_commission": 36.79, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 6}, {"id": 489, "policy_number": "P000566884", "transaction_type": "RWL", "start_date": "2025-11-20", "expiry_date": "2026-11-20", "transaction_date": null, "premium": 283.0, "commission_rate": 0.2, "actual_commission": 36.79, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 6}], "is_active": false, "latest_premium": 283.0}'),
(31,	'158317',	'A001029627',	4,	'2025-03-20',	'2026-03-20',	'1',	NULL,	1899.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	154.29,	'{}'),
(32,	'298562',	'20505940',	4,	'2024-11-07',	'2025-11-07',	'1',	NULL,	2520.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	204.75,	'{}'),
(34,	'181926',	'KD53UP775A',	4,	'2024-11-20',	'2025-11-20',	'1',	NULL,	249.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	20.23,	'{}'),
(37,	'232111',	'Y790104183',	4,	'2024-11-27',	'2025-11-27',	'1',	NULL,	1467.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	119.19,	'{}'),
(39,	'717394',	'10050016',	1,	'2024-10-31',	'2025-10-31',	'0',	NULL,	25500.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	13,	2071.88,	'{}'),
(40,	'717394',	'711596275',	4,	'2025-02-20',	'2026-02-20',	'1',	NULL,	11333.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	920.81,	'{}'),
(41,	'937141',	'A97135527PLA',	4,	'2024-11-08',	'2025-11-08',	'1',	NULL,	NULL,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	0.00,	'{}'),
(42,	'624040',	'1923540H01',	7,	'2024-11-15',	'2025-11-15',	'1',	NULL,	NULL,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	0.00,	'{}'),
(44,	'797693',	'A13240197PLA',	4,	'2024-11-20',	'2025-11-20',	'1',	NULL,	1675.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	136.09,	'{}'),
(47,	'277213',	'P000622668',	7,	'2024-07-30',	'2025-07-30',	'1',	NULL,	177.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	23.01,	'{}'),
(49,	'260136',	'A97117977PLA',	4,	'2025-10-18',	'2026-10-18',	'1',	NULL,	3499.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	284.29,	'{}'),
(50,	'328930',	'7M7928555H',	7,	'2024-04-20',	'2025-04-20',	'1',	NULL,	-899.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	-116.87,	'{}'),
(17,	'777465',	'10039913',	1,	'2025-09-19',	'2026-09-19',	'1',	NULL,	13000.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	13,	1267.50,	'{}'),
(33,	'399567',	'40080894',	3,	'2024-11-14',	'2025-11-14',	'1',	NULL,	1306.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	169.78,	'{}'),
(35,	'181926',	'P39716615PWP',	7,	'2025-05-31',	'2026-05-31',	'1',	NULL,	1039.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	1,	135.07,	'{}'),
(36,	'316834',	'X321402425',	4,	'2024-01-31',	'2025-01-30',	'1',	NULL,	-627.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-14',	0,	10,	-50.94,	'{}'),
(38,	'717394',	'GC5401053196',	3,	'2024-05-31',	'2025-05-31',	'1',	NULL,	-2146.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	7,	-278.98,	'{}'),
(45,	'616721',	'5012284C6',	3,	'2024-11-06',	'2025-11-06',	'1',	NULL,	NULL,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	0.00,	'{}'),
(46,	'616721',	'751302450',	6,	'2024-11-06',	'2025-11-06',	'1',	NULL,	NULL,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	0.00,	'{}'),
(48,	'260136',	'P44276721WRP',	7,	'2024-10-17',	'2025-10-17',	'1',	NULL,	-171.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	1,	-22.23,	'{}'),
(51,	'328930',	'258598562',	4,	'2024-05-16',	'2025-05-16',	'1',	NULL,	-2140.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	-173.88,	'{}'),
(52,	'328930',	'A001136028',	4,	'2024-11-15',	'2025-11-15',	'0',	NULL,	2963.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	240.74,	'{}'),
(53,	'328930',	'P000645157',	7,	'2024-11-15',	'2025-11-15',	'0',	NULL,	1202.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	156.26,	'{}'),
(54,	'619885',	'501100024',	4,	'2024-12-21',	'2025-12-21',	'1',	NULL,	5526.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	448.99,	'{}'),
(55,	'505584',	'A000870564',	4,	'2024-03-07',	'2025-03-07',	'1',	NULL,	64.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	5.20,	'{}'),
(56,	'505584',	'A39852575',	4,	'2025-06-04',	'2026-06-04',	'1',	NULL,	381.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	30.96,	'{}'),
(57,	'107070',	'COC0008608-00',	NULL,	'2024-12-23',	'2025-12-23',	'0',	NULL,	3527.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	19,	343.88,	'{}'),
(58,	'107070',	'COC0008608',	NULL,	'2025-08-23',	'2026-08-23',	'1',	NULL,	506.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	19,	49.34,	'{}'),
(59,	'107070',	'P97461930HAB',	7,	'2025-09-23',	'2026-09-23',	'0',	NULL,	1266.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	164.58,	'{}'),
(61,	'238110',	'RRB0002886',	NULL,	'2024-12-20',	'2025-12-20',	'1',	NULL,	NULL,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	19,	0.00,	'{}'),
(62,	'586138',	'30006661',	7,	'2024-12-12',	'2025-12-12',	'1',	NULL,	1144.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	148.72,	'{}'),
(63,	'586138',	'A39630805',	4,	'2025-09-04',	'2026-09-04',	'1',	NULL,	358.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	29.09,	'{}'),
(64,	'629895',	'40370791',	3,	'2024-12-07',	'2025-12-07',	'0',	NULL,	4005.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	520.65,	'{}'),
(65,	'300256',	'500215446',	4,	'2024-12-19',	'2025-12-19',	'1',	NULL,	6069.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	493.11,	'{}'),
(66,	'938609',	'A000846850',	4,	'2025-02-01',	'2026-02-01',	'1',	NULL,	2820.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	229.13,	'{}'),
(67,	'899356',	'P96166388HAB',	7,	'2024-12-14',	'2025-12-14',	'1',	NULL,	1645.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	213.85,	'{}'),
(68,	'899356',	'A96165233PLA',	4,	'2024-12-14',	'2025-12-14',	'1',	NULL,	2784.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	226.20,	'{}'),
(69,	'353619',	'A96565221PLA',	4,	'2024-12-05',	'2025-12-05',	'1',	NULL,	2254.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	183.14,	'{}'),
(70,	'139401',	'Y790646068',	4,	'2024-07-08',	'2025-07-08',	'1',	NULL,	-1308.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	-106.27,	'{}'),
(71,	'139401',	'H50000140055',	7,	'2025-02-28',	'2026-02-28',	'1',	NULL,	140.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	18.20,	'{}'),
(72,	'487994',	'1181935A01',	4,	'2024-12-14',	'2025-12-14',	'1',	NULL,	3018.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	245.21,	'{}'),
(73,	'833090',	'GA0805258165',	4,	'2025-05-07',	'2026-05-07',	'1',	NULL,	-150.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	7,	-12.19,	'{}'),
(74,	'833090',	'40204470',	3,	'2024-12-11',	'2025-12-11',	'1',	NULL,	1376.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	178.88,	'{}'),
(75,	'769243',	'A000914967',	4,	'2025-06-06',	'2026-06-06',	'1',	NULL,	2632.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	213.85,	'{}'),
(76,	'769243',	'P000529617',	7,	'2025-06-19',	'2026-06-19',	'1',	NULL,	1032.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	134.16,	'{}'),
(77,	'468776',	'500205830',	7,	'2024-12-03',	'2025-12-03',	'1',	NULL,	1757.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	228.41,	'{}'),
(78,	'468776',	'20513115',	4,	'2024-12-03',	'2025-12-03',	'1',	NULL,	5540.97,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	450.20,	'{}'),
(79,	'617492',	'500236663',	4,	'2024-12-22',	'2025-12-22',	'1',	NULL,	6677.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	542.51,	'{}'),
(80,	'617492',	'040267135',	3,	'2025-03-24',	'2026-03-24',	'1',	NULL,	1952.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	253.76,	'{}'),
(81,	'617492',	'4M7927425H',	7,	'2025-06-03',	'2026-06-03',	'1',	NULL,	3087.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	401.31,	'{}'),
(82,	'206779',	'500215391',	4,	'2024-12-03',	'2025-12-03',	'1',	NULL,	3386.31,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	275.15,	'{}'),
(84,	'812628',	'501288700',	3,	'2025-01-20',	'2026-01-20',	'1',	NULL,	4621.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	600.73,	'{}'),
(85,	'587462',	'501360923',	3,	'2025-01-02',	'2026-01-02',	'1',	NULL,	3292.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	427.96,	'{}'),
(86,	'587462',	'704021176',	6,	'2025-01-02',	'2026-01-02',	'1',	NULL,	1923.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	156.24,	'{}'),
(87,	'204125',	'X321051602',	4,	'2025-01-06',	'2026-01-06',	'1',	NULL,	2703.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	10,	219.62,	'{}'),
(88,	'742394',	'A97346122PLA',	4,	'2025-01-18',	'2026-01-18',	'0',	NULL,	3711.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	301.52,	'{}'),
(89,	'221429',	'V901661727',	3,	'2025-01-24',	'2026-01-24',	'1',	NULL,	1438.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	186.94,	'{}'),
(90,	'938609',	'1592397H01',	7,	'2025-01-18',	'2026-01-18',	'1',	NULL,	NULL,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	0.00,	'{}'),
(91,	'143308',	'502380424',	7,	'2025-01-18',	'2026-01-18',	'0',	NULL,	2053.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	266.89,	'{}'),
(92,	'236984',	'A10996114PLA',	4,	'2025-01-11',	'2026-01-11',	'1',	NULL,	3813.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	309.81,	'{}'),
(93,	'236984',	'P96983551HAB',	7,	'2025-01-11',	'2026-01-11',	'1',	NULL,	471.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	61.23,	'{}'),
(94,	'255682',	'500496225',	7,	'2025-01-10',	'2026-01-10',	'1',	NULL,	475.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	61.75,	'{}'),
(95,	'255682',	'500248063',	4,	'2025-01-10',	'2026-01-10',	'1',	NULL,	6389.44,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	519.14,	'{}'),
(96,	'699631',	'A000851406',	4,	'2025-01-17',	'2026-01-17',	'1',	NULL,	3121.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	253.58,	'{}'),
(97,	'761363',	'H50000100302',	7,	'2025-01-01',	'2026-01-01',	'1',	NULL,	287.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	37.31,	'{}'),
(98,	'113502',	'1574163H01',	7,	'2025-01-04',	'2026-01-04',	'1',	NULL,	1282.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	166.66,	'{}'),
(99,	'159777',	'A000818944',	4,	'2025-10-26',	'2026-10-26',	'1',	NULL,	6747.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	548.19,	'{}'),
(100,	'159777',	'P000503378',	7,	'2025-02-17',	'2026-02-17',	'1',	NULL,	772.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	100.36,	'{}'),
(101,	'174085',	'H50000111785',	7,	'2025-01-08',	'2026-01-08',	'1',	NULL,	1504.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	195.52,	'{}'),
(102,	'174085',	'A001197907',	4,	'2025-06-09',	'2026-06-09',	'0',	NULL,	1986.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	161.36,	'{}'),
(103,	'174085',	'502213596',	4,	'2025-08-27',	'2026-08-27',	'1',	NULL,	2266.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	184.11,	'{}'),
(105,	'161562',	'40343322',	3,	'2025-01-17',	'2026-01-17',	'1',	NULL,	1251.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-09',	0,	9,	162.63,	'{}'),
(106,	'451114',	'258450927',	4,	'2025-05-16',	'2026-05-16',	'1',	NULL,	7284.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	591.82,	'{}'),
(107,	'451114',	'358468713',	7,	'2025-08-04',	'2026-08-04',	'1',	NULL,	1749.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	227.37,	'{}'),
(108,	'119769',	'6741199508',	4,	'2025-01-06',	'2026-01-06',	'1',	NULL,	9647.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	783.82,	'{}'),
(109,	'119769',	'S1593998',	3,	'2025-01-07',	'2026-01-07',	'1',	NULL,	2258.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	293.54,	'{}'),
(112,	'242711',	'40054110',	3,	'2025-01-29',	'2026-01-29',	'1',	NULL,	27694.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-09',	0,	9,	3600.22,	'{}'),
(113,	'756617',	'S1634867',	3,	'2025-01-03',	'2026-01-03',	'1',	NULL,	2168.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	NULL,	281.84,	'{}'),
(114,	'472362',	'40291339',	3,	'2025-01-23',	'2026-01-23',	'1',	NULL,	4397.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	571.61,	'{}'),
(115,	'449521',	'7M7997775A',	4,	'2025-01-27',	'2026-01-27',	'1',	NULL,	10262.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	833.79,	'{}'),
(116,	'449521',	'7M7997775H',	7,	'2025-01-27',	'2026-01-27',	'1',	NULL,	2812.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	365.56,	'{}'),
(117,	'449521',	'A97358877PLA',	4,	'2025-02-20',	'2026-02-20',	'0',	NULL,	4029.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	327.36,	'{}'),
(119,	'650743',	'47348040',	3,	'2025-02-01',	'2026-02-01',	'0',	NULL,	2342.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	NULL,	304.46,	'{}'),
(120,	'235487',	'2688450A01',	4,	'2025-02-10',	'2026-02-10',	'0',	NULL,	3181.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	258.46,	'{}'),
(121,	'235487',	'41039980',	4,	'2025-10-16',	'2026-10-16',	'1',	NULL,	5133.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	417.06,	'{}'),
(104,	'161562',	'040343322',	3,	'2025-01-17',	'2026-01-17',	'1',	NULL,	-676.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	-87.88,	'{}'),
(110,	'242711',	'64002242',	5,	'2025-01-29',	'2026-01-29',	'1',	NULL,	9016.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	732.55,	'{}'),
(111,	'242711',	'040054110',	3,	'2025-01-29',	'2026-01-29',	'1',	NULL,	-11908.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	-1548.04,	'{}'),
(118,	'121819',	'V90126371-4',	3,	'2025-01-24',	'2026-01-24',	'1',	NULL,	1046.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	4,	135.98,	'{}'),
(122,	'235487',	'V901491851',	3,	'2025-08-09',	'2026-08-09',	'1',	NULL,	2801.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	364.13,	'{}'),
(123,	'939246',	'1400027A01',	4,	'2025-02-03',	'2026-02-03',	'1',	NULL,	5134.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	417.14,	'{}'),
(124,	'939246',	'P000624404',	7,	'2025-08-15',	'2026-08-15',	'1',	NULL,	2029.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	263.77,	'{}'),
(125,	'312925',	'A001160517',	4,	'2025-02-07',	'2026-02-07',	'0',	NULL,	4442.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	360.91,	'{}'),
(126,	'458354',	'KN26NL498A',	4,	'2025-02-28',	'2026-02-28',	'1',	NULL,	2701.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	219.46,	'{}'),
(127,	'458354',	'KN26NL498H',	7,	'2025-02-28',	'2026-02-28',	'1',	NULL,	291.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	37.83,	'{}'),
(128,	'545589',	'340092139',	7,	'2025-02-17',	'2026-02-17',	'1',	NULL,	982.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	127.66,	'{}'),
(129,	'545589',	'240091440',	4,	'2025-02-17',	'2026-02-17',	'1',	NULL,	6391.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	519.27,	'{}'),
(130,	'681660',	'X400069772',	4,	'2025-08-15',	'2026-08-15',	'1',	NULL,	2014.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	10,	163.63,	'{}'),
(131,	'202297',	'A96187988PLA',	4,	'2025-02-11',	'2026-02-11',	'1',	NULL,	862.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	70.04,	'{}'),
(132,	'100809',	'A96813536PLA',	4,	'2025-02-25',	'2026-02-25',	'1',	NULL,	2818.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	228.96,	'{}'),
(133,	'585572',	'7M7998863H',	7,	'2025-04-07',	'2026-04-07',	'1',	NULL,	1520.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	197.60,	'{}'),
(134,	'585572',	'7M7998863A',	4,	'2025-04-07',	'2026-04-07',	'1',	NULL,	1544.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-11',	0,	3,	125.45,	'{"events": [{"id": 526, "policy_number": "7M7998863A", "transaction_type": "PCH", "start_date": "2025-04-07", "expiry_date": null, "transaction_date": "2025-11-15", "premium": 139.0, "commission_rate": 0.125, "actual_commission": 11.29375, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 3}, {"id": 226, "policy_number": "7M7998863A", "transaction_type": "RWL", "start_date": "2025-04-07", "expiry_date": "2026-04-07", "transaction_date": null, "premium": 1405.0, "commission_rate": 0.125, "actual_commission": 114.16, "statement_month": "2025-04", "line_of_business_id": null, "insurance_company_id": null}], "is_active": true, "latest_premium": 1544.0}'),
(135,	'320788',	'A001163438',	4,	'2025-02-18',	'2026-02-18',	'0',	NULL,	4969.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	403.73,	'{}'),
(136,	'611489',	'A50000136496',	4,	'2025-02-22',	'2026-02-22',	'1',	NULL,	2757.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	224.01,	'{}'),
(137,	'995060',	'X322590574',	4,	'2025-02-20',	'2026-02-20',	'1',	NULL,	4890.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	10,	397.31,	'{}'),
(138,	'973123',	'A97265790PLA',	4,	'2025-08-24',	'2026-08-24',	'1',	NULL,	3950.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	320.94,	'{}'),
(139,	'973123',	'P97266038HAB',	7,	'2025-08-24',	'2026-08-24',	'1',	NULL,	3528.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	458.64,	'{}'),
(140,	'576635',	'Y790739004',	4,	'2024-08-06',	'2025-08-06',	'1',	NULL,	-292.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	-23.73,	'{}'),
(141,	'576635',	'A50000468119',	4,	'2025-08-06',	'2026-08-06',	'1',	NULL,	5139.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	417.54,	'{}'),
(142,	'343047',	'H50000127582',	7,	'2025-02-09',	'2026-02-09',	'1',	NULL,	225.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	29.25,	'{}'),
(143,	'343047',	'A50000129632',	4,	'2025-02-09',	'2026-02-09',	'1',	NULL,	1588.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	129.03,	'{}'),
(144,	'730244',	'A96186379PLA',	4,	'2025-02-07',	'2026-02-07',	'1',	NULL,	7183.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	583.62,	'{}'),
(145,	'730244',	'H50000176598',	7,	'2025-04-22',	'2026-04-22',	'1',	NULL,	1621.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	210.73,	'{}'),
(146,	'480403',	'CATEL51989',	2,	'2025-01-24',	'2026-01-24',	'1',	NULL,	5936.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-08',	0,	21,	578.76,	'{}'),
(147,	'858432',	'P97357886HAB',	7,	'2025-02-15',	'2026-02-15',	'0',	NULL,	5082.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	660.66,	'{}'),
(151,	'265320',	'H50000142908',	7,	'2025-03-05',	'2026-03-05',	'1',	NULL,	504.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	65.52,	'{}'),
(152,	'480082',	'A97266392PLA',	4,	'2025-08-23',	'2026-08-23',	'1',	NULL,	5453.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	443.06,	'{}'),
(153,	'480082',	'P97266393HAB',	7,	'2025-08-23',	'2026-08-23',	'1',	NULL,	499.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	64.87,	'{}'),
(154,	'422714',	'A96385214PLA',	4,	'2024-08-17',	'2025-08-17',	'1',	NULL,	124.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	10.07,	'{}'),
(155,	'422714',	'P96393154HAB',	7,	'2024-08-17',	'2025-08-17',	'1',	NULL,	-52.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	-6.76,	'{}'),
(156,	'112307',	'A39832329',	4,	'2025-03-31',	'2026-03-31',	'1',	NULL,	1496.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	121.55,	'{}'),
(157,	'112307',	'RA12509',	NULL,	'2025-04-27',	'2026-04-27',	'1',	NULL,	443.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-08',	0,	20,	43.19,	'{}'),
(158,	'112307',	'A96272486PLA',	4,	'2025-09-26',	'2026-09-26',	'1',	NULL,	2020.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	164.12,	'{}'),
(159,	'112307',	'P13246505HAB',	7,	'2025-09-26',	'2026-09-26',	'1',	NULL,	8781.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	1141.53,	'{}'),
(161,	'276842',	'501202075',	4,	'2025-03-30',	'2026-03-30',	'1',	NULL,	7918.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	643.34,	'{}'),
(162,	'246789',	'H50000148475',	7,	'2025-03-12',	'2026-03-12',	'1',	NULL,	1328.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	172.64,	'{}'),
(163,	'246789',	'A50000146823',	4,	'2025-03-10',	'2026-03-10',	'1',	NULL,	3630.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	294.94,	'{}'),
(164,	'101061',	'501999049',	7,	'2025-03-20',	'2026-03-20',	'1',	NULL,	5028.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	653.64,	'{}'),
(167,	'581729',	'C44682',	2,	'2025-03-15',	'2026-03-15',	'1',	NULL,	4137.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-08',	0,	16,	403.36,	'{}'),
(168,	'284769',	'785871466',	3,	'2025-03-18',	'2026-03-18',	'1',	NULL,	3016.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	392.08,	'{}'),
(169,	'404602',	'P97180965HAB',	7,	'2025-03-08',	'2026-03-08',	'1',	NULL,	825.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	107.25,	'{}'),
(170,	'404602',	'A97180963PLA',	4,	'2025-03-08',	'2026-03-08',	'1',	NULL,	4957.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	402.76,	'{}'),
(172,	'160681',	'502358583',	4,	'2025-01-06',	'2026-01-06',	'0',	NULL,	10830.71,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	879.99,	'{}'),
(173,	'176957',	'P13392362HAB',	7,	'2025-03-29',	'2026-03-29',	'1',	NULL,	692.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	89.96,	'{}'),
(174,	'176957',	'A13392350PLA',	4,	'2025-03-29',	'2026-03-29',	'1',	NULL,	2897.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	235.39,	'{}'),
(176,	'169782',	'AA2720845A',	4,	'2024-10-25',	'2025-10-25',	'1',	NULL,	-1370.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	-111.31,	'{}'),
(177,	'945385',	'6741165687',	4,	'2025-03-29',	'2026-03-29',	'1',	NULL,	4141.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	336.46,	'{}'),
(178,	'705828',	'45159770',	3,	'2025-04-10',	'2026-04-10',	'1',	NULL,	1984.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	257.92,	'{}'),
(179,	'163872',	'A97386546PLA',	4,	'2025-04-23',	'2026-04-23',	'0',	NULL,	3343.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	271.62,	'{}'),
(180,	'973715',	'SR095093',	2,	'2025-04-09',	'2026-04-09',	'1',	NULL,	3000.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-08',	0,	18,	292.50,	'{}'),
(181,	'200796',	'A001177669',	4,	'2025-04-03',	'2026-04-03',	'0',	NULL,	971.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	78.89,	'{}'),
(182,	'771325',	'20019047',	4,	'2025-04-20',	'2026-04-20',	'1',	NULL,	2613.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	212.31,	'{}'),
(183,	'606179',	'P000665890',	7,	'2025-04-06',	'2026-04-06',	'0',	NULL,	1084.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	140.92,	'{}'),
(184,	'606179',	'A001175370',	4,	'2025-04-06',	'2026-04-06',	'0',	NULL,	1293.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	105.06,	'{}'),
(185,	'969630',	'A50000179791',	4,	'2025-04-25',	'2026-04-25',	'1',	NULL,	2407.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	195.57,	'{}'),
(186,	'191146',	'A96383629PLA',	4,	'2025-04-13',	'2026-04-13',	'1',	NULL,	1445.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	117.41,	'{}'),
(166,	'101061',	'P39921988PWP',	7,	'2025-07-28',	'2026-07-28',	'1',	NULL,	413.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	1,	53.69,	'{}'),
(150,	'368298',	'VLO-PKG-00007724',	2,	'2025-03-28',	'2026-03-28',	'1',	NULL,	5050.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-14',	0,	24,	492.38,	'{}'),
(175,	'288566',	'501223L7V',	3,	'2025-03-16',	'2026-03-16',	'1',	NULL,	7427.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	3,	965.51,	'{}'),
(148,	'492267',	'501223T55',	3,	'2023-11-08',	'2024-11-07',	'1',	NULL,	-1979.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	3,	-257.27,	'{}'),
(160,	'676507',	'040126170',	3,	'2025-03-09',	'2026-03-09',	'1',	NULL,	1352.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	175.76,	'{}'),
(149,	'368298',	'ESN0140227376',	2,	'2025-03-28',	'2026-03-28',	'1',	NULL,	3625.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	24,	353.44,	'{}'),
(187,	'318810',	'C847443015',	3,	'2025-04-29',	'2026-04-29',	'1',	NULL,	7983.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-11',	0,	4,	1037.79,	'{"events": [{"id": 517, "policy_number": "C847443015", "transaction_type": "PCH", "start_date": "2025-04-29", "expiry_date": null, "transaction_date": "2025-11-15", "premium": 5507.0, "commission_rate": 0.2, "actual_commission": 715.91, "statement_month": "2025-11", "line_of_business_id": 3, "insurance_company_id": 4}, {"id": 301, "policy_number": "C847443015", "transaction_type": "RWL", "start_date": "2025-04-29", "expiry_date": "2026-04-29", "transaction_date": null, "premium": 2476.0, "commission_rate": 0.2, "actual_commission": 321.88, "statement_month": "2025-04", "line_of_business_id": null, "insurance_company_id": null}], "is_active": true, "latest_premium": 7983.0}'),
(188,	'358827',	'20236439',	4,	'2025-04-05',	'2026-04-05',	'1',	NULL,	2354.37,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	191.29,	'{}'),
(189,	'358827',	'501116854',	7,	'2025-01-25',	'2026-01-25',	'1',	NULL,	597.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	77.61,	'{}'),
(190,	'128348',	'4M7913198H',	7,	'2025-04-30',	'2026-04-30',	'1',	NULL,	1458.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	189.54,	'{}'),
(193,	'123778',	'730523253',	5,	'2025-05-05',	'2026-05-05',	'1',	NULL,	16582.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	1347.29,	'{}'),
(194,	'472418',	'29908460',	4,	'2025-04-30',	'2026-04-30',	'1',	NULL,	2372.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	192.73,	'{}'),
(195,	'472418',	'46476600',	7,	'2025-09-15',	'2026-09-15',	'1',	NULL,	1279.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	166.27,	'{}'),
(196,	'751463',	'A50000172964',	4,	'2025-04-19',	'2026-04-19',	'1',	NULL,	2262.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	183.79,	'{}'),
(197,	'751463',	'H50000214368',	7,	'2025-05-31',	'2026-05-31',	'1',	NULL,	417.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	54.21,	'{}'),
(198,	'757957',	'258092574',	4,	'2024-06-05',	'2025-06-05',	'1',	NULL,	-307.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	-24.94,	'{}'),
(199,	'876923',	'1647921A01',	4,	'2025-04-07',	'2026-04-07',	'0',	NULL,	4067.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	330.45,	'{}'),
(200,	'991510',	'A97390295PLA',	4,	'2025-04-30',	'2026-04-30',	'0',	NULL,	4762.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	386.91,	'{}'),
(201,	'524987',	'A19968566PLA',	4,	'2025-04-25',	'2026-04-25',	'1',	NULL,	1683.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	136.74,	'{}'),
(202,	'525032',	'A97222534PLA',	4,	'2025-05-29',	'2026-05-29',	'1',	NULL,	2317.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	188.26,	'{}'),
(203,	'488480',	'P10998159HAB',	7,	'2025-05-13',	'2026-05-13',	'1',	NULL,	1538.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	199.94,	'{}'),
(204,	'488480',	'A19975061PLA',	4,	'2025-05-13',	'2026-05-13',	'1',	NULL,	911.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	74.02,	'{}'),
(205,	'151254',	'A97076403PLA',	4,	'2025-05-31',	'2026-05-31',	'1',	NULL,	2364.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	192.07,	'{}'),
(206,	'706308',	'6741292086',	4,	'2025-03-15',	'2026-03-15',	'1',	NULL,	4665.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	379.04,	'{}'),
(207,	'884120',	'A97235329PLA',	4,	'2025-05-30',	'2026-05-30',	'1',	NULL,	4029.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	327.36,	'{}'),
(208,	'797665',	'500899781',	7,	'2025-06-08',	'2026-06-08',	'1',	NULL,	454.36,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	59.06,	'{}'),
(209,	'797665',	'501037658',	4,	'2025-10-24',	'2026-10-24',	'1',	NULL,	NULL,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	-0.01,	'{}'),
(210,	'797665',	'A39623241',	4,	'2025-05-24',	'2026-05-24',	'1',	NULL,	412.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	33.47,	'{}'),
(211,	'797665',	'A50000813911',	4,	'2025-10-24',	'2026-10-24',	'0',	NULL,	1929.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	156.73,	'{}'),
(212,	'797665',	'H50000813912',	7,	'2025-10-24',	'2026-10-24',	'0',	NULL,	851.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	110.63,	'{}'),
(213,	'119348',	'A96469112PLA',	4,	'2025-05-09',	'2026-05-09',	'1',	NULL,	2018.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	163.96,	'{}'),
(214,	'770133',	'KT29TB842A',	4,	'2025-05-28',	'2026-05-28',	'1',	NULL,	3891.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	316.14,	'{}'),
(215,	'770133',	'20687776',	4,	'2025-05-28',	'2026-05-28',	'1',	NULL,	2096.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	170.30,	'{}'),
(216,	'770133',	'500614658',	4,	'2025-06-30',	'2026-06-30',	'1',	NULL,	1211.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	98.39,	'{}'),
(217,	'770133',	'500120658',	7,	'2025-08-24',	'2026-08-24',	'1',	NULL,	2055.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	267.15,	'{}'),
(218,	'381960',	'P96386633HAB',	7,	'2024-08-13',	'2025-08-13',	'1',	NULL,	-3586.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	-466.18,	'{}'),
(219,	'805198',	'1497991A01',	4,	'2025-05-21',	'2026-05-21',	'1',	NULL,	668.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	54.28,	'{}'),
(220,	'608742',	'B50000366798',	4,	'2025-05-10',	'2026-05-10',	'0',	NULL,	4219.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	5,	342.79,	'{}'),
(221,	'300033',	'A96350746PLA',	4,	'2025-05-02',	'2026-05-02',	'1',	NULL,	2942.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	239.04,	'{}'),
(222,	'622910',	'A000904160',	4,	'2025-05-13',	'2026-05-13',	'1',	NULL,	2494.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-11',	0,	6,	202.64,	'{"events": [{"id": 529, "policy_number": "A000904160", "transaction_type": "PCH", "start_date": "2025-05-13", "expiry_date": null, "transaction_date": "2025-11-28", "premium": 504.0, "commission_rate": 0.125, "actual_commission": 40.95, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 6}, {"id": 351, "policy_number": "A000904160", "transaction_type": "RWL", "start_date": "2025-05-13", "expiry_date": "2026-05-13", "transaction_date": null, "premium": 1990.0, "commission_rate": 0.125, "actual_commission": 161.69, "statement_month": "2025-05", "line_of_business_id": null, "insurance_company_id": null}], "is_active": true, "latest_premium": 2494.0}'),
(223,	'622910',	'P000524022',	7,	'2025-05-13',	'2026-05-13',	'1',	NULL,	988.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	128.44,	'{}'),
(224,	'978482',	'7M7999692A',	4,	'2025-05-21',	'2026-05-21',	'1',	NULL,	2969.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	241.23,	'{}'),
(225,	'978482',	'7M7999692H',	7,	'2025-05-21',	'2026-05-21',	'1',	NULL,	1715.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	222.95,	'{}'),
(226,	'379639',	'500332813',	7,	'2025-04-30',	'2026-04-30',	'1',	NULL,	651.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	84.63,	'{}'),
(227,	'379639',	'500332808',	4,	'2025-05-01',	'2026-05-01',	'1',	NULL,	2596.38,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	210.95,	'{}'),
(228,	'834202',	'X250522627',	2,	'2025-05-27',	'2026-05-27',	'1',	NULL,	40250.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-08',	0,	22,	3924.38,	'{}'),
(229,	'932166',	'6951443',	6,	'2025-05-28',	'2026-05-28',	'1',	NULL,	1858.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	150.96,	'{}'),
(231,	'267717',	'44212910',	4,	'2024-12-06',	'2025-12-06',	'1',	NULL,	1211.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	17,	98.39,	'{}'),
(232,	'267717',	'45659360',	4,	'2025-06-28',	'2026-06-28',	'1',	NULL,	2604.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	17,	211.57,	'{}'),
(233,	'267717',	'45635230',	7,	'2025-06-28',	'2026-06-28',	'1',	NULL,	481.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	17,	62.53,	'{}'),
(234,	'746287',	'A96478624PLA',	4,	'2025-05-29',	'2026-05-29',	'1',	NULL,	7839.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	636.92,	'{}'),
(235,	'746287',	'P96486779HAB',	7,	'2025-05-29',	'2026-05-29',	'1',	NULL,	4592.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	596.96,	'{}'),
(238,	'291320',	'C50000490750',	3,	'2025-06-27',	'2026-06-27',	'0',	NULL,	1625.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	211.25,	'{}'),
(239,	'851803',	'H50000270271',	7,	'2025-06-15',	'2026-06-15',	'1',	NULL,	1599.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	207.87,	'{}'),
(240,	'851803',	'XEPSIGHR',	7,	'2025-06-15',	'2026-06-15',	'0',	NULL,	1491.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	15,	193.83,	'{}'),
(241,	'851803',	'GA0232378828',	4,	'2025-01-09',	'2026-01-09',	'1',	NULL,	67.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-09',	0,	7,	5.44,	'{}'),
(242,	'304937',	'40388255',	3,	'2025-06-16',	'2026-06-16',	'0',	NULL,	2117.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	275.21,	'{}'),
(243,	'936282',	'SLE01095',	2,	'2025-06-01',	'2026-06-01',	'1',	NULL,	10430.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-08',	0,	23,	1016.92,	'{}'),
(244,	'877447',	'A50000283599',	4,	'2025-06-27',	'2026-06-27',	'1',	NULL,	NULL,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	0.00,	'{}'),
(245,	'877447',	'502577231',	4,	'2025-06-27',	'2026-06-27',	'0',	NULL,	3583.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	291.12,	'{}'),
(236,	'746287',	'P39937455PWP',	7,	'2025-07-04',	'2026-07-04',	'1',	NULL,	460.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	1,	59.80,	'{}'),
(237,	'746287',	'P39922023PWP',	7,	'2025-07-28',	'2026-07-28',	'1',	NULL,	476.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	1,	61.88,	'{}'),
(191,	'406232',	'47831430',	3,	'2025-04-16',	'2026-04-16',	'0',	NULL,	2253.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	12,	292.89,	'{}'),
(230,	'932166',	'040003242',	3,	'2025-05-28',	'2026-05-28',	'1',	NULL,	2407.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	312.91,	'{}'),
(246,	'813382',	'A97076937PLA',	4,	'2025-06-03',	'2026-06-03',	'1',	NULL,	5337.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	433.63,	'{}'),
(247,	'813382',	'P97076939HAB',	7,	'2025-06-03',	'2026-06-03',	'1',	NULL,	1343.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	174.59,	'{}'),
(248,	'771991',	'6741289265',	4,	'2024-10-20',	'2025-10-20',	'1',	NULL,	-971.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	-78.89,	'{}'),
(249,	'212563',	'10047755',	1,	'2025-06-06',	'2026-06-06',	'1',	NULL,	20000.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	13,	1625.00,	'{}'),
(250,	'212563',	'10049920',	1,	'2025-10-12',	'2026-10-12',	'1',	NULL,	12000.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	13,	975.00,	'{}'),
(251,	'735900',	'A50000257807',	4,	'2025-06-16',	'2026-06-16',	'1',	NULL,	1268.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	103.02,	'{}'),
(252,	'255580',	'A96237663PLA',	4,	'2025-06-13',	'2026-06-13',	'1',	NULL,	1699.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	138.04,	'{}'),
(253,	'335032',	'48158400',	3,	'2025-06-13',	'2026-06-13',	'0',	NULL,	2915.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	378.95,	'{}'),
(255,	'500894',	'45597160',	4,	'2025-06-16',	'2026-06-16',	'1',	NULL,	3362.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	273.16,	'{}'),
(256,	'538966',	'340502841',	7,	'2025-06-01',	'2026-06-01',	'0',	NULL,	254.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	33.02,	'{}'),
(257,	'803213',	'A50000394939',	4,	'2025-07-29',	'2026-07-29',	'1',	NULL,	3199.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	259.92,	'{}'),
(258,	'342200',	'42977830',	4,	'2025-07-09',	'2026-07-09',	'1',	NULL,	2282.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	2,	12,	185.41,	'{}'),
(259,	'820040',	'V901062017',	3,	'2025-07-28',	'2026-07-28',	'1',	NULL,	4600.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	598.00,	'{}'),
(260,	'763542',	'A97436109PLA',	4,	'2025-07-23',	'2026-07-23',	'0',	NULL,	2117.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	172.01,	'{}'),
(261,	'763542',	'JKAXGLIO',	7,	'2025-10-17',	'2026-10-17',	'0',	NULL,	342.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	15,	44.46,	'{}'),
(262,	'351049',	'P000692694',	7,	'2025-07-26',	'2026-07-26',	'0',	NULL,	248.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	32.24,	'{}'),
(263,	'351049',	'A001227034',	4,	'2025-07-26',	'2026-07-26',	'0',	NULL,	2166.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	175.99,	'{}'),
(265,	'590780',	'A001248488',	4,	'2025-08-28',	'2026-08-28',	'0',	NULL,	2892.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	234.97,	'{}'),
(266,	'900904',	'711605935',	4,	'2025-07-23',	'2026-07-23',	'1',	NULL,	2736.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	222.30,	'{}'),
(267,	'512224',	'502580709',	4,	'2025-07-01',	'2026-07-01',	'0',	NULL,	1317.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	107.01,	'{}'),
(268,	'106868',	'P97423995HAB',	7,	'2025-07-07',	'2026-07-07',	'0',	NULL,	1235.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	160.55,	'{}'),
(269,	'678679',	'A96301983PLA',	4,	'2025-07-19',	'2026-07-19',	'1',	NULL,	1628.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	132.28,	'{}'),
(270,	'678679',	'P96615748HAB',	7,	'2025-07-19',	'2026-07-19',	'1',	NULL,	1293.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	168.09,	'{}'),
(271,	'345070',	'501263696',	3,	'2025-07-19',	'2026-07-19',	'1',	NULL,	1353.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	175.89,	'{}'),
(273,	'891525',	'48336990',	3,	'2025-07-11',	'2026-07-11',	'0',	NULL,	1311.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	170.43,	'{}'),
(274,	'135065',	'258322447',	4,	'2025-07-06',	'2026-07-06',	'1',	NULL,	6296.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	511.55,	'{}'),
(275,	'135065',	'358608973',	7,	'2025-07-06',	'2026-07-06',	'1',	NULL,	2149.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	8,	279.37,	'{}'),
(276,	'859859',	'501335101',	4,	'2025-07-10',	'2026-07-10',	'1',	NULL,	10131.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	823.14,	'{}'),
(277,	'642505',	'P96301155HAB',	7,	'2025-07-20',	'2026-07-20',	'1',	NULL,	2411.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	313.43,	'{}'),
(278,	'642505',	'A96180036PLA',	4,	'2025-07-20',	'2026-07-20',	'1',	NULL,	8253.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	670.56,	'{}'),
(282,	'547678',	'502645586',	4,	'2025-08-19',	'2026-08-19',	'0',	NULL,	2010.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	163.31,	'{}'),
(283,	'562056',	'500435409',	4,	'2024-10-07',	'2025-10-07',	'1',	NULL,	390.29,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	31.71,	'{}'),
(284,	'562056',	'A97467534PLA',	4,	'2025-10-07',	'2026-10-07',	'0',	NULL,	4703.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	382.12,	'{}'),
(285,	'562056',	'P97467574HAB',	7,	'2025-10-07',	'2026-10-07',	'0',	NULL,	1494.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	194.22,	'{}'),
(286,	'271685',	'500122777',	4,	'2025-08-31',	'2026-08-31',	'1',	NULL,	3734.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	303.39,	'{}'),
(287,	'338424',	'1469701A01',	4,	'2025-08-02',	'2026-08-02',	'1',	NULL,	1492.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	2,	121.22,	'{}'),
(288,	'491189',	'A97443874PLA',	4,	'2025-08-19',	'2026-08-19',	'0',	NULL,	5349.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	434.61,	'{}'),
(289,	'491189',	'P97447682HAB',	7,	'2025-08-19',	'2026-08-19',	'0',	NULL,	371.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	48.23,	'{}'),
(290,	'378648',	'KM78PK374A',	4,	'2025-08-21',	'2026-08-21',	'1',	NULL,	3982.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	323.54,	'{}'),
(291,	'378648',	'KM78PK374H',	7,	'2025-08-21',	'2026-08-21',	'1',	NULL,	970.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	126.10,	'{}'),
(292,	'447037',	'20385479',	4,	'2025-08-25',	'2026-08-25',	'1',	NULL,	4367.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	354.82,	'{}'),
(293,	'358753',	'KB52UQ733A',	4,	'2025-08-23',	'2026-08-23',	'1',	NULL,	6527.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	530.32,	'{}'),
(294,	'852784',	'P97259376HAB',	7,	'2025-08-13',	'2026-08-13',	'1',	NULL,	331.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	43.03,	'{}'),
(295,	'938028',	'A96386536PLA',	4,	'2025-08-18',	'2026-08-18',	'1',	NULL,	2996.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	243.43,	'{}'),
(296,	'330188',	'A97262782PLA',	4,	'2025-08-20',	'2026-08-20',	'1',	NULL,	3000.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	243.75,	'{}'),
(297,	'517006',	'500980108',	4,	'2025-08-27',	'2026-08-27',	'1',	NULL,	7454.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	605.64,	'{}'),
(299,	'277030',	'A96981879PLA',	4,	'2025-07-11',	'2026-07-11',	'1',	NULL,	2822.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	229.29,	'{}'),
(300,	'268243',	'B50000611507',	4,	'2025-07-30',	'2026-07-30',	'0',	NULL,	4964.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	5,	403.32,	'{}'),
(301,	'534690',	'48552520',	3,	'2025-08-15',	'2026-08-15',	'0',	NULL,	1274.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	165.62,	'{}'),
(302,	'875123',	'040333024',	3,	'2025-08-22',	'2026-08-22',	'1',	NULL,	2710.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	352.30,	'{}'),
(303,	'720496',	'A13208988PLA',	4,	'2025-08-13',	'2026-08-13',	'1',	NULL,	2871.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	233.27,	'{}'),
(304,	'189674',	'P97096391HAB',	7,	'2025-08-02',	'2026-08-02',	'1',	NULL,	1363.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	177.19,	'{}'),
(305,	'137811',	'X321153507',	4,	'2025-08-17',	'2026-08-17',	'1',	NULL,	11257.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	10,	914.63,	'{}'),
(306,	'763281',	'500127468',	7,	'2025-08-31',	'2026-08-31',	'1',	NULL,	1990.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	258.70,	'{}'),
(307,	'763281',	'500127454',	4,	'2025-09-05',	'2026-09-05',	'1',	NULL,	1178.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	95.71,	'{}'),
(308,	'115409',	'A97100889PLA',	4,	'2025-08-20',	'2026-08-20',	'1',	NULL,	2518.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	204.59,	'{}'),
(309,	'115409',	'P97104417HAB',	7,	'2025-08-20',	'2026-08-20',	'1',	NULL,	1437.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	186.81,	'{}'),
(310,	'818135',	'44459960',	4,	'2025-01-13',	'2026-01-13',	'1',	NULL,	4031.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	12,	327.52,	'{}'),
(311,	'177622',	'AA2387496A',	4,	'2025-09-08',	'2026-09-08',	'1',	NULL,	2070.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	168.19,	'{}'),
(312,	'894557',	'A96777516PLA',	4,	'2025-09-27',	'2026-09-27',	'1',	NULL,	4150.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	337.19,	'{}'),
(313,	'251675',	'P96392302HAB',	7,	'2025-09-10',	'2026-09-10',	'1',	NULL,	490.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	63.70,	'{}'),
(314,	'753948',	'P96507667HAB',	7,	'2025-09-10',	'2026-09-10',	'1',	NULL,	1244.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	161.72,	'{}'),
(315,	'753948',	'A96502060PLA',	4,	'2025-09-10',	'2026-09-10',	'1',	NULL,	1430.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	116.19,	'{}'),
(316,	'464723',	'GA9916155729',	4,	'2023-12-20',	'2024-12-19',	'1',	NULL,	-344.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	7,	-27.95,	'{}'),
(264,	'590780',	'43179550',	4,	'2025-07-31',	'2026-07-31',	'1',	NULL,	1052.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-14',	0,	12,	85.48,	'{}'),
(272,	'583320',	'40305170',	3,	'2025-07-15',	'2026-07-15',	'1',	NULL,	1469.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	190.97,	'{}'),
(254,	'347926',	'040357361',	3,	'2024-07-19',	'2025-07-19',	'1',	NULL,	-1232.00,	'0',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	12,	-160.16,	'{}'),
(298,	'364322',	'STR0000158',	2,	'2025-08-23',	'2026-08-23',	'1',	NULL,	1549.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	19,	151.03,	'{}'),
(279,	'672279',	'40393847',	3,	'2025-08-28',	'2026-08-28',	'0',	NULL,	1000.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	81.25,	'{}'),
(317,	'731696',	'540539132',	4,	'2025-08-22',	'2026-08-22',	'0',	NULL,	5211.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	11,	423.39,	'{}'),
(318,	'613833',	'501426951',	4,	'2025-09-26',	'2026-09-26',	'1',	NULL,	1425.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	115.78,	'{}'),
(319,	'166108',	'A50000532525',	4,	'2025-09-13',	'2026-09-13',	'1',	NULL,	3387.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	275.19,	'{}'),
(320,	'166108',	'H50000532451',	7,	'2025-09-13',	'2026-09-13',	'1',	NULL,	693.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	4,	90.09,	'{}'),
(323,	'195387',	'502765780',	4,	'2025-10-30',	'2026-10-30',	'0',	NULL,	4058.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	329.71,	'{}'),
(324,	'195387',	'502765886',	7,	'2025-10-30',	'2026-10-30',	'0',	NULL,	841.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	109.33,	'{}'),
(325,	'646711',	'500162676',	4,	'2025-10-10',	'2026-10-10',	'1',	NULL,	3710.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	301.44,	'{}'),
(326,	'611437',	'751299970A',	4,	'2025-10-31',	'2026-10-31',	'1',	NULL,	2268.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	184.28,	'{}'),
(327,	'508367',	'KT38GM773A',	4,	'2025-10-09',	'2026-10-09',	'0',	NULL,	2682.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	217.91,	'{}'),
(328,	'994545',	'DQZCXLPI',	7,	'2025-02-23',	'2026-02-23',	'0',	NULL,	301.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	15,	39.13,	'{}'),
(329,	'225563',	'040366248',	3,	'2025-10-23',	'2026-10-23',	'1',	NULL,	2095.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	272.35,	'{}'),
(330,	'252780',	'A001257146',	4,	'2025-10-11',	'2026-10-11',	'0',	NULL,	2035.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	165.34,	'{}'),
(331,	'252780',	'P000707140',	7,	'2025-10-11',	'2026-10-11',	'0',	NULL,	1141.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	6,	148.33,	'{}'),
(332,	'667027',	'P96529827HAB',	7,	'2025-10-13',	'2026-10-13',	'1',	NULL,	1538.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	199.94,	'{}'),
(333,	'667027',	'A96529774PLA',	4,	'2025-10-13',	'2026-10-13',	'1',	NULL,	5002.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	1,	406.41,	'{}'),
(334,	'403137',	'040364140',	3,	'2025-10-01',	'2026-10-01',	'1',	NULL,	747.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	97.11,	'{}'),
(335,	'517849',	'AA2720764H',	7,	'2025-10-23',	'2026-10-23',	'1',	NULL,	1734.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	225.42,	'{}'),
(336,	'517849',	'AA2720764A',	4,	'2025-10-23',	'2026-10-23',	'1',	NULL,	3375.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	3,	274.21,	'{}'),
(337,	'713225',	'502710943',	4,	'2025-10-14',	'2026-10-14',	'0',	NULL,	1589.00,	'1',	0.1250,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	129.11,	'{}'),
(338,	'713225',	'502715925',	7,	'2025-10-17',	'2026-10-17',	'0',	NULL,	390.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-08',	0,	9,	50.70,	'{}'),
(340,	'158317',	'P000566884',	7,	'2025-11-20',	'2026-11-20',	'1',	283.00,	235.00,	'1',	0.2000,	NULL,	'2026-01-08',	'2026-01-08',	1,	6,	30.55,	'{"events": [{"id": 490, "policy_number": "P000566884", "transaction_type": "NBS", "start_date": "2025-11-20", "expiry_date": "2026-11-20", "transaction_date": null, "premium": 283.0, "commission_rate": 0.2, "actual_commission": 36.79, "statement_month": null, "line_of_business_id": 7, "insurance_company_id": 6}, {"id": 491, "policy_number": "P000566884", "transaction_type": "PCH", "start_date": "2026-01-08", "expiry_date": null, "transaction_date": null, "premium": -48.0, "commission_rate": 0.2, "actual_commission": -6.24, "statement_month": "2025-11-18", "line_of_business_id": 7, "insurance_company_id": 6}], "is_active": true, "latest_premium": 235.0}'),
(341,	'812628',	'501288700',	3,	'2026-01-20',	'2027-01-20',	'1',	4663.00,	4663.00,	'1',	0.2000,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	3,	606.19,	'{"events": [{"id": 492, "policy_number": "501288700", "transaction_type": "RWL", "start_date": "2026-01-20", "expiry_date": "2027-01-20", "transaction_date": "2026-01-20", "premium": 4663.0, "commission_rate": 0.2, "actual_commission": 606.19, "statement_month": "2026-01-18", "line_of_business_id": "3", "insurance_company_id": 3}], "is_active": true, "latest_premium": 4663.0}'),
(342,	'742394',	'A97346122PLA',	4,	'2026-01-18',	'2027-01-18',	'1',	4101.00,	4101.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	1,	333.21,	'{"events": [{"id": 493, "policy_number": "A97346122PLA", "transaction_type": "RWL", "start_date": "2026-01-18", "expiry_date": "2027-01-18", "transaction_date": "2026-01-18", "premium": 4101.0, "commission_rate": 0.125, "actual_commission": 333.20625, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 1}], "is_active": true, "latest_premium": 4101.0}'),
(343,	'431234',	'A96806758PLA',	4,	'2026-01-13',	'2027-01-13',	'1',	3197.00,	3197.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	1,	259.76,	'{"events": [{"id": 494, "policy_number": "A96806758PLA", "transaction_type": "RWL", "start_date": "2026-01-13", "expiry_date": "2027-01-13", "transaction_date": "2026-01-13", "premium": 3197.0, "commission_rate": 0.125, "actual_commission": 259.75625, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 1}], "is_active": true, "latest_premium": 3197.0}'),
(344,	'358827',	'501116854',	7,	'2026-01-25',	'2027-01-25',	'1',	623.00,	623.00,	'1',	0.2000,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	9,	80.99,	'{"events": [{"id": 495, "policy_number": "501116854", "transaction_type": "RWL", "start_date": "2026-01-25", "expiry_date": "2027-01-25", "transaction_date": "2026-01-25", "premium": 623.0, "commission_rate": 0.2, "actual_commission": 80.99, "statement_month": "2026-01-18", "line_of_business_id": 7, "insurance_company_id": 9}], "is_active": true, "latest_premium": 623.0}'),
(345,	'818135',	'44459960',	4,	'2026-01-13',	'2027-01-13',	'1',	4704.00,	4704.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	12,	382.20,	'{"events": [{"id": 496, "policy_number": "44459960", "transaction_type": "RWL", "start_date": "2026-01-13", "expiry_date": "2027-01-13", "transaction_date": "2026-01-13", "premium": 4704.0, "commission_rate": 0.125, "actual_commission": 382.2, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 12}], "is_active": true, "latest_premium": 4704.0}'),
(346,	'221429',	'V901661727',	3,	'2026-01-24',	'2027-01-24',	'1',	1438.00,	1438.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	4,	186.94,	'{"events": [{"id": 497, "policy_number": "V901661727", "transaction_type": "RWL", "start_date": "2026-01-24", "expiry_date": "2027-01-24", "transaction_date": "2026-01-24", "premium": 1438.0, "commission_rate": 0.2, "actual_commission": 186.94, "statement_month": "2026-01-01", "line_of_business_id": 3, "insurance_company_id": 4}], "is_active": true, "latest_premium": 1438.0}'),
(347,	'143308',	'502380424',	7,	'2026-01-18',	'2027-01-18',	'1',	2649.00,	2649.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	9,	344.37,	'{"events": [{"id": 498, "policy_number": "502380424", "transaction_type": "RWL", "start_date": "2026-01-18", "expiry_date": "2027-01-18", "transaction_date": "2026-01-18", "premium": 2649.0, "commission_rate": 0.2, "actual_commission": 344.37, "statement_month": "2026-01-01", "line_of_business_id": 7, "insurance_company_id": 9}], "is_active": true, "latest_premium": 2649.0}'),
(348,	'255682',	'500496225',	7,	'2026-01-10',	'2027-01-10',	'1',	544.00,	544.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	9,	70.72,	'{"events": [{"id": 499, "policy_number": "500496225", "transaction_type": "RWL", "start_date": "2026-01-10", "expiry_date": "2027-01-10", "transaction_date": "2026-01-10", "premium": 544.0, "commission_rate": 0.2, "actual_commission": 70.72, "statement_month": "2026-01-01", "line_of_business_id": 7, "insurance_company_id": 9}], "is_active": true, "latest_premium": 544.0}'),
(349,	'255682',	'500248063',	4,	'2026-01-10',	'2027-01-10',	'1',	5653.00,	5653.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	9,	459.31,	'{"events": [{"id": 500, "policy_number": "500248063", "transaction_type": "RWL", "start_date": "2026-01-10", "expiry_date": "2027-01-10", "transaction_date": "2026-01-10", "premium": 5653.0, "commission_rate": 0.125, "actual_commission": 459.30625, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 9}], "is_active": true, "latest_premium": 5653.0}'),
(322,	'556319',	'40110651',	3,	'2025-10-10',	'2026-10-10',	'1',	NULL,	1427.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	2,	9,	185.51,	'{}'),
(339,	'563068',	'040285558',	3,	'2025-10-21',	'2026-10-21',	'1',	NULL,	2904.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	377.52,	'{}'),
(321,	'504712',	'040365775',	3,	'2025-10-26',	'2026-10-26',	'1',	NULL,	2152.00,	'1',	0.2000,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	279.76,	'{}'),
(350,	'206779',	'501292533',	3,	'2026-01-18',	'2027-01-18',	'1',	8114.00,	8114.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	9,	1054.82,	'{"events": [{"id": 501, "policy_number": "501292533", "transaction_type": "RWL", "start_date": "2026-01-18", "expiry_date": "2027-01-18", "transaction_date": "2026-01-18", "premium": 8114.0, "commission_rate": 0.2, "actual_commission": 1054.82, "statement_month": "2026-01-01", "line_of_business_id": 3, "insurance_company_id": 9}], "is_active": true, "latest_premium": 8114.0}'),
(351,	'449521',	'7M7997775H',	7,	'2026-01-27',	'2027-01-27',	'1',	3101.00,	3101.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	3,	403.13,	'{"events": [{"id": 502, "policy_number": "7M7997775H", "transaction_type": "RWL", "start_date": "2026-01-27", "expiry_date": "2027-01-27", "transaction_date": "2026-01-27", "premium": 3101.0, "commission_rate": 0.2, "actual_commission": 403.13, "statement_month": "2026-01-01", "line_of_business_id": 7, "insurance_company_id": 3}], "is_active": true, "latest_premium": 3101.0}'),
(352,	'449521',	'7M7997775A',	4,	'2026-01-27',	'2027-01-27',	'1',	10547.00,	10547.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	3,	856.94,	'{"events": [{"id": 503, "policy_number": "7M7997775A", "transaction_type": "RWL", "start_date": "2026-01-27", "expiry_date": "2027-01-27", "transaction_date": "2026-01-27", "premium": 10547.0, "commission_rate": 0.125, "actual_commission": 856.94375, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 3}], "is_active": true, "latest_premium": 10547.0}'),
(353,	'472362',	'40291339',	3,	'2026-01-23',	'2027-01-23',	'1',	4739.00,	4739.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	9,	616.07,	'{"events": [{"id": 504, "policy_number": "40291339", "transaction_type": "RWL", "start_date": "2026-01-23", "expiry_date": "2027-01-23", "transaction_date": "2026-01-23", "premium": 4739.0, "commission_rate": 0.2, "actual_commission": 616.07, "statement_month": "2026-01-01", "line_of_business_id": 3, "insurance_company_id": 9}], "is_active": true, "latest_premium": 4739.0}'),
(354,	'174085',	'H50000111785',	7,	'2026-01-08',	'2027-01-08',	'1',	1537.00,	1537.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	4,	199.81,	'{"events": [{"id": 505, "policy_number": "H50000111785", "transaction_type": "RWL", "start_date": "2026-01-08", "expiry_date": "2027-01-08", "transaction_date": "2026-01-08", "premium": 1537.0, "commission_rate": 0.2, "actual_commission": 199.81, "statement_month": "2026-01-01", "line_of_business_id": 7, "insurance_company_id": 4}], "is_active": true, "latest_premium": 1537.0}'),
(355,	'699631',	'A000851406',	4,	'2026-01-17',	'2027-01-17',	'1',	3066.00,	3066.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	6,	249.11,	'{"events": [{"id": 506, "policy_number": "A000851406", "transaction_type": "RWL", "start_date": "2026-01-17", "expiry_date": "2027-01-17", "transaction_date": "2026-01-17", "premium": 3066.0, "commission_rate": 0.125, "actual_commission": 249.1125, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 6}], "is_active": true, "latest_premium": 3066.0}'),
(356,	'236984',	'A10996114PLA',	4,	'2026-01-11',	'2027-01-11',	'1',	4072.00,	4072.00,	'1',	0.1250,	NULL,	'2026-01-09',	'2026-01-09',	1,	1,	330.85,	'{"events": [{"id": 507, "policy_number": "A10996114PLA", "transaction_type": "RWL", "start_date": "2026-01-11", "expiry_date": "2027-01-11", "transaction_date": "2026-01-11", "premium": 4072.0, "commission_rate": 0.125, "actual_commission": 330.85, "statement_month": "2026-01-01", "line_of_business_id": 4, "insurance_company_id": 1}], "is_active": true, "latest_premium": 4072.0}'),
(357,	'236984',	'P96983551HAB',	7,	'2026-01-11',	'2027-01-11',	'1',	558.00,	558.00,	'1',	0.2000,	NULL,	'2026-01-09',	'2026-01-09',	1,	1,	72.54,	'{"events": [{"id": 508, "policy_number": "P96983551HAB", "transaction_type": "RWL", "start_date": "2026-01-11", "expiry_date": "2027-01-11", "transaction_date": "2026-01-11", "premium": 558.0, "commission_rate": 0.2, "actual_commission": 72.54, "statement_month": "2026-01-01", "line_of_business_id": 7, "insurance_company_id": 1}], "is_active": true, "latest_premium": 558.0}'),
(358,	'587462',	'501360923',	3,	'2026-01-02',	'2027-01-02',	'1',	3557.00,	3557.00,	'1',	0.2000,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	3,	462.41,	'{"events": [{"id": 509, "policy_number": "501360923", "transaction_type": "RWL", "start_date": "2026-01-02", "expiry_date": "2027-01-02", "transaction_date": "2026-01-02", "premium": 3557.0, "commission_rate": 0.2, "actual_commission": 462.41, "statement_month": "2026-01-18", "line_of_business_id": "3", "insurance_company_id": 3}], "is_active": true, "latest_premium": 3557.0}'),
(359,	'587462',	'704021176',	6,	'2026-01-02',	'2027-01-02',	'1',	2000.00,	2000.00,	'1',	0.1250,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	3,	162.50,	'{"events": [{"id": 510, "policy_number": "704021176", "transaction_type": "RWL", "start_date": "2026-01-02", "expiry_date": "2027-01-02", "transaction_date": "2026-01-02", "premium": 2000.0, "commission_rate": 0.125, "actual_commission": 162.5, "statement_month": "2026-01-18", "line_of_business_id": 6, "insurance_company_id": 3}], "is_active": true, "latest_premium": 2000.0}'),
(360,	'204125',	'X321051602',	4,	'2025-07-06',	'2026-01-06',	'1',	5507.00,	5507.00,	'1',	0.1250,	'2025-11-18',	'2026-01-09',	'2026-01-09',	1,	10,	447.44,	'{"events": [{"id": 511, "policy_number": "X321051602", "transaction_type": "RWL", "start_date": "2025-07-06", "expiry_date": "2026-01-06", "transaction_date": "2025-07-06", "premium": 5507.0, "commission_rate": 0.125, "actual_commission": 447.44375, "statement_month": "2025-11-18", "line_of_business_id": 4, "insurance_company_id": 10}], "is_active": true, "latest_premium": 5507.0}'),
(361,	'204125',	'X321051602',	4,	'2026-01-06',	'2026-07-06',	'1',	5373.00,	5373.00,	'1',	0.1250,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	10,	436.56,	'{"events": [{"id": 512, "policy_number": "X321051602", "transaction_type": "RWL", "start_date": "2026-01-06", "expiry_date": "2026-07-06", "transaction_date": "2026-01-06", "premium": 5373.0, "commission_rate": 0.125, "actual_commission": 436.55625, "statement_month": "2026-01-18", "line_of_business_id": 4, "insurance_company_id": 10}], "is_active": true, "latest_premium": 5373.0}'),
(362,	'113502',	'1574163H01',	7,	'2026-01-04',	'2027-01-04',	'1',	1359.00,	1359.00,	'1',	0.2000,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	2,	176.67,	'{"events": [{"id": 513, "policy_number": "1574163H01", "transaction_type": "RWL", "start_date": "2026-01-04", "expiry_date": "2027-01-04", "transaction_date": "2026-01-04", "premium": 1359.0, "commission_rate": 0.2, "actual_commission": 176.67, "statement_month": "2026-01-18", "line_of_business_id": 7, "insurance_company_id": 2}], "is_active": true, "latest_premium": 1359.0}'),
(363,	'160681',	'502358583',	4,	'2026-01-06',	'2027-01-06',	'1',	10786.00,	10786.00,	'1',	0.1250,	'2026-01-18',	'2026-01-09',	'2026-01-09',	1,	9,	876.36,	'{"events": [{"id": 514, "policy_number": "502358583", "transaction_type": "RWL", "start_date": "2026-01-06", "expiry_date": "2027-01-06", "transaction_date": "2026-01-06", "premium": 10786.0, "commission_rate": 0.125, "actual_commission": 876.3625, "statement_month": "2026-01-18", "line_of_business_id": 4, "insurance_company_id": 9}], "is_active": true, "latest_premium": 10786.0}'),
(364,	'422520',	'10039401',	1,	'2025-10-28',	'2026-10-28',	'1',	17500.00,	17500.00,	'1',	0.1500,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	13,	1706.25,	'{"events": [{"id": 515, "policy_number": "10039401", "transaction_type": "RWL", "start_date": "2025-10-28", "expiry_date": "2026-10-28", "transaction_date": "2025-11-11", "premium": 17500.0, "commission_rate": 0.15, "actual_commission": 1706.25, "statement_month": "2025-11-18", "line_of_business_id": 1, "insurance_company_id": 13}], "is_active": true, "latest_premium": 17500.0}'),
(365,	'957201',	'P97142548HAB',	7,	'2025-11-28',	'2026-11-28',	'0',	775.00,	775.00,	'1',	0.2000,	NULL,	'2026-01-11',	'2026-01-11',	1,	1,	100.75,	'{"events": [{"id": 516, "policy_number": "P97142548HAB", "transaction_type": "NBS", "start_date": "2025-11-28", "expiry_date": "2026-11-28", "transaction_date": "2025-11-18", "premium": 775.0, "commission_rate": 0.2, "actual_commission": 100.75, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 1}], "is_active": true, "latest_premium": 775.0}'),
(366,	'717394',	'10050016',	1,	'2025-10-31',	'2026-10-31',	'1',	21000.00,	21000.00,	'1',	0.1250,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	13,	1706.25,	'{"events": [{"id": 518, "policy_number": "10050016", "transaction_type": "RWL", "start_date": "2025-10-31", "expiry_date": "2026-10-31", "transaction_date": null, "premium": 21000.0, "commission_rate": 0.125, "actual_commission": 1706.25, "statement_month": "2025-11", "line_of_business_id": 1, "insurance_company_id": 13}], "is_active": true, "latest_premium": 21000.0}'),
(367,	'785885',	'A97470775PLA',	4,	'2025-11-01',	'2026-11-01',	'0',	3221.00,	3221.00,	'1',	0.1250,	NULL,	'2026-01-11',	'2026-01-11',	1,	1,	261.71,	'{"events": [{"id": 519, "policy_number": "A97470775PLA", "transaction_type": "NBS", "start_date": "2025-11-01", "expiry_date": "2026-11-01", "transaction_date": "2025-11-15", "premium": 3221.0, "commission_rate": 0.125, "actual_commission": 261.70625, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 1}], "is_active": true, "latest_premium": 3221.0}'),
(368,	'785885',	'P97470780HAB',	7,	'2025-11-01',	'2026-11-01',	'0',	444.00,	444.00,	'1',	0.2000,	NULL,	'2026-01-11',	'2026-01-11',	1,	1,	57.72,	'{"events": [{"id": 520, "policy_number": "P97470780HAB", "transaction_type": "NBS", "start_date": "2025-11-01", "expiry_date": "2026-11-01", "transaction_date": "2025-11-15", "premium": 444.0, "commission_rate": 0.2, "actual_commission": 57.72, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 1}], "is_active": true, "latest_premium": 444.0}'),
(369,	'771991',	'6741289265',	4,	'2025-10-20',	'2026-10-20',	'1',	1532.00,	1532.00,	'1',	0.1250,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	1,	124.47,	'{"events": [{"id": 521, "policy_number": "6741289265", "transaction_type": "RWL", "start_date": "2025-10-20", "expiry_date": "2026-10-20", "transaction_date": null, "premium": 1532.0, "commission_rate": 0.125, "actual_commission": 124.475, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 1}], "is_active": true, "latest_premium": 1532.0}'),
(370,	'797678',	'4M7934840H',	7,	'2025-11-09',	'2026-11-09',	'1',	2027.00,	2027.00,	'1',	0.2000,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	3,	263.51,	'{"events": [{"id": 522, "policy_number": "4M7934840H", "transaction_type": "RWL", "start_date": "2025-11-09", "expiry_date": "2026-11-09", "transaction_date": null, "premium": 2027.0, "commission_rate": 0.2, "actual_commission": 263.51, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 3}], "is_active": true, "latest_premium": 2027.0}'),
(371,	'260209',	'501066144',	7,	'2025-11-18',	'2026-11-18',	'1',	571.00,	571.00,	'1',	0.2000,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	9,	74.23,	'{"events": [{"id": 524, "policy_number": "501066144", "transaction_type": "RWL", "start_date": "2025-11-18", "expiry_date": "2026-11-18", "transaction_date": "2025-11-18", "premium": 571.0, "commission_rate": 0.2, "actual_commission": 74.23, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 9}], "is_active": true, "latest_premium": 571.0}'),
(372,	'989660',	'40115269',	3,	'2025-11-20',	'2026-11-20',	'1',	1996.00,	1996.00,	'1',	0.2000,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	9,	259.48,	'{"events": [{"id": 525, "policy_number": "40115269", "transaction_type": "RWL", "start_date": "2025-11-20", "expiry_date": "2026-11-20", "transaction_date": "2025-11-20", "premium": 1996.0, "commission_rate": 0.2, "actual_commission": 259.48, "statement_month": "2025-11", "line_of_business_id": "3", "insurance_company_id": 9}], "is_active": true, "latest_premium": 1996.0}'),
(373,	'335032',	'502799334',	4,	'2025-11-20',	'2026-11-20',	'0',	3607.00,	6124.00,	'1',	0.1250,	NULL,	'2026-01-11',	'2026-01-11',	1,	9,	497.58,	'{"events": [{"id": 527, "policy_number": "502799334", "transaction_type": "NBS", "start_date": "2025-11-20", "expiry_date": "2026-11-20", "transaction_date": "2025-11-20", "premium": 3607.0, "commission_rate": 0.125, "actual_commission": 293.07, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 9}, {"id": 528, "policy_number": "502799334", "transaction_type": "PCH", "start_date": "2025-11-20", "expiry_date": null, "transaction_date": "2025-11-20", "premium": 2517.0, "commission_rate": 0.125, "actual_commission": 204.50625, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 9}], "is_active": true, "latest_premium": 6124.0}'),
(374,	'797693',	'A13240197PLA',	4,	'2025-11-20',	'2026-11-20',	'1',	1625.00,	1625.00,	'1',	0.1250,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	1,	132.03,	'{"events": [{"id": 530, "policy_number": "A13240197PLA", "transaction_type": "RWL", "start_date": "2025-11-20", "expiry_date": "2026-11-20", "transaction_date": "2025-11-20", "premium": 1625.0, "commission_rate": 0.125, "actual_commission": 132.03125, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 1}], "is_active": true, "latest_premium": 1625.0}'),
(375,	'328930',	'A001136028',	4,	'2025-11-15',	'2026-11-15',	'1',	2511.00,	2511.00,	'1',	0.1250,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	6,	204.02,	'{"events": [{"id": 531, "policy_number": "A001136028", "transaction_type": "RWL", "start_date": "2025-11-15", "expiry_date": "2026-11-15", "transaction_date": "2026-11-15", "premium": 2511.0, "commission_rate": 0.125, "actual_commission": 204.01875, "statement_month": "2025-11", "line_of_business_id": 4, "insurance_company_id": 6}], "is_active": true, "latest_premium": 2511.0}'),
(376,	'328930',	'P000645157',	7,	'2025-11-15',	'2026-11-15',	'1',	1368.00,	1368.00,	'1',	0.2000,	'2025-11-18',	'2026-01-11',	'2026-01-11',	1,	6,	177.84,	'{"events": [{"id": 532, "policy_number": "P000645157", "transaction_type": "RWL", "start_date": "2025-11-15", "expiry_date": "2026-11-15", "transaction_date": "2025-11-15", "premium": 1368.0, "commission_rate": 0.2, "actual_commission": 177.84, "statement_month": "2025-11", "line_of_business_id": 7, "insurance_company_id": 6}], "is_active": true, "latest_premium": 1368.0}'),
(377,	'834202',	'82182953',	3,	'2025-09-08',	'2026-09-08',	'0',	8542.00,	8542.00,	'1',	0.2000,	NULL,	'2026-01-11',	'2026-01-11',	1,	1,	1110.46,	'{"events": [{"id": 533, "policy_number": "82182953", "transaction_type": "NBS", "start_date": "2025-09-08", "expiry_date": "2026-09-08", "transaction_date": "2025-11-18", "premium": 8542.0, "commission_rate": 0.2, "actual_commission": 1110.46, "statement_month": "2025-11", "line_of_business_id": 3, "insurance_company_id": 1}], "is_active": true, "latest_premium": 8542.0}'),
(280,	'436718',	'10043822',	2,	'2025-07-13',	'2026-07-13',	'1',	NULL,	10247.00,	'1',	0.1500,	NULL,	'2025-12-21',	'2026-01-12',	0,	13,	999.08,	'{"events": [{"id": 422, "policy_number": "10043822", "transaction_type": "RWL", "start_date": "2025-07-13", "expiry_date": "2026-07-13", "transaction_date": null, "premium": 10247.0, "commission_rate": 0.15, "actual_commission": 999.08, "statement_month": "2025-08", "line_of_business_id": null, "insurance_company_id": null}], "is_active": true, "latest_premium": 10247.0}'),
(6,	'916887',	'40287869',	3,	'2024-11-22',	'2025-11-22',	'1',	NULL,	5129.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	666.77,	'{}'),
(28,	'868180',	'4530804',	3,	'2024-11-27',	'2025-11-27',	'1',	NULL,	905.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	9,	117.65,	'{}'),
(43,	'935559',	'501227JXG',	3,	'2024-11-05',	'2025-11-05',	'1',	NULL,	48110.00,	'0',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	3,	6254.30,	'{}'),
(60,	'238110',	'X400066906',	4,	'2025-01-17',	'2026-01-17',	'1',	NULL,	4528.00,	'0',	0.1250,	NULL,	'2025-12-21',	'2026-01-14',	0,	10,	367.90,	'{}'),
(83,	'206779',	'501292533',	3,	'2025-01-18',	'2026-01-18',	'1',	NULL,	7558.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	3,	982.54,	'{}'),
(192,	'123778',	'501282049',	3,	'2025-04-30',	'2026-04-30',	'1',	NULL,	6258.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	3,	813.54,	'{}'),
(165,	'101061',	'P39922003PWP',	7,	'2025-07-21',	'2026-07-21',	'1',	NULL,	413.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	1,	53.69,	'{}'),
(171,	'183271',	'501344914',	3,	'2025-03-03',	'2026-03-03',	'1',	NULL,	16222.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	3,	2108.86,	'{}'),
(281,	'547678',	'00409789CL01',	3,	'2025-08-01',	'2026-08-01',	'0',	NULL,	10872.00,	'1',	NULL,	NULL,	'2025-12-21',	'2026-01-14',	0,	17,	1410.93,	'{"events": [{"id": 423, "policy_number": "00409789CL01", "transaction_type": "NBS", "start_date": "2025-08-01", "expiry_date": "2026-08-01", "transaction_date": null, "premium": 10797.0, "commission_rate": 0.2, "actual_commission": 1403.61, "statement_month": "2025-08", "line_of_business_id": null, "insurance_company_id": null}, {"id": 535, "policy_number": "00409789CL01", "transaction_type": "PCH", "start_date": "2025-08-01", "expiry_date": null, "transaction_date": null, "premium": 25.0, "commission_rate": 0.15, "actual_commission": 2.44, "statement_month": "2026-02", "line_of_business_id": null, "insurance_company_id": 17}, {"id": 536, "policy_number": "00409789CL01", "transaction_type": "PCH", "start_date": "2025-08-01", "expiry_date": null, "transaction_date": null, "premium": 50.0, "commission_rate": 0.15, "actual_commission": 4.875, "statement_month": "2026-01", "line_of_business_id": null, "insurance_company_id": 17}], "is_active": true, "latest_premium": 10872.0}');

DROP TABLE IF EXISTS "policy_event";
DROP SEQUENCE IF EXISTS policy_event_id_seq;
CREATE SEQUENCE policy_event_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."policy_event" (
    "id" integer DEFAULT nextval('policy_event_id_seq') NOT NULL,
    "policy_id" integer NOT NULL,
    "client_customer_code" character varying(6),
    "policy_number" character varying(64),
    "transaction_type" character varying(32),
    "start_date" date,
    "expiry_date" date,
    "transaction_date" date,
    "line_of_business_id" integer,
    "insurance_company_id" integer,
    "premium" numeric(12,2),
    "commission_rate" numeric(5,4),
    "actual_commission" numeric(12,2),
    "statement_month" character varying(7),
    "created_at" date,
    "updated_at" date,
    "deleted_at" date,
    CONSTRAINT "policy_event_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_policy_event_statement_month ON public.policy_event USING btree (statement_month);

CREATE INDEX ix_policy_event_client_customer_code ON public.policy_event USING btree (client_customer_code);

CREATE INDEX ix_policy_event_policy_id ON public.policy_event USING btree (policy_id);

CREATE INDEX ix_policy_event_policy_number ON public.policy_event USING btree (policy_number);

INSERT INTO "policy_event" ("id", "policy_id", "client_customer_code", "policy_number", "transaction_type", "start_date", "expiry_date", "transaction_date", "line_of_business_id", "insurance_company_id", "premium", "commission_rate", "actual_commission", "statement_month", "created_at", "updated_at", "deleted_at") VALUES
(1,	1,	'500364',	'501482593',	'RWL',	'2024-11-11',	'2025-11-11',	NULL,	NULL,	NULL,	14319.00,	0.1250,	1163.42,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(2,	1,	'500364',	'501482593',	'PCH',	'2024-11-11',	'2025-11-11',	NULL,	NULL,	NULL,	-4206.85,	0.1250,	-341.81,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(3,	1,	'500364',	'501482593',	'PCH',	'2024-11-11',	'2025-11-11',	NULL,	NULL,	NULL,	-1875.11,	0.1250,	-152.35,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(4,	1,	'500364',	'501482593',	'PCH',	'2024-11-11',	'2025-11-11',	NULL,	NULL,	NULL,	-1005.93,	0.1250,	-81.73,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(5,	1,	'500364',	'501482593',	'XLC',	'2024-11-11',	'2025-11-11',	NULL,	NULL,	NULL,	-1025.07,	0.1250,	-83.29,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(6,	2,	'500364',	'81960253',	'RWL',	'2025-04-13',	'2026-04-13',	NULL,	NULL,	NULL,	4979.00,	0.2000,	647.27,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(7,	3,	'422520',	'10039401',	'RWL',	'2024-10-28',	'2025-10-28',	NULL,	NULL,	NULL,	25250.00,	0.1250,	2051.56,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(8,	4,	'431234',	'A96806758PLA',	'PCH',	'2024-01-13',	'2025-01-12',	NULL,	NULL,	NULL,	346.00,	0.1250,	28.11,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(9,	4,	'431234',	'A96806758PLA',	'RWL',	'2025-01-13',	'2026-01-13',	NULL,	NULL,	NULL,	4279.00,	0.1250,	347.67,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(10,	4,	'431234',	'A96806758PLA',	'PCH',	'2025-01-13',	'2026-01-13',	NULL,	NULL,	NULL,	-1492.00,	0.1250,	-121.22,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(11,	5,	'916887',	'040287869',	'XLC',	'2024-11-22',	'2025-11-22',	NULL,	NULL,	NULL,	-2308.00,	0.2000,	-300.04,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(12,	6,	'916887',	'40287869',	'RWL',	'2024-11-22',	'2025-11-22',	NULL,	NULL,	NULL,	5129.00,	0.2000,	666.77,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(14,	8,	'957201',	'A97063833PLA',	'RWL',	'2025-04-21',	'2026-04-21',	NULL,	NULL,	NULL,	3516.00,	0.1250,	285.68,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(15,	8,	'957201',	'A97063833PLA',	'PCH',	'2025-04-21',	'2026-04-21',	NULL,	NULL,	NULL,	342.00,	0.1250,	27.79,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(16,	8,	'957201',	'A97063833PLA',	'PCH',	'2025-04-21',	'2026-04-21',	NULL,	NULL,	NULL,	376.00,	0.1250,	30.55,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(17,	9,	'152548',	'KR76DS644A',	'PCH',	'2024-02-28',	'2025-02-27',	NULL,	NULL,	NULL,	-368.00,	0.1250,	-29.90,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(18,	9,	'152548',	'KR76DS644A',	'RWL',	'2025-02-28',	'2026-02-28',	NULL,	NULL,	NULL,	2308.00,	0.1250,	187.53,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(19,	10,	'862711',	'X321553730',	'PCH',	'2024-03-24',	'2025-03-24',	NULL,	NULL,	NULL,	170.00,	0.1250,	13.81,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(20,	10,	'862711',	'X321553730',	'RWL',	'2025-03-24',	'2026-03-24',	NULL,	NULL,	NULL,	3905.00,	0.1250,	317.28,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(21,	11,	'783599',	'V901146729',	'RWL',	'2024-10-01',	'2025-10-01',	NULL,	NULL,	NULL,	-1652.00,	0.2000,	-214.76,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(22,	12,	'729390',	'500261182',	'PCH',	'2024-02-01',	'2025-01-31',	NULL,	NULL,	NULL,	647.34,	0.1250,	52.60,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(23,	12,	'729390',	'500261182',	'RWL',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	6416.00,	0.1250,	521.30,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(24,	12,	'729390',	'500261182',	'PCH',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	2060.26,	0.1250,	167.40,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(25,	12,	'729390',	'500261182',	'PCH',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	-418.38,	0.1250,	-33.99,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(26,	13,	'797678',	'4M7934840H',	'RWL',	'2024-11-09',	'2025-11-09',	NULL,	NULL,	NULL,	1811.00,	0.2000,	235.43,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(27,	14,	'777465',	'500534723',	'PCH',	'2024-03-02',	'2025-03-02',	NULL,	NULL,	NULL,	-190.83,	0.1250,	-15.50,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(28,	14,	'777465',	'500534723',	'PCH',	'2024-03-02',	'2025-03-02',	NULL,	NULL,	NULL,	-592.63,	0.1250,	-48.15,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(29,	14,	'777465',	'500534723',	'RWL',	'2025-03-02',	'2026-03-02',	NULL,	NULL,	NULL,	30179.00,	0.1250,	2452.04,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(30,	14,	'777465',	'500534723',	'PCH',	'2025-03-02',	'2026-03-02',	NULL,	NULL,	NULL,	-491.99,	0.1250,	-39.97,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(31,	14,	'777465',	'500534723',	'PCH',	'2025-03-02',	'2026-03-02',	NULL,	NULL,	NULL,	2384.68,	0.1250,	193.76,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(32,	14,	'777465',	'500534723',	'PCH',	'2025-03-02',	'2026-03-02',	NULL,	NULL,	NULL,	5495.70,	0.1250,	446.53,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(33,	15,	'777465',	'X400119855',	'NBS',	'2025-04-11',	'2026-04-11',	NULL,	NULL,	NULL,	7010.00,	0.1250,	569.56,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(34,	16,	'777465',	'10019002',	'RWL',	'2025-09-12',	'2026-09-12',	NULL,	NULL,	NULL,	18300.00,	0.1500,	1784.25,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(35,	17,	'777465',	'10039913',	'RWL',	'2025-09-19',	'2026-09-19',	NULL,	NULL,	NULL,	13000.00,	0.1500,	1267.50,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(36,	18,	'329611',	'501089506',	'PCH',	'2023-12-17',	'2024-12-16',	NULL,	NULL,	NULL,	-144.87,	0.1250,	-11.77,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(37,	19,	'329611',	'501089509',	'PCH',	'2023-12-17',	'2024-12-16',	NULL,	NULL,	NULL,	14.30,	0.1250,	1.16,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(38,	18,	'329611',	'501089506',	'RWL',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	3590.00,	0.1250,	291.69,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(39,	18,	'329611',	'501089506',	'PCH',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	-1194.00,	0.1250,	-97.01,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(40,	18,	'329611',	'501089506',	'PCH',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	-97.65,	0.1250,	-7.93,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(41,	20,	'329611',	'501089404',	'RWL',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	2946.00,	0.2000,	382.98,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(42,	19,	'329611',	'501089509',	'RWL',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	2048.00,	0.1250,	166.40,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(43,	19,	'329611',	'501089509',	'PCH',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	87.00,	0.1250,	7.07,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(44,	19,	'329611',	'501089509',	'PCH',	'2024-12-17',	'2025-12-17',	NULL,	NULL,	NULL,	16.92,	0.1250,	1.37,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(45,	21,	'412413',	'A96451229PLA',	'PCH',	'2024-09-08',	'2025-09-08',	NULL,	NULL,	NULL,	-244.00,	0.1250,	-19.82,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(46,	22,	'412413',	'P96654166HAB',	'RWL',	'2025-09-08',	'2026-09-08',	NULL,	NULL,	NULL,	795.00,	0.2000,	103.35,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(47,	21,	'412413',	'A96451229PLA',	'RWL',	'2025-09-08',	'2026-09-08',	NULL,	NULL,	NULL,	1249.00,	0.1250,	101.48,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(48,	23,	'260209',	'501066144',	'RWL',	'2024-11-18',	'2025-11-18',	NULL,	NULL,	NULL,	519.00,	0.2000,	67.47,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(49,	24,	'894487',	'KV66PG673H',	'RWL',	'2025-08-30',	'2026-08-30',	NULL,	NULL,	NULL,	4003.00,	0.2000,	520.39,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(50,	24,	'894487',	'KV66PG673H',	'PCH',	'2025-08-30',	'2026-08-30',	NULL,	NULL,	NULL,	-3761.00,	0.2000,	-488.93,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(51,	24,	'894487',	'KV66PG673H',	'RII',	'2025-08-30',	'2026-08-30',	NULL,	NULL,	NULL,	3761.00,	0.2000,	488.93,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(52,	24,	'894487',	'KV66PG673H',	'XLC',	'2025-08-30',	'2026-08-30',	NULL,	NULL,	NULL,	-7764.00,	0.2000,	-1009.32,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(53,	24,	'894487',	'KV66PG673H',	'PCH',	'2024-08-30',	'2025-08-30',	NULL,	NULL,	NULL,	2642.00,	0.2000,	343.46,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(54,	24,	'894487',	'KV66PG673H',	'PCH',	'2024-08-30',	'2025-08-30',	NULL,	NULL,	NULL,	537.00,	0.2000,	69.81,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(55,	25,	'894487',	'A97331388PLA',	'NBS',	'2024-12-11',	'2025-12-11',	NULL,	NULL,	NULL,	6929.00,	0.1250,	562.98,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(56,	25,	'894487',	'A97331388PLA',	'PCH',	'2024-12-11',	'2025-12-11',	NULL,	NULL,	NULL,	114.00,	0.1250,	9.26,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(57,	25,	'894487',	'A97331388PLA',	'PCH',	'2024-12-11',	'2025-12-11',	NULL,	NULL,	NULL,	-1276.00,	0.1250,	-103.67,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(58,	25,	'894487',	'A97331388PLA',	'PCH',	'2024-12-11',	'2025-12-11',	NULL,	NULL,	NULL,	-52.00,	0.1250,	-4.22,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(59,	25,	'894487',	'A97331388PLA',	'PCH',	'2024-12-11',	'2025-12-11',	NULL,	NULL,	NULL,	27.00,	0.1250,	2.19,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(60,	26,	'894487',	'502677528',	'NBS',	'2025-09-05',	'2026-09-05',	NULL,	NULL,	NULL,	7273.00,	0.2000,	945.49,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(61,	27,	'989660',	'40115269',	'RWL',	'2024-11-20',	'2025-11-20',	NULL,	NULL,	NULL,	1765.00,	0.2000,	229.45,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(62,	28,	'868180',	'4530804',	'RWL',	'2024-11-27',	'2025-11-27',	NULL,	NULL,	NULL,	4115.00,	0.2000,	534.95,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(63,	28,	'868180',	'4530804',	'XLC',	'2024-11-27',	'2025-11-27',	NULL,	NULL,	NULL,	-3210.00,	0.2000,	-417.30,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(64,	29,	'158317',	'258610668',	'XLC',	'2024-07-12',	'2025-07-12',	NULL,	NULL,	NULL,	-1169.00,	0.1250,	-94.98,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(65,	30,	'158317',	'P000566884',	'RWL',	'2024-11-20',	'2025-11-20',	NULL,	NULL,	NULL,	283.00,	0.2000,	36.79,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(66,	31,	'158317',	'A001029627',	'RWL',	'2025-03-20',	'2026-03-20',	NULL,	NULL,	NULL,	1899.00,	0.1250,	154.29,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(67,	32,	'298562',	'20505940',	'RWL',	'2024-11-07',	'2025-11-07',	NULL,	NULL,	NULL,	2520.00,	0.1250,	204.75,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(68,	33,	'399567',	'40080894',	'RWL',	'2024-11-14',	'2025-11-14',	NULL,	NULL,	NULL,	1306.00,	0.2000,	169.78,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(69,	34,	'181926',	'KD53UP775A',	'RWL',	'2024-11-20',	'2025-11-20',	NULL,	NULL,	NULL,	1950.00,	0.1250,	158.44,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(70,	34,	'181926',	'KD53UP775A',	'PCH',	'2024-11-20',	'2025-11-20',	NULL,	NULL,	NULL,	-494.00,	0.1250,	-40.14,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(71,	34,	'181926',	'KD53UP775A',	'XLC',	'2024-11-20',	'2025-11-20',	NULL,	NULL,	NULL,	-1207.00,	0.1250,	-98.07,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(72,	35,	'181926',	'P39716615PWP',	'RWL',	'2025-05-31',	'2026-05-31',	NULL,	NULL,	NULL,	1039.00,	0.2000,	135.07,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(73,	36,	'316834',	'X321402425',	'XLC',	'2024-01-31',	'2025-01-30',	NULL,	NULL,	NULL,	-627.00,	0.1250,	-50.94,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(74,	37,	'232111',	'Y790104183',	'RWL',	'2024-11-27',	'2025-11-27',	NULL,	NULL,	NULL,	1467.00,	0.1250,	119.19,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(75,	37,	'232111',	'Y790104183',	'XLC',	'2024-11-27',	'2025-11-27',	NULL,	NULL,	NULL,	-587.00,	0.1250,	-47.69,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(76,	37,	'232111',	'Y790104183',	'REI',	'2024-11-27',	'2025-11-27',	NULL,	NULL,	NULL,	587.00,	0.1250,	47.69,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(77,	38,	'717394',	'GC5401053196',	'XLC',	'2024-05-31',	'2025-05-31',	NULL,	NULL,	NULL,	-2146.00,	0.2000,	-278.98,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(78,	39,	'717394',	'10050016',	'NBS',	'2024-10-31',	'2025-10-31',	NULL,	NULL,	NULL,	25500.00,	0.1250,	2071.88,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(79,	40,	'717394',	'711596275',	'PCH',	'2024-02-20',	'2025-02-19',	NULL,	NULL,	NULL,	-676.00,	0.1250,	-54.92,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(80,	40,	'717394',	'711596275',	'RWL',	'2025-02-20',	'2026-02-20',	NULL,	NULL,	NULL,	10746.00,	0.1250,	873.11,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(81,	40,	'717394',	'711596275',	'RII',	'2025-02-20',	'2026-02-20',	NULL,	NULL,	NULL,	-6239.00,	0.1250,	-506.92,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(82,	40,	'717394',	'711596275',	'RII',	'2025-02-20',	'2026-02-20',	NULL,	NULL,	NULL,	3436.00,	0.1250,	279.18,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(83,	40,	'717394',	'711596275',	'PCH',	'2025-02-20',	'2026-02-20',	NULL,	NULL,	NULL,	3390.00,	0.1250,	275.44,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(84,	41,	'937141',	'A97135527PLA',	'RWL',	'2024-11-08',	'2025-11-08',	NULL,	NULL,	NULL,	1697.00,	0.1250,	137.88,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(85,	41,	'937141',	'A97135527PLA',	'XLC',	'2024-11-08',	'2025-11-08',	NULL,	NULL,	NULL,	-1697.00,	0.1250,	-137.88,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(86,	42,	'624040',	'1923540H01',	'RWL',	'2024-11-15',	'2025-11-15',	NULL,	NULL,	NULL,	879.00,	0.2000,	114.27,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(87,	42,	'624040',	'1923540H01',	'XLC',	'2024-11-15',	'2025-11-15',	NULL,	NULL,	NULL,	-879.00,	0.2000,	-114.27,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(88,	43,	'935559',	'501227JXG',	'RWL',	'2024-11-05',	'2025-11-05',	NULL,	NULL,	NULL,	48110.00,	0.2000,	6254.30,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(89,	44,	'797693',	'A13240197PLA',	'RWL',	'2024-11-20',	'2025-11-20',	NULL,	NULL,	NULL,	1675.00,	0.1250,	136.09,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(90,	45,	'616721',	'5012284C6',	'RWL',	'2024-11-06',	'2025-11-06',	NULL,	NULL,	NULL,	4382.00,	0.2000,	569.66,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(91,	45,	'616721',	'5012284C6',	'XLC',	'2024-11-06',	'2025-11-06',	NULL,	NULL,	NULL,	-4382.00,	0.2000,	-569.66,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(92,	46,	'616721',	'751302450',	'RWL',	'2024-11-06',	'2025-11-06',	NULL,	NULL,	NULL,	2228.00,	0.1250,	181.03,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(93,	46,	'616721',	'751302450',	'XLC',	'2024-11-06',	'2025-11-06',	NULL,	NULL,	NULL,	-2228.00,	0.1250,	-181.03,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(94,	47,	'277213',	'P000622668',	'PCH',	'2024-07-30',	'2025-07-30',	NULL,	NULL,	NULL,	177.00,	0.2000,	23.01,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(95,	48,	'260136',	'P44276721WRP',	'XLC',	'2024-10-17',	'2025-10-17',	NULL,	NULL,	NULL,	-171.00,	0.2000,	-22.23,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(96,	49,	'260136',	'A97117977PLA',	'PCH',	'2024-10-18',	'2025-10-18',	NULL,	NULL,	NULL,	216.00,	0.1250,	17.55,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(97,	49,	'260136',	'A97117977PLA',	'PCH',	'2024-10-18',	'2025-10-18',	NULL,	NULL,	NULL,	-644.00,	0.1250,	-52.33,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(98,	49,	'260136',	'A97117977PLA',	'RWL',	'2025-10-18',	'2026-10-18',	NULL,	NULL,	NULL,	3499.00,	0.1250,	284.29,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(99,	50,	'328930',	'7M7928555H',	'XLC',	'2024-04-20',	'2025-04-20',	NULL,	NULL,	NULL,	-899.00,	0.2000,	-116.87,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(100,	51,	'328930',	'258598562',	'XLC',	'2024-05-16',	'2025-05-16',	NULL,	NULL,	NULL,	-2140.00,	0.1250,	-173.88,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(101,	52,	'328930',	'A001136028',	'NBS',	'2024-11-15',	'2025-11-15',	NULL,	NULL,	NULL,	2963.00,	0.1250,	240.74,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(102,	53,	'328930',	'P000645157',	'NBS',	'2024-11-15',	'2025-11-15',	NULL,	NULL,	NULL,	1202.00,	0.2000,	156.26,	'2024-11',	'2026-01-02',	'2026-01-08',	NULL),
(103,	54,	'619885',	'501100024',	'RWL',	'2024-12-21',	'2025-12-21',	NULL,	NULL,	NULL,	5526.00,	0.1250,	448.99,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(104,	55,	'505584',	'A000870564',	'PCH',	'2024-03-07',	'2025-03-07',	NULL,	NULL,	NULL,	64.00,	0.1250,	5.20,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(105,	56,	'505584',	'A39852575',	'RWL',	'2025-06-04',	'2026-06-04',	NULL,	NULL,	NULL,	381.00,	0.1250,	30.96,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(106,	57,	'107070',	'COC0008608-00',	'NBS',	'2024-12-23',	'2025-12-23',	NULL,	NULL,	NULL,	3527.00,	0.1500,	343.88,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(107,	57,	'107070',	'COC0008608-00',	'NBS',	'2024-12-23',	'2025-12-23',	NULL,	NULL,	NULL,	-3527.00,	0.1500,	-343.88,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(108,	58,	'107070',	'COC0008608',	'RWL',	'2025-05-23',	'2026-05-23',	NULL,	NULL,	NULL,	531.00,	0.1500,	51.77,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(109,	58,	'107070',	'COC0008608',	'RWL',	'2025-06-23',	'2026-06-23',	NULL,	NULL,	NULL,	987.00,	0.1500,	96.23,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(110,	58,	'107070',	'COC0008608',	'RWL',	'2025-08-23',	'2026-08-23',	NULL,	NULL,	NULL,	506.00,	0.1500,	49.34,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(111,	59,	'107070',	'P97461930HAB',	'NBS',	'2025-09-23',	'2026-09-23',	NULL,	NULL,	NULL,	1266.00,	0.2000,	164.58,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(112,	60,	'238110',	'X400066906',	'RWL',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	9552.00,	0.1250,	776.10,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(113,	60,	'238110',	'X400066906',	'XLC',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	-6463.00,	0.1250,	-525.12,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(114,	60,	'238110',	'X400066906',	'REI',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	6463.00,	0.1250,	525.12,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(115,	60,	'238110',	'X400066906',	'XLC',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	-5024.00,	0.1250,	-408.20,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(116,	61,	'238110',	'RRB0002886',	'RWL',	'2024-12-20',	'2025-12-20',	NULL,	NULL,	NULL,	1593.00,	0.1500,	155.32,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(117,	62,	'586138',	'30006661',	'RWL',	'2024-12-12',	'2025-12-12',	NULL,	NULL,	NULL,	1144.00,	0.2000,	148.72,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(118,	63,	'586138',	'A39630805',	'RWL',	'2024-09-04',	'2025-09-04',	NULL,	NULL,	NULL,	351.00,	0.1250,	28.52,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(119,	63,	'586138',	'A39630805',	'RWL',	'2025-09-04',	'2026-09-04',	NULL,	NULL,	NULL,	358.00,	0.1250,	29.09,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(120,	64,	'629895',	'40370791',	'NBS',	'2024-12-07',	'2025-12-07',	NULL,	NULL,	NULL,	4005.00,	0.2000,	520.65,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(121,	65,	'300256',	'500215446',	'RWL',	'2024-12-19',	'2025-12-19',	NULL,	NULL,	NULL,	6069.00,	0.1250,	493.11,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(122,	66,	'425641',	'A000846850',	'PCH',	'2024-02-01',	'2025-01-31',	NULL,	NULL,	NULL,	158.00,	0.1250,	12.84,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(123,	66,	'425641',	'A000846850',	'PCH',	'2024-02-01',	'2025-01-31',	NULL,	NULL,	NULL,	-41.00,	0.1250,	-3.33,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(124,	67,	'899356',	'P96166388HAB',	'RWL',	'2024-12-14',	'2025-12-14',	NULL,	NULL,	NULL,	1645.00,	0.2000,	213.85,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(125,	68,	'899356',	'A96165233PLA',	'RWL',	'2024-12-14',	'2025-12-14',	NULL,	NULL,	NULL,	2387.00,	0.1250,	193.94,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(126,	68,	'899356',	'A96165233PLA',	'PCH',	'2024-12-14',	'2025-12-14',	NULL,	NULL,	NULL,	397.00,	0.1250,	32.26,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(127,	69,	'353619',	'A96565221PLA',	'RWL',	'2024-12-05',	'2025-12-05',	NULL,	NULL,	NULL,	2254.00,	0.1250,	183.14,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(128,	70,	'139401',	'Y790646068',	'PCH',	'2024-07-08',	'2025-07-08',	NULL,	NULL,	NULL,	-611.00,	0.1250,	-49.64,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(129,	70,	'139401',	'Y790646068',	'XLC',	'2024-07-08',	'2025-07-08',	NULL,	NULL,	NULL,	-697.00,	0.1250,	-56.63,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(130,	71,	'139401',	'H50000140055',	'RWL',	'2025-02-28',	'2026-02-28',	NULL,	NULL,	NULL,	1403.00,	0.2000,	182.39,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(131,	71,	'139401',	'H50000140055',	'XLC',	'2025-02-28',	'2026-02-28',	NULL,	NULL,	NULL,	-1263.00,	0.2000,	-164.19,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(132,	72,	'487994',	'1181935A01',	'RWL',	'2024-12-14',	'2025-12-14',	NULL,	NULL,	NULL,	3018.00,	0.1250,	245.21,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(133,	73,	'833090',	'GA0805258165',	'XLC',	'2025-05-07',	'2026-05-07',	NULL,	NULL,	NULL,	-150.00,	0.1250,	-12.19,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(134,	74,	'833090',	'40204470',	'RWL',	'2024-12-11',	'2025-12-11',	NULL,	NULL,	NULL,	1376.00,	0.2000,	178.88,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(135,	75,	'769243',	'A000914967',	'PCH',	'2024-06-06',	'2025-06-06',	NULL,	NULL,	NULL,	224.00,	0.1250,	18.20,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(136,	75,	'769243',	'A000914967',	'RWL',	'2025-06-06',	'2026-06-06',	NULL,	NULL,	NULL,	2632.00,	0.1250,	213.85,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(137,	76,	'769243',	'P000529617',	'RWL',	'2025-06-19',	'2026-06-19',	NULL,	NULL,	NULL,	1032.00,	0.2000,	134.16,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(138,	77,	'468776',	'500205830',	'RWL',	'2024-12-03',	'2025-12-03',	NULL,	NULL,	NULL,	1757.00,	0.2000,	228.41,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(139,	78,	'468776',	'20513115',	'RWL',	'2024-12-03',	'2025-12-03',	NULL,	NULL,	NULL,	5304.00,	0.1250,	430.95,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(140,	78,	'468776',	'20513115',	'PCH',	'2024-12-03',	'2025-12-03',	NULL,	NULL,	NULL,	236.97,	0.1250,	19.25,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(141,	79,	'617492',	'500236663',	'RWL',	'2024-12-22',	'2025-12-22',	NULL,	NULL,	NULL,	6677.00,	0.1250,	542.51,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(142,	80,	'617492',	'040267135',	'RWL',	'2025-03-24',	'2026-03-24',	NULL,	NULL,	NULL,	1952.00,	0.2000,	253.76,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(143,	81,	'617492',	'4M7927425H',	'RWL',	'2025-06-03',	'2026-06-03',	NULL,	NULL,	NULL,	3087.00,	0.2000,	401.31,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(144,	82,	'206779',	'500215391',	'RWL',	'2024-12-03',	'2025-12-03',	NULL,	NULL,	NULL,	3350.00,	0.1250,	272.19,	'2024-12',	'2026-01-02',	'2026-01-08',	NULL),
(145,	82,	'206779',	'500215391',	'PCH',	'2024-12-03',	'2025-12-03',	NULL,	NULL,	NULL,	1011.14,	0.1250,	82.16,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(146,	82,	'206779',	'500215391',	'PCH',	'2024-12-03',	'2025-12-03',	NULL,	NULL,	NULL,	-974.83,	0.1250,	-79.20,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(147,	83,	'206779',	'501292533',	'RWL',	'2025-01-18',	'2026-01-18',	NULL,	NULL,	NULL,	7558.00,	0.2000,	982.54,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(148,	84,	'812628',	'501288700',	'RWL',	'2025-01-20',	'2026-01-20',	NULL,	NULL,	NULL,	4621.00,	0.2000,	600.73,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(149,	85,	'587462',	'501360923',	'RWL',	'2025-01-02',	'2026-01-02',	NULL,	NULL,	NULL,	3292.00,	0.2000,	427.96,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(150,	86,	'587462',	'704021176',	'RWL',	'2025-01-02',	'2026-01-02',	NULL,	NULL,	NULL,	1923.00,	0.1250,	156.24,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(151,	87,	'204125',	'X321051602',	'RWL',	'2025-01-06',	'2026-01-06',	NULL,	NULL,	NULL,	2703.00,	0.1250,	219.62,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(152,	88,	'742394',	'A97346122PLA',	'NBS',	'2025-01-18',	'2026-01-18',	NULL,	NULL,	NULL,	3711.00,	0.1250,	301.52,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(153,	89,	'221429',	'V901661727',	'RWL',	'2025-01-24',	'2026-01-24',	NULL,	NULL,	NULL,	1438.00,	0.2000,	186.94,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(154,	90,	'938609',	'1592397H01',	'RWL',	'2025-01-18',	'2026-01-18',	NULL,	NULL,	NULL,	4057.00,	0.2000,	527.41,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(155,	90,	'938609',	'1592397H01',	'XLC',	'2025-01-18',	'2026-01-18',	NULL,	NULL,	NULL,	-4057.00,	0.2000,	-527.41,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(156,	66,	'938609',	'A000846850',	'RWL',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	1839.00,	0.1250,	149.42,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(157,	66,	'938609',	'A000846850',	'PCH',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	1431.00,	0.1250,	116.27,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(158,	66,	'938609',	'A000846850',	'PCH',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	239.00,	0.1250,	19.42,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(159,	91,	'143308',	'502380424',	'NBS',	'2025-01-18',	'2026-01-18',	NULL,	NULL,	NULL,	2053.00,	0.2000,	266.89,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(160,	92,	'236984',	'A10996114PLA',	'REW',	'2025-01-11',	'2026-01-11',	NULL,	NULL,	NULL,	3813.00,	0.1250,	309.81,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(161,	93,	'236984',	'P96983551HAB',	'RWL',	'2025-01-11',	'2026-01-11',	NULL,	NULL,	NULL,	471.00,	0.2000,	61.23,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(162,	94,	'255682',	'500496225',	'RWL',	'2025-01-10',	'2026-01-10',	NULL,	NULL,	NULL,	475.00,	0.2000,	61.75,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(163,	95,	'255682',	'500248063',	'RWL',	'2025-01-10',	'2026-01-10',	NULL,	NULL,	NULL,	6150.00,	0.1250,	499.69,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(164,	95,	'255682',	'500248063',	'PCH',	'2025-01-10',	'2026-01-10',	NULL,	NULL,	NULL,	239.44,	0.1250,	19.45,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(165,	96,	'699631',	'A000851406',	'RWL',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	2898.00,	0.1250,	235.46,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(166,	96,	'699631',	'A000851406',	'PCH',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	223.00,	0.1250,	18.12,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(167,	97,	'761363',	'H50000100302',	'RWL',	'2025-01-01',	'2026-01-01',	NULL,	NULL,	NULL,	287.00,	0.2000,	37.31,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(168,	98,	'113502',	'1574163H01',	'RWL',	'2025-01-04',	'2026-01-04',	NULL,	NULL,	NULL,	1282.00,	0.2000,	166.66,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(169,	99,	'159777',	'A000818944',	'PCH',	'2024-10-26',	'2025-10-26',	NULL,	NULL,	NULL,	319.00,	0.1250,	25.92,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(170,	99,	'159777',	'A000818944',	'PCH',	'2024-10-26',	'2025-10-26',	NULL,	NULL,	NULL,	1121.00,	0.1250,	91.08,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(171,	99,	'159777',	'A000818944',	'PCH',	'2025-10-26',	'2026-10-26',	NULL,	NULL,	NULL,	-327.00,	0.1250,	-26.57,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(172,	100,	'159777',	'P000503378',	'RWL',	'2025-02-17',	'2026-02-17',	NULL,	NULL,	NULL,	795.00,	0.2000,	103.35,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(173,	100,	'159777',	'P000503378',	'PCH',	'2025-02-17',	'2026-02-17',	NULL,	NULL,	NULL,	-23.00,	0.2000,	-2.99,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(174,	99,	'159777',	'A000818944',	'RWL',	'2025-10-26',	'2026-10-26',	NULL,	NULL,	NULL,	6747.00,	0.1250,	548.19,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(175,	101,	'174085',	'H50000111785',	'RWL',	'2025-01-08',	'2026-01-08',	NULL,	NULL,	NULL,	1504.00,	0.2000,	195.52,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(176,	102,	'174085',	'A001197907',	'NBS',	'2025-06-09',	'2026-06-09',	NULL,	NULL,	NULL,	1986.00,	0.1250,	161.36,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(177,	103,	'174085',	'502213596',	'RWL',	'2025-08-27',	'2026-08-27',	NULL,	NULL,	NULL,	2266.00,	0.1250,	184.11,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(178,	104,	'161562',	'040343322',	'XLC',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	-676.00,	0.2000,	-87.88,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(179,	105,	'161562',	'40343322',	'RWL',	'2025-01-17',	'2026-01-17',	NULL,	NULL,	NULL,	1251.00,	0.2000,	162.63,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(180,	106,	'451114',	'258450927',	'PCH',	'2024-05-16',	'2025-05-16',	NULL,	NULL,	NULL,	-6.00,	0.1250,	-0.49,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(181,	106,	'451114',	'258450927',	'RWL',	'2025-05-16',	'2026-05-16',	NULL,	NULL,	NULL,	7752.00,	0.1250,	629.85,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(182,	106,	'451114',	'258450927',	'PCH',	'2025-05-16',	'2026-05-16',	NULL,	NULL,	NULL,	1140.00,	0.1250,	92.62,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(183,	106,	'451114',	'258450927',	'PCH',	'2025-05-16',	'2026-05-16',	NULL,	NULL,	NULL,	-931.00,	0.1250,	-75.64,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(184,	106,	'451114',	'258450927',	'PCH',	'2025-05-16',	'2026-05-16',	NULL,	NULL,	NULL,	-677.00,	0.1250,	-55.01,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(185,	107,	'451114',	'358468713',	'RWL',	'2025-08-04',	'2026-08-04',	NULL,	NULL,	NULL,	1749.00,	0.2000,	227.37,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(186,	108,	'119769',	'6741199508',	'PCH',	'2024-01-07',	'2025-01-06',	NULL,	NULL,	NULL,	270.00,	0.1250,	21.94,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(187,	108,	'119769',	'6741199508',	'RWL',	'2025-01-06',	'2026-01-06',	NULL,	NULL,	NULL,	6918.00,	0.1250,	562.09,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(188,	108,	'119769',	'6741199508',	'PCH',	'2025-01-06',	'2026-01-06',	NULL,	NULL,	NULL,	2459.00,	0.1250,	199.79,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(189,	109,	'119769',	'S1593998',	'RWL',	'2025-01-07',	'2026-01-07',	NULL,	NULL,	NULL,	2258.00,	0.2000,	293.54,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(190,	110,	'242711',	'64002242',	'RWL',	'2025-01-29',	'2026-01-29',	NULL,	NULL,	NULL,	16413.00,	0.1250,	1333.56,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(191,	110,	'242711',	'64002242',	'XLC',	'2025-01-29',	'2026-01-29',	NULL,	NULL,	NULL,	-7397.00,	0.1250,	-601.01,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(192,	111,	'242711',	'040054110',	'XLC',	'2025-01-29',	'2026-01-29',	NULL,	NULL,	NULL,	-11908.00,	0.2000,	-1548.04,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(193,	112,	'242711',	'40054110',	'RWL',	'2025-01-29',	'2026-01-29',	NULL,	NULL,	NULL,	27694.00,	0.2000,	3600.22,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(194,	113,	'756617',	'S1634867',	'RWL',	'2025-01-03',	'2026-01-03',	NULL,	NULL,	NULL,	2168.00,	0.2000,	281.84,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(195,	114,	'472362',	'40291339',	'RWL',	'2025-01-23',	'2026-01-23',	NULL,	NULL,	NULL,	4397.00,	0.2000,	571.61,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(196,	115,	'449521',	'7M7997775A',	'RWL',	'2025-01-27',	'2026-01-27',	NULL,	NULL,	NULL,	10361.00,	0.1250,	841.83,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(197,	115,	'449521',	'7M7997775A',	'PCH',	'2025-01-27',	'2026-01-27',	NULL,	NULL,	NULL,	-411.00,	0.1250,	-33.39,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(198,	115,	'449521',	'7M7997775A',	'PCH',	'2025-01-27',	'2026-01-27',	NULL,	NULL,	NULL,	312.00,	0.1250,	25.35,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(199,	116,	'449521',	'7M7997775H',	'RWL',	'2025-01-27',	'2026-01-27',	NULL,	NULL,	NULL,	2812.00,	0.2000,	365.56,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(200,	117,	'449521',	'A97358877PLA',	'NBS',	'2025-02-20',	'2026-02-20',	NULL,	NULL,	NULL,	4029.00,	0.1250,	327.36,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(201,	118,	'121819',	'V90126371-4',	'RWL',	'2025-01-24',	'2026-01-24',	NULL,	NULL,	NULL,	1559.00,	0.2000,	202.67,	'2025-01',	'2026-01-02',	'2026-01-08',	NULL),
(202,	118,	'121819',	'V90126371-4',	'XLC',	'2025-01-24',	'2026-01-24',	NULL,	NULL,	NULL,	-513.00,	0.2000,	-66.69,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(203,	119,	'650743',	'47348040',	'NBS',	'2025-02-01',	'2026-02-01',	NULL,	NULL,	NULL,	2342.00,	0.2000,	304.46,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(204,	120,	'235487',	'2688450A01',	'NBS',	'2025-02-10',	'2026-02-10',	NULL,	NULL,	NULL,	3181.00,	0.1250,	258.46,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(205,	121,	'235487',	'41039980',	'PCH',	'2023-10-16',	'2024-10-15',	NULL,	NULL,	NULL,	9.00,	0.1250,	0.73,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(206,	121,	'235487',	'41039980',	'RWL',	'2024-10-16',	'2025-10-16',	NULL,	NULL,	NULL,	7305.00,	0.1250,	593.53,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(207,	121,	'235487',	'41039980',	'PCH',	'2024-10-16',	'2025-10-16',	NULL,	NULL,	NULL,	1160.00,	0.1250,	94.25,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(208,	122,	'235487',	'V901491851',	'RWL',	'2025-08-09',	'2026-08-09',	NULL,	NULL,	NULL,	2801.00,	0.2000,	364.13,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(209,	121,	'235487',	'41039980',	'RWL',	'2025-10-16',	'2026-10-16',	NULL,	NULL,	NULL,	3965.00,	0.1250,	322.16,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(210,	121,	'235487',	'41039980',	'RII',	'2025-10-16',	'2026-10-16',	NULL,	NULL,	NULL,	1168.00,	0.1250,	94.90,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(211,	123,	'939246',	'1400027A01',	'RWL',	'2025-02-03',	'2026-02-03',	NULL,	NULL,	NULL,	5134.00,	0.1250,	417.14,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(212,	124,	'939246',	'P000624404',	'RWL',	'2025-08-15',	'2026-08-15',	NULL,	NULL,	NULL,	2029.00,	0.2000,	263.77,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(213,	125,	'312925',	'A001160517',	'NBS',	'2025-02-07',	'2026-02-07',	NULL,	NULL,	NULL,	4442.00,	0.1250,	360.91,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(214,	126,	'458354',	'KN26NL498A',	'RWL',	'2025-02-28',	'2026-02-28',	NULL,	NULL,	NULL,	2516.00,	0.1250,	204.43,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(215,	126,	'458354',	'KN26NL498A',	'PCH',	'2025-02-28',	'2026-02-28',	NULL,	NULL,	NULL,	185.00,	0.1250,	15.03,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(216,	127,	'458354',	'KN26NL498H',	'RWL',	'2025-02-28',	'2026-02-28',	NULL,	NULL,	NULL,	291.00,	0.2000,	37.83,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(217,	128,	'545589',	'340092139',	'RWL',	'2025-02-17',	'2026-02-17',	NULL,	NULL,	NULL,	982.00,	0.2000,	127.66,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(218,	129,	'545589',	'240091440',	'RWL',	'2025-02-17',	'2026-02-17',	NULL,	NULL,	NULL,	6059.00,	0.1250,	492.29,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(219,	129,	'545589',	'240091440',	'PCH',	'2025-02-17',	'2026-02-17',	NULL,	NULL,	NULL,	332.00,	0.1250,	26.98,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(220,	130,	'681660',	'X400069772',	'RWL',	'2025-02-15',	'2026-02-15',	NULL,	NULL,	NULL,	1290.00,	0.1250,	104.81,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(221,	130,	'681660',	'X400069772',	'RWL',	'2025-08-15',	'2026-08-15',	NULL,	NULL,	NULL,	1187.00,	0.1250,	96.44,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(222,	130,	'681660',	'X400069772',	'PCH',	'2025-08-15',	'2026-08-15',	NULL,	NULL,	NULL,	827.00,	0.1250,	67.19,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(223,	131,	'202297',	'A96187988PLA',	'RWL',	'2025-02-11',	'2026-02-11',	NULL,	NULL,	NULL,	862.00,	0.1250,	70.04,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(224,	132,	'100809',	'A96813536PLA',	'RWL',	'2025-02-25',	'2026-02-25',	NULL,	NULL,	NULL,	2818.00,	0.1250,	228.96,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(225,	133,	'585572',	'7M7998863H',	'PCH',	'2024-04-07',	'2025-04-07',	NULL,	NULL,	NULL,	-14.00,	0.2000,	-1.82,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(226,	134,	'585572',	'7M7998863A',	'RWL',	'2025-04-07',	'2026-04-07',	NULL,	NULL,	NULL,	1405.00,	0.1250,	114.16,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(227,	133,	'585572',	'7M7998863H',	'RWL',	'2025-04-07',	'2026-04-07',	NULL,	NULL,	NULL,	1623.00,	0.2000,	210.99,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(228,	133,	'585572',	'7M7998863H',	'PCH',	'2025-04-07',	'2026-04-07',	NULL,	NULL,	NULL,	-103.00,	0.2000,	-13.39,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(229,	135,	'320788',	'A001163438',	'NBS',	'2025-02-18',	'2026-02-18',	NULL,	NULL,	NULL,	4969.00,	0.1250,	403.73,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(230,	136,	'611489',	'A50000136496',	'RWL',	'2025-02-22',	'2026-02-22',	NULL,	NULL,	NULL,	2757.00,	0.1250,	224.01,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(231,	137,	'995060',	'X322590574',	'RWL',	'2025-02-20',	'2026-02-20',	NULL,	NULL,	NULL,	4890.00,	0.1250,	397.31,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(232,	138,	'973123',	'A97265790PLA',	'NBS',	'2024-08-24',	'2025-08-24',	NULL,	NULL,	NULL,	-4033.00,	0.1250,	-327.68,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(233,	138,	'973123',	'A97265790PLA',	'RII',	'2024-08-24',	'2025-08-24',	NULL,	NULL,	NULL,	4011.00,	0.1250,	325.89,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(234,	139,	'973123',	'P97266038HAB',	'RWL',	'2025-08-24',	'2026-08-24',	NULL,	NULL,	NULL,	3528.00,	0.2000,	458.64,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(235,	138,	'973123',	'A97265790PLA',	'RWL',	'2025-08-24',	'2026-08-24',	NULL,	NULL,	NULL,	3982.00,	0.1250,	323.54,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(236,	138,	'973123',	'A97265790PLA',	'PCH',	'2025-08-24',	'2026-08-24',	NULL,	NULL,	NULL,	-32.00,	0.1250,	-2.60,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(237,	140,	'576635',	'Y790739004',	'PCH',	'2024-08-06',	'2025-08-06',	NULL,	NULL,	NULL,	-292.00,	0.1250,	-23.73,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(238,	141,	'576635',	'A50000468119',	'RWL',	'2025-08-06',	'2026-08-06',	NULL,	NULL,	NULL,	5139.00,	0.1250,	417.54,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(239,	142,	'343047',	'H50000127582',	'RWL',	'2025-02-09',	'2026-02-09',	NULL,	NULL,	NULL,	225.00,	0.2000,	29.25,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(240,	143,	'343047',	'A50000129632',	'RWL',	'2025-02-09',	'2026-02-09',	NULL,	NULL,	NULL,	1588.00,	0.1250,	129.03,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(241,	144,	'730244',	'A96186379PLA',	'RWL',	'2025-02-07',	'2026-02-07',	NULL,	NULL,	NULL,	6404.00,	0.1250,	520.33,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(242,	144,	'730244',	'A96186379PLA',	'PCH',	'2025-02-07',	'2026-02-07',	NULL,	NULL,	NULL,	1303.00,	0.1250,	105.87,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(243,	145,	'730244',	'H50000176598',	'RWL',	'2025-04-22',	'2026-04-22',	NULL,	NULL,	NULL,	1621.00,	0.2000,	210.73,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(244,	146,	'480403',	'CATEL51989',	'RWL',	'2025-01-24',	'2026-01-24',	NULL,	NULL,	NULL,	5936.00,	0.1500,	578.76,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(245,	147,	'858432',	'P97357886HAB',	'NBS',	'2025-02-15',	'2026-02-15',	NULL,	NULL,	NULL,	4394.00,	0.2000,	571.22,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(246,	147,	'858432',	'P97357886HAB',	'PCH',	'2025-02-15',	'2026-02-15',	NULL,	NULL,	NULL,	688.00,	0.2000,	89.44,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(247,	148,	'492267',	'501223T55',	'XLC',	'2023-11-08',	'2024-11-07',	NULL,	NULL,	NULL,	-1979.00,	0.2000,	-257.27,	'2025-02',	'2026-01-02',	'2026-01-08',	NULL),
(248,	149,	'368298',	'ESN0140227376',	'RWL',	'2025-03-28',	'2026-03-28',	NULL,	NULL,	NULL,	3625.00,	0.1500,	353.44,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(249,	150,	'368298',	'VLO-PKG-00007724',	'RWL',	'2025-03-28',	'2026-03-28',	NULL,	NULL,	NULL,	5050.00,	0.1500,	492.38,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(250,	151,	'265320',	'H50000142908',	'RWL',	'2025-03-05',	'2026-03-05',	NULL,	NULL,	NULL,	1216.00,	0.2000,	158.08,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(251,	151,	'265320',	'H50000142908',	'XLC',	'2025-03-05',	'2026-03-05',	NULL,	NULL,	NULL,	-712.00,	0.2000,	-92.56,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(252,	152,	'480082',	'A97266392PLA',	'PCH',	'2024-08-23',	'2025-08-23',	NULL,	NULL,	NULL,	1118.00,	0.1250,	90.84,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(253,	153,	'480082',	'P97266393HAB',	'RWL',	'2025-08-23',	'2026-08-23',	NULL,	NULL,	NULL,	499.00,	0.2000,	64.87,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(254,	152,	'480082',	'A97266392PLA',	'RWL',	'2025-08-23',	'2026-08-23',	NULL,	NULL,	NULL,	5453.00,	0.1250,	443.06,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(255,	154,	'422714',	'A96385214PLA',	'PCH',	'2024-08-17',	'2025-08-17',	NULL,	NULL,	NULL,	154.00,	0.1250,	12.51,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(256,	154,	'422714',	'A96385214PLA',	'PCH',	'2024-08-17',	'2025-08-17',	NULL,	NULL,	NULL,	-30.00,	0.1250,	-2.44,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(257,	155,	'422714',	'P96393154HAB',	'PAD',	'2024-08-17',	'2025-08-17',	NULL,	NULL,	NULL,	-52.00,	0.2000,	-6.76,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(258,	155,	'422714',	'P96393154HAB',	'REW',	'2024-08-17',	'2025-08-17',	NULL,	NULL,	NULL,	-52.00,	0.2000,	-6.76,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(259,	156,	'112307',	'A39832329',	'RWL',	'2025-03-31',	'2026-03-31',	NULL,	NULL,	NULL,	1496.00,	0.1250,	121.55,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(260,	157,	'112307',	'RA12509',	'RWL',	'2025-04-27',	'2026-04-27',	NULL,	NULL,	NULL,	443.00,	0.1500,	43.19,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(261,	158,	'112307',	'A96272486PLA',	'RWL',	'2025-09-26',	'2026-09-26',	NULL,	NULL,	NULL,	2020.00,	0.1250,	164.12,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(262,	159,	'112307',	'P13246505HAB',	'RWL',	'2025-09-26',	'2026-09-26',	NULL,	NULL,	NULL,	8781.00,	0.2000,	1141.53,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(263,	160,	'676507',	'040126170',	'RWL',	'2025-03-09',	'2026-03-09',	NULL,	NULL,	NULL,	1352.00,	0.2000,	175.76,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(264,	161,	'276842',	'501202075',	'RWL',	'2025-03-30',	'2026-03-30',	NULL,	NULL,	NULL,	8681.00,	0.1250,	705.33,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(265,	161,	'276842',	'501202075',	'PCH',	'2025-03-30',	'2026-03-30',	NULL,	NULL,	NULL,	-763.00,	0.1250,	-61.99,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(266,	162,	'246789',	'H50000148475',	'RWL',	'2025-03-12',	'2026-03-12',	NULL,	NULL,	NULL,	1143.00,	0.2000,	148.59,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(267,	162,	'246789',	'H50000148475',	'PCH',	'2025-03-12',	'2026-03-12',	NULL,	NULL,	NULL,	185.00,	0.2000,	24.05,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(268,	163,	'246789',	'A50000146823',	'RWL',	'2025-03-10',	'2026-03-10',	NULL,	NULL,	NULL,	3630.00,	0.1250,	294.94,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(269,	164,	'101061',	'501999049',	'RWL',	'2025-03-20',	'2026-03-20',	NULL,	NULL,	NULL,	5028.00,	0.2000,	653.64,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(270,	165,	'101061',	'P39922003PWP',	'RWL',	'2025-07-21',	'2026-07-21',	NULL,	NULL,	NULL,	413.00,	0.2000,	53.69,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(271,	166,	'101061',	'P39921988PWP',	'RWL',	'2025-07-28',	'2026-07-28',	NULL,	NULL,	NULL,	413.00,	0.2000,	53.69,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(272,	167,	'581729',	'C44682',	'RWL',	'2025-03-15',	'2026-03-15',	NULL,	NULL,	NULL,	4137.00,	0.1500,	403.36,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(273,	168,	'284769',	'785871466',	'RWL',	'2025-03-18',	'2026-03-18',	NULL,	NULL,	NULL,	3016.00,	0.2000,	392.08,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(274,	169,	'404602',	'P97180965HAB',	'RWL',	'2025-03-08',	'2026-03-08',	NULL,	NULL,	NULL,	391.00,	0.2000,	50.83,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(275,	169,	'404602',	'P97180965HAB',	'PCH',	'2025-03-08',	'2026-03-08',	NULL,	NULL,	NULL,	434.00,	0.2000,	56.42,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(276,	170,	'404602',	'A97180963PLA',	'RWL',	'2025-03-08',	'2026-03-08',	NULL,	NULL,	NULL,	4957.00,	0.1250,	402.76,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(277,	171,	'183271',	'501344914',	'RWL',	'2025-03-03',	'2026-03-03',	NULL,	NULL,	NULL,	16222.00,	0.2000,	2108.86,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(278,	172,	'160681',	'502358583',	'NBS',	'2025-01-06',	'2026-01-06',	NULL,	NULL,	NULL,	10385.00,	0.1250,	843.78,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(279,	172,	'160681',	'502358583',	'PCH',	'2025-01-06',	'2026-01-06',	NULL,	NULL,	NULL,	445.71,	0.1250,	36.21,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(280,	173,	'176957',	'P13392362HAB',	'RWL',	'2025-03-29',	'2026-03-29',	NULL,	NULL,	NULL,	692.00,	0.2000,	89.96,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(281,	174,	'176957',	'A13392350PLA',	'RWL',	'2025-03-29',	'2026-03-29',	NULL,	NULL,	NULL,	1549.00,	0.1250,	125.86,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(282,	174,	'176957',	'A13392350PLA',	'PCH',	'2025-03-29',	'2026-03-29',	NULL,	NULL,	NULL,	1348.00,	0.1250,	109.53,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(283,	175,	'288566',	'501223L7V',	'RWL',	'2025-03-16',	'2026-03-16',	NULL,	NULL,	NULL,	7427.00,	0.2000,	965.51,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(284,	176,	'169782',	'AA2720845A',	'XLC',	'2024-10-25',	'2025-10-25',	NULL,	NULL,	NULL,	-1370.00,	0.1250,	-111.31,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(285,	177,	'945385',	'6741165687',	'PCH',	'2024-03-29',	'2025-03-29',	NULL,	NULL,	NULL,	-177.00,	0.1250,	-14.38,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(286,	177,	'945385',	'6741165687',	'RWL',	'2025-03-29',	'2026-03-29',	NULL,	NULL,	NULL,	2470.00,	0.1250,	200.69,	'2025-03',	'2026-01-02',	'2026-01-08',	NULL),
(287,	177,	'945385',	'6741165687',	'PCH',	'2025-03-29',	'2026-03-29',	NULL,	NULL,	NULL,	1671.00,	0.1250,	135.77,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(288,	178,	'705828',	'45159770',	'RWL',	'2025-04-10',	'2026-04-10',	NULL,	NULL,	NULL,	1984.00,	0.2000,	257.92,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(289,	179,	'163872',	'A97386546PLA',	'NBS',	'2025-04-23',	'2026-04-23',	NULL,	NULL,	NULL,	3343.00,	0.1250,	271.62,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(290,	180,	'973715',	'SR095093',	'RWL',	'2025-04-09',	'2026-04-09',	NULL,	NULL,	NULL,	3000.00,	0.1500,	292.50,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(291,	181,	'200796',	'A001177669',	'NBS',	'2025-04-03',	'2026-04-03',	NULL,	NULL,	NULL,	1616.00,	0.1250,	131.30,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(292,	181,	'200796',	'A001177669',	'XLC',	'2025-04-03',	'2026-04-03',	NULL,	NULL,	NULL,	-645.00,	0.1250,	-52.41,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(293,	182,	'771325',	'20019047',	'RWL',	'2025-04-20',	'2026-04-20',	NULL,	NULL,	NULL,	2836.00,	0.1250,	230.43,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(294,	182,	'771325',	'20019047',	'PCH',	'2025-04-20',	'2026-04-20',	NULL,	NULL,	NULL,	-223.00,	0.1250,	-18.12,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(295,	183,	'606179',	'P000665890',	'NBS',	'2025-04-06',	'2026-04-06',	NULL,	NULL,	NULL,	1084.00,	0.2000,	140.92,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(296,	184,	'606179',	'A001175370',	'NBS',	'2025-04-06',	'2026-04-06',	NULL,	NULL,	NULL,	1293.00,	0.1250,	105.06,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(297,	185,	'969630',	'A50000179791',	'RWL',	'2025-04-25',	'2026-04-25',	NULL,	NULL,	NULL,	2407.00,	0.1250,	195.57,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(298,	186,	'191146',	'A96383629PLA',	'RWL',	'2025-04-13',	'2026-04-13',	NULL,	NULL,	NULL,	2118.00,	0.1250,	172.09,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(299,	186,	'191146',	'A96383629PLA',	'PCH',	'2025-04-13',	'2026-04-13',	NULL,	NULL,	NULL,	1541.00,	0.1250,	125.21,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(300,	186,	'191146',	'A96383629PLA',	'XLC',	'2025-04-13',	'2026-04-13',	NULL,	NULL,	NULL,	-2214.00,	0.1250,	-179.89,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(301,	187,	'318810',	'C847443015',	'RWL',	'2025-04-29',	'2026-04-29',	NULL,	NULL,	NULL,	2476.00,	0.2000,	321.88,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(302,	188,	'358827',	'20236439',	'RWL',	'2025-04-05',	'2026-04-05',	NULL,	NULL,	NULL,	1196.00,	0.1250,	97.17,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(303,	188,	'358827',	'20236439',	'PCH',	'2025-04-05',	'2026-04-05',	NULL,	NULL,	NULL,	1158.37,	0.1250,	94.12,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(304,	189,	'358827',	'501116854',	'RWL',	'2025-01-25',	'2026-01-25',	NULL,	NULL,	NULL,	597.00,	0.2000,	77.61,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(305,	190,	'128348',	'4M7913198H',	'RWL',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	1458.00,	0.2000,	189.54,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(306,	191,	'406232',	'47831430',	'NBS',	'2025-04-16',	'2026-04-16',	NULL,	NULL,	NULL,	2253.00,	0.2000,	292.89,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(307,	192,	'123778',	'501282049',	'RWL',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	6258.00,	0.2000,	813.54,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(308,	193,	'123778',	'730523253',	'RWL',	'2025-05-05',	'2026-05-05',	NULL,	NULL,	NULL,	16582.00,	0.1250,	1347.29,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(309,	194,	'472418',	'29908460',	'RWL',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	2199.00,	0.1250,	178.67,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(310,	194,	'472418',	'29908460',	'RII',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	173.00,	0.1250,	14.06,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(311,	195,	'472418',	'46476600',	'RWL',	'2025-09-15',	'2026-09-15',	NULL,	NULL,	NULL,	1279.00,	0.2000,	166.27,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(312,	196,	'751463',	'A50000172964',	'RWL',	'2025-04-19',	'2026-04-19',	NULL,	NULL,	NULL,	2262.00,	0.1250,	183.79,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(313,	197,	'751463',	'H50000214368',	'RWL',	'2025-05-31',	'2026-05-31',	NULL,	NULL,	NULL,	417.00,	0.2000,	54.21,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(314,	198,	'757957',	'258092574',	'XLC',	'2024-06-05',	'2025-06-05',	NULL,	NULL,	NULL,	-307.00,	0.1250,	-24.94,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(315,	199,	'876923',	'1647921A01',	'NBS',	'2025-04-07',	'2026-04-07',	NULL,	NULL,	NULL,	3390.00,	0.1250,	275.44,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(316,	199,	'876923',	'1647921A01',	'PCH',	'2025-04-07',	'2026-04-07',	NULL,	NULL,	NULL,	60.00,	0.1250,	4.88,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(317,	200,	'991510',	'A97390295PLA',	'NBS',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	3644.00,	0.1250,	296.07,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(318,	200,	'991510',	'A97390295PLA',	'PCH',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	1118.00,	0.1250,	90.84,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(319,	201,	'524987',	'A19968566PLA',	'RWL',	'2025-04-25',	'2026-04-25',	NULL,	NULL,	NULL,	1683.00,	0.1250,	136.74,	'2025-04',	'2026-01-02',	'2026-01-08',	NULL),
(320,	202,	'525032',	'A97222534PLA',	'RWL',	'2025-05-29',	'2026-05-29',	NULL,	NULL,	NULL,	2317.00,	0.1250,	188.26,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(321,	203,	'488480',	'P10998159HAB',	'RWL',	'2025-05-13',	'2026-05-13',	NULL,	NULL,	NULL,	1538.00,	0.2000,	199.94,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(322,	204,	'488480',	'A19975061PLA',	'RWL',	'2025-05-13',	'2026-05-13',	NULL,	NULL,	NULL,	911.00,	0.1250,	74.02,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(323,	205,	'151254',	'A97076403PLA',	'RWL',	'2025-05-31',	'2026-05-31',	NULL,	NULL,	NULL,	2364.00,	0.1250,	192.07,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(324,	206,	'706308',	'6741292086',	'PCH',	'2025-03-15',	'2026-03-15',	NULL,	NULL,	NULL,	982.00,	0.1250,	79.79,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(325,	206,	'706308',	'6741292086',	'RWL',	'2025-03-15',	'2026-03-15',	NULL,	NULL,	NULL,	2342.00,	0.1250,	190.29,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(326,	206,	'706308',	'6741292086',	'PCH',	'2025-03-15',	'2026-03-15',	NULL,	NULL,	NULL,	1341.00,	0.1250,	108.96,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(327,	207,	'884120',	'A97235329PLA',	'REW',	'2025-05-30',	'2026-05-30',	NULL,	NULL,	NULL,	3657.00,	0.1250,	297.13,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(328,	207,	'884120',	'A97235329PLA',	'RII',	'2025-05-30',	'2026-05-30',	NULL,	NULL,	NULL,	4029.00,	0.1250,	327.36,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(329,	208,	'797665',	'500899781',	'PCH',	'2025-06-08',	'2026-06-08',	NULL,	NULL,	NULL,	42.00,	0.2000,	5.46,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(330,	208,	'797665',	'500899781',	'RWL',	'2025-06-08',	'2026-06-08',	NULL,	NULL,	NULL,	972.00,	0.2000,	126.36,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(331,	208,	'797665',	'500899781',	'PCH',	'2025-06-08',	'2026-06-08',	NULL,	NULL,	NULL,	62.19,	0.2000,	8.08,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(332,	208,	'797665',	'500899781',	'XLC',	'2025-06-08',	'2026-06-08',	NULL,	NULL,	NULL,	-621.83,	0.2000,	-80.84,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(333,	209,	'797665',	'501037658',	'RWL',	'2025-10-24',	'2026-10-24',	NULL,	NULL,	NULL,	2544.00,	0.1250,	206.70,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(334,	209,	'797665',	'501037658',	'PCH',	'2025-10-24',	'2026-10-24',	NULL,	NULL,	NULL,	-156.00,	0.1250,	-12.68,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(335,	209,	'797665',	'501037658',	'XLC',	'2025-10-24',	'2026-10-24',	NULL,	NULL,	NULL,	-2388.00,	0.1250,	-194.03,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(336,	210,	'797665',	'A39623241',	'RWL',	'2025-05-24',	'2026-05-24',	NULL,	NULL,	NULL,	416.00,	0.1250,	33.80,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(337,	210,	'797665',	'A39623241',	'PCH',	'2025-05-24',	'2026-05-24',	NULL,	NULL,	NULL,	-4.00,	0.1250,	-0.33,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(338,	211,	'797665',	'A50000813911',	'NBS',	'2025-10-24',	'2026-10-24',	NULL,	NULL,	NULL,	1929.00,	0.1250,	156.73,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(339,	212,	'797665',	'H50000813912',	'NBS',	'2025-10-24',	'2026-10-24',	NULL,	NULL,	NULL,	851.00,	0.2000,	110.63,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(340,	213,	'119348',	'A96469112PLA',	'RWL',	'2025-05-09',	'2026-05-09',	NULL,	NULL,	NULL,	2018.00,	0.1250,	163.96,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(341,	214,	'770133',	'KT29TB842A',	'RWL',	'2025-05-28',	'2026-05-28',	NULL,	NULL,	NULL,	3891.00,	0.1250,	316.14,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(342,	215,	'770133',	'20687776',	'RWL',	'2025-05-28',	'2026-05-28',	NULL,	NULL,	NULL,	2096.00,	0.1250,	170.30,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(343,	216,	'770133',	'500614658',	'RWL',	'2025-06-30',	'2026-06-30',	NULL,	NULL,	NULL,	1211.00,	0.1250,	98.39,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(344,	217,	'770133',	'500120658',	'RWL',	'2025-08-24',	'2026-08-24',	NULL,	NULL,	NULL,	2055.00,	0.2000,	267.15,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(345,	218,	'381960',	'P96386633HAB',	'XLC',	'2024-08-13',	'2025-08-13',	NULL,	NULL,	NULL,	-3586.00,	0.2000,	-466.18,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(346,	219,	'805198',	'1497991A01',	'RWL',	'2025-05-21',	'2026-05-21',	NULL,	NULL,	NULL,	2327.00,	0.1250,	189.07,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(347,	219,	'805198',	'1497991A01',	'XLC',	'2025-05-21',	'2026-05-21',	NULL,	NULL,	NULL,	-1659.00,	0.1250,	-134.79,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(348,	220,	'608742',	'B50000366798',	'NBS',	'2025-05-10',	'2026-05-10',	NULL,	NULL,	NULL,	5140.00,	0.1250,	417.62,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(349,	220,	'608742',	'B50000366798',	'PCH',	'2025-05-10',	'2026-05-10',	NULL,	NULL,	NULL,	-921.00,	0.1250,	-74.83,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(350,	221,	'300033',	'A96350746PLA',	'RWL',	'2025-05-02',	'2026-05-02',	NULL,	NULL,	NULL,	2942.00,	0.1250,	239.04,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(351,	222,	'622910',	'A000904160',	'RWL',	'2025-05-13',	'2026-05-13',	NULL,	NULL,	NULL,	1990.00,	0.1250,	161.69,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(352,	223,	'622910',	'P000524022',	'RWL',	'2025-05-13',	'2026-05-13',	NULL,	NULL,	NULL,	988.00,	0.2000,	128.44,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(353,	224,	'978482',	'7M7999692A',	'RWL',	'2025-05-21',	'2026-05-21',	NULL,	NULL,	NULL,	2969.00,	0.1250,	241.23,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(354,	225,	'978482',	'7M7999692H',	'RWL',	'2025-05-21',	'2026-05-21',	NULL,	NULL,	NULL,	1715.00,	0.2000,	222.95,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(355,	226,	'379639',	'500332813',	'RWL',	'2025-04-30',	'2026-04-30',	NULL,	NULL,	NULL,	651.00,	0.2000,	84.63,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(356,	227,	'379639',	'500332808',	'PCH',	'2024-05-01',	'2025-05-01',	NULL,	NULL,	NULL,	440.38,	0.1250,	35.78,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(357,	227,	'379639',	'500332808',	'RWL',	'2025-05-01',	'2026-05-01',	NULL,	NULL,	NULL,	2170.00,	0.1250,	176.31,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(358,	227,	'379639',	'500332808',	'PCH',	'2025-05-01',	'2026-05-01',	NULL,	NULL,	NULL,	-14.00,	0.1250,	-1.14,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(359,	228,	'834202',	'X250522627',	'RWL',	'2025-05-27',	'2026-05-27',	NULL,	NULL,	NULL,	40250.00,	0.1500,	3924.38,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(360,	229,	'932166',	'6951443',	'RWL',	'2025-05-28',	'2026-05-28',	NULL,	NULL,	NULL,	1858.00,	0.1250,	150.96,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(361,	230,	'932166',	'040003242',	'RWL',	'2025-05-28',	'2026-05-28',	NULL,	NULL,	NULL,	2407.00,	0.2000,	312.91,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(362,	231,	'267717',	'44212910',	'RWL',	'2024-12-06',	'2025-12-06',	NULL,	NULL,	NULL,	1380.00,	0.1250,	112.12,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(363,	231,	'267717',	'44212910',	'RII',	'2024-12-06',	'2025-12-06',	NULL,	NULL,	NULL,	-65.00,	0.1250,	-5.28,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(364,	231,	'267717',	'44212910',	'PCH',	'2024-12-06',	'2025-12-06',	NULL,	NULL,	NULL,	-104.00,	0.1250,	-8.45,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(365,	232,	'267717',	'45659360',	'RWL',	'2025-06-28',	'2026-06-28',	NULL,	NULL,	NULL,	2604.00,	0.1250,	211.57,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(366,	233,	'267717',	'45635230',	'RWL',	'2025-06-28',	'2026-06-28',	NULL,	NULL,	NULL,	481.00,	0.2000,	62.53,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(367,	234,	'746287',	'A96478624PLA',	'RWL',	'2025-05-29',	'2026-05-29',	NULL,	NULL,	NULL,	3182.00,	0.1250,	258.54,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(368,	234,	'746287',	'A96478624PLA',	'PCH',	'2025-05-29',	'2026-05-29',	NULL,	NULL,	NULL,	5463.00,	0.1250,	443.87,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(369,	234,	'746287',	'A96478624PLA',	'PCH',	'2025-05-29',	'2026-05-29',	NULL,	NULL,	NULL,	-806.00,	0.1250,	-65.49,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(370,	235,	'746287',	'P96486779HAB',	'RWL',	'2025-05-29',	'2026-05-29',	NULL,	NULL,	NULL,	4592.00,	0.2000,	596.96,	'2025-05',	'2026-01-02',	'2026-01-08',	NULL),
(371,	236,	'746287',	'P39937455PWP',	'RWL',	'2025-07-04',	'2026-07-04',	NULL,	NULL,	NULL,	460.00,	0.2000,	59.80,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(372,	237,	'746287',	'P39922023PWP',	'RWL',	'2025-07-28',	'2026-07-28',	NULL,	NULL,	NULL,	476.00,	0.2000,	61.88,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(373,	238,	'291320',	'C50000490750',	'NBS',	'2025-06-27',	'2026-06-27',	NULL,	NULL,	NULL,	1625.00,	0.2000,	211.25,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(374,	239,	'851803',	'H50000270271',	'RWL',	'2025-06-15',	'2026-06-15',	NULL,	NULL,	NULL,	1599.00,	0.2000,	207.87,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(375,	240,	'851803',	'XEPSIGHR',	'NBS',	'2025-06-15',	'2026-06-15',	NULL,	NULL,	NULL,	1491.00,	0.2000,	193.83,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(376,	241,	'851803',	'GA0232378828',	'PCH',	'2025-01-09',	'2026-01-09',	NULL,	NULL,	NULL,	67.00,	0.1250,	5.44,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(377,	242,	'304937',	'40388255',	'NBS',	'2025-06-16',	'2026-06-16',	NULL,	NULL,	NULL,	2117.00,	0.2000,	275.21,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(378,	243,	'936282',	'SLE01095',	'RWL',	'2025-06-01',	'2026-06-01',	NULL,	NULL,	NULL,	10430.00,	0.1500,	1016.92,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(379,	244,	'877447',	'A50000283599',	'RWL',	'2025-06-27',	'2026-06-27',	NULL,	NULL,	NULL,	4197.00,	0.1250,	341.01,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(380,	245,	'877447',	'502577231',	'NBS',	'2025-06-27',	'2026-06-27',	NULL,	NULL,	NULL,	3583.00,	0.1250,	291.12,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(381,	246,	'813382',	'A97076937PLA',	'RWL',	'2025-06-03',	'2026-06-03',	NULL,	NULL,	NULL,	2344.00,	0.1250,	190.45,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(382,	246,	'813382',	'A97076937PLA',	'PCH',	'2025-06-03',	'2026-06-03',	NULL,	NULL,	NULL,	2568.00,	0.1250,	208.65,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(383,	246,	'813382',	'A97076937PLA',	'PCH',	'2025-06-03',	'2026-06-03',	NULL,	NULL,	NULL,	425.00,	0.1250,	34.53,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(384,	247,	'813382',	'P97076939HAB',	'RWL',	'2025-06-03',	'2026-06-03',	NULL,	NULL,	NULL,	1343.00,	0.2000,	174.59,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(385,	248,	'771991',	'6741289265',	'PCH',	'2024-10-20',	'2025-10-20',	NULL,	NULL,	NULL,	-971.00,	0.1250,	-78.89,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(386,	249,	'212563',	'10047755',	'RWL',	'2025-06-06',	'2026-06-06',	NULL,	NULL,	NULL,	20000.00,	0.1250,	1625.00,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(387,	250,	'212563',	'10049920',	'RWL',	'2025-10-12',	'2026-10-12',	NULL,	NULL,	NULL,	12000.00,	0.1250,	975.00,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(388,	251,	'735900',	'A50000257807',	'RWL',	'2025-06-16',	'2026-06-16',	NULL,	NULL,	NULL,	2946.00,	0.1250,	239.36,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(389,	251,	'735900',	'A50000257807',	'XLC',	'2025-06-16',	'2026-06-16',	NULL,	NULL,	NULL,	-1678.00,	0.1250,	-136.34,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(390,	252,	'255580',	'A96237663PLA',	'RWL',	'2025-06-13',	'2026-06-13',	NULL,	NULL,	NULL,	1699.00,	0.1250,	138.04,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(391,	253,	'335032',	'48158400',	'NBS',	'2025-06-13',	'2026-06-13',	NULL,	NULL,	NULL,	2915.00,	0.2000,	378.95,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(392,	254,	'347926',	'040357361',	'XLC',	'2024-07-19',	'2025-07-19',	NULL,	NULL,	NULL,	-1232.00,	0.2000,	-160.16,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(393,	255,	'500894',	'45597160',	'RWL',	'2025-06-16',	'2026-06-16',	NULL,	NULL,	NULL,	3362.00,	0.1250,	273.16,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(394,	256,	'538966',	'340502841',	'NBS',	'2025-06-01',	'2026-06-01',	NULL,	NULL,	NULL,	254.00,	0.2000,	33.02,	'2025-06',	'2026-01-02',	'2026-01-08',	NULL),
(395,	257,	'803213',	'A50000394939',	'RWL',	'2025-07-29',	'2026-07-29',	NULL,	NULL,	NULL,	3113.00,	0.1250,	252.93,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(396,	257,	'803213',	'A50000394939',	'PCH',	'2025-07-29',	'2026-07-29',	NULL,	NULL,	NULL,	86.00,	0.1250,	6.99,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(397,	258,	'342200',	'42977830',	'RWL',	'2025-07-09',	'2026-07-09',	NULL,	NULL,	NULL,	2282.00,	0.1250,	185.41,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(398,	259,	'820040',	'V901062017',	'RWL',	'2025-07-28',	'2026-07-28',	NULL,	NULL,	NULL,	4600.00,	0.2000,	598.00,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(399,	260,	'763542',	'A97436109PLA',	'NBS',	'2025-07-23',	'2026-07-23',	NULL,	NULL,	NULL,	2117.00,	0.1250,	172.01,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(400,	261,	'763542',	'JKAXGLIO',	'NBS',	'2025-10-17',	'2026-10-17',	NULL,	NULL,	NULL,	342.00,	0.2000,	44.46,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(401,	262,	'351049',	'P000692694',	'NBS',	'2025-07-26',	'2026-07-26',	NULL,	NULL,	NULL,	248.00,	0.2000,	32.24,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(402,	263,	'351049',	'A001227034',	'NBS',	'2025-07-26',	'2026-07-26',	NULL,	NULL,	NULL,	2166.00,	0.1250,	175.99,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(403,	264,	'590780',	'43179550',	'RWL',	'2025-07-31',	'2026-07-31',	NULL,	NULL,	NULL,	4685.00,	0.1250,	380.66,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(404,	264,	'590780',	'43179550',	'RII',	'2025-07-31',	'2026-07-31',	NULL,	NULL,	NULL,	2321.00,	0.1250,	188.58,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(405,	264,	'590780',	'43179550',	'XLC',	'2025-07-31',	'2026-07-31',	NULL,	NULL,	NULL,	-5954.00,	0.1250,	-483.76,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(406,	265,	'590780',	'A001248488',	'NBS',	'2025-08-28',	'2026-08-28',	NULL,	NULL,	NULL,	2892.00,	0.1250,	234.97,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(407,	266,	'900904',	'711605935',	'RWL',	'2025-07-23',	'2026-07-23',	NULL,	NULL,	NULL,	2736.00,	0.1250,	222.30,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(408,	267,	'512224',	'502580709',	'NBS',	'2025-07-01',	'2026-07-01',	NULL,	NULL,	NULL,	1317.00,	0.1250,	107.01,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(409,	268,	'106868',	'P97423995HAB',	'NBS',	'2025-07-07',	'2026-07-07',	NULL,	NULL,	NULL,	1235.00,	0.2000,	160.55,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(410,	269,	'678679',	'A96301983PLA',	'RWL',	'2025-07-19',	'2026-07-19',	NULL,	NULL,	NULL,	1628.00,	0.1250,	132.28,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(411,	270,	'678679',	'P96615748HAB',	'RWL',	'2025-07-19',	'2026-07-19',	NULL,	NULL,	NULL,	1293.00,	0.2000,	168.09,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(412,	271,	'345070',	'501263696',	'RWL',	'2025-07-19',	'2026-07-19',	NULL,	NULL,	NULL,	1353.00,	0.2000,	175.89,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(413,	272,	'583320',	'40305170',	'RWL',	'2025-07-15',	'2026-07-15',	NULL,	NULL,	NULL,	5649.00,	0.2000,	734.37,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(414,	272,	'583320',	'40305170',	'XLC',	'2025-07-15',	'2026-07-15',	NULL,	NULL,	NULL,	-4180.00,	0.2000,	-543.40,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(415,	273,	'891525',	'48336990',	'NBS',	'2025-07-11',	'2026-07-11',	NULL,	NULL,	NULL,	1311.00,	0.2000,	170.43,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(416,	274,	'135065',	'258322447',	'RWL',	'2025-07-06',	'2026-07-06',	NULL,	NULL,	NULL,	6296.00,	0.1250,	511.55,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(417,	275,	'135065',	'358608973',	'RWL',	'2025-07-06',	'2026-07-06',	NULL,	NULL,	NULL,	2149.00,	0.2000,	279.37,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(418,	276,	'859859',	'501335101',	'RWL',	'2025-07-10',	'2026-07-10',	NULL,	NULL,	NULL,	10131.00,	0.1250,	823.14,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(419,	277,	'642505',	'P96301155HAB',	'RWL',	'2025-07-20',	'2026-07-20',	NULL,	NULL,	NULL,	2411.00,	0.2000,	313.43,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(420,	278,	'642505',	'A96180036PLA',	'RWL',	'2025-07-20',	'2026-07-20',	NULL,	NULL,	NULL,	8253.00,	0.1250,	670.56,	'2025-07',	'2026-01-02',	'2026-01-08',	NULL),
(421,	279,	'672279',	'40393847',	'NBS',	'2025-08-28',	'2026-08-28',	NULL,	NULL,	NULL,	1000.00,	0.1250,	81.25,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(422,	280,	'436718',	'10043822',	'RWL',	'2025-07-13',	'2026-07-13',	NULL,	NULL,	NULL,	10247.00,	0.1500,	999.08,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(423,	281,	'547678',	'00409789CL01',	'NBS',	'2025-08-01',	'2026-08-01',	NULL,	NULL,	NULL,	10797.00,	0.2000,	1403.61,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(424,	282,	'547678',	'502645586',	'NBS',	'2025-08-19',	'2026-08-19',	NULL,	NULL,	NULL,	2010.00,	0.1250,	163.31,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(425,	283,	'562056',	'500435409',	'RWL',	'2025-10-07',	'2026-10-07',	NULL,	NULL,	NULL,	2978.00,	0.1250,	241.96,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(426,	283,	'562056',	'500435409',	'PCH',	'2025-10-07',	'2026-10-07',	NULL,	NULL,	NULL,	3440.00,	0.1250,	279.50,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(427,	283,	'562056',	'500435409',	'XLC',	'2025-10-07',	'2026-10-07',	NULL,	NULL,	NULL,	-6418.00,	0.1250,	-521.46,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(428,	283,	'562056',	'500435409',	'PCH',	'2024-10-07',	'2025-10-07',	NULL,	NULL,	NULL,	390.29,	0.1250,	31.71,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(429,	284,	'562056',	'A97467534PLA',	'NBS',	'2025-10-07',	'2026-10-07',	NULL,	NULL,	NULL,	4703.00,	0.1250,	382.12,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(430,	285,	'562056',	'P97467574HAB',	'NBS',	'2025-10-07',	'2026-10-07',	NULL,	NULL,	NULL,	1494.00,	0.2000,	194.22,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(431,	286,	'271685',	'500122777',	'RWL',	'2025-08-31',	'2026-08-31',	NULL,	NULL,	NULL,	3734.00,	0.1250,	303.39,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(432,	287,	'338424',	'1469701A01',	'RWL',	'2025-08-02',	'2026-08-02',	NULL,	NULL,	NULL,	1492.00,	0.1250,	121.22,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(433,	288,	'491189',	'A97443874PLA',	'NBS',	'2025-08-19',	'2026-08-19',	NULL,	NULL,	NULL,	5349.00,	0.1250,	434.61,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(434,	289,	'491189',	'P97447682HAB',	'NBS',	'2025-08-19',	'2026-08-19',	NULL,	NULL,	NULL,	371.00,	0.2000,	48.23,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(435,	290,	'378648',	'KM78PK374A',	'RWL',	'2025-08-21',	'2026-08-21',	NULL,	NULL,	NULL,	3982.00,	0.1250,	323.54,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(436,	291,	'378648',	'KM78PK374H',	'RWL',	'2025-08-21',	'2026-08-21',	NULL,	NULL,	NULL,	970.00,	0.2000,	126.10,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(437,	292,	'447037',	'20385479',	'RWL',	'2025-08-25',	'2026-08-25',	NULL,	NULL,	NULL,	4367.00,	0.1250,	354.82,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(438,	293,	'358753',	'KB52UQ733A',	'RWL',	'2025-08-23',	'2026-08-23',	NULL,	NULL,	NULL,	6527.00,	0.1250,	530.32,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(439,	294,	'852784',	'P97259376HAB',	'REW',	'2025-08-13',	'2026-08-13',	NULL,	NULL,	NULL,	331.00,	0.2000,	43.03,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(440,	295,	'938028',	'A96386536PLA',	'RWL',	'2025-08-18',	'2026-08-18',	NULL,	NULL,	NULL,	2996.00,	0.1250,	243.43,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(441,	296,	'330188',	'A97262782PLA',	'RWL',	'2025-08-20',	'2026-08-20',	NULL,	NULL,	NULL,	3000.00,	0.1250,	243.75,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(442,	297,	'517006',	'500980108',	'RWL',	'2025-08-27',	'2026-08-27',	NULL,	NULL,	NULL,	7454.00,	0.1250,	605.64,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(443,	298,	'364322',	'STR0000158',	'RWL',	'2025-08-23',	'2026-08-23',	NULL,	NULL,	NULL,	1549.00,	0.1500,	151.03,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(444,	299,	'277030',	'A96981879PLA',	'REW',	'2025-07-11',	'2026-07-11',	NULL,	NULL,	NULL,	2822.00,	0.1250,	229.29,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(445,	300,	'268243',	'B50000611507',	'NBS',	'2025-07-30',	'2026-07-30',	NULL,	NULL,	NULL,	4964.00,	0.1250,	403.32,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(446,	301,	'534690',	'48552520',	'NBS',	'2025-08-15',	'2026-08-15',	NULL,	NULL,	NULL,	1274.00,	0.2000,	165.62,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(447,	302,	'875123',	'040333024',	'RWL',	'2025-08-22',	'2026-08-22',	NULL,	NULL,	NULL,	2710.00,	0.2000,	352.30,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(448,	303,	'720496',	'A13208988PLA',	'RWL',	'2025-08-13',	'2026-08-13',	NULL,	NULL,	NULL,	2871.00,	0.1250,	233.27,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(449,	304,	'189674',	'P97096391HAB',	'RWL',	'2025-08-02',	'2026-08-02',	NULL,	NULL,	NULL,	1363.00,	0.2000,	177.19,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(450,	305,	'137811',	'X321153507',	'RWL',	'2025-08-17',	'2026-08-17',	NULL,	NULL,	NULL,	11257.00,	0.1250,	914.63,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(451,	306,	'763281',	'500127468',	'RWL',	'2025-08-31',	'2026-08-31',	NULL,	NULL,	NULL,	1990.00,	0.2000,	258.70,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(452,	307,	'763281',	'500127454',	'RWL',	'2025-09-05',	'2026-09-05',	NULL,	NULL,	NULL,	1178.00,	0.1250,	95.71,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(453,	308,	'115409',	'A97100889PLA',	'REW',	'2025-08-20',	'2026-08-20',	NULL,	NULL,	NULL,	2518.00,	0.1250,	204.59,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(454,	309,	'115409',	'P97104417HAB',	'RWL',	'2025-08-20',	'2026-08-20',	NULL,	NULL,	NULL,	1437.00,	0.2000,	186.81,	'2025-08',	'2026-01-02',	'2026-01-08',	NULL),
(455,	310,	'818135',	'44459960',	'RWL',	'2025-01-13',	'2026-01-13',	NULL,	NULL,	NULL,	3880.00,	0.1250,	315.25,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(456,	310,	'818135',	'44459960',	'PCH',	'2025-01-13',	'2026-01-13',	NULL,	NULL,	NULL,	151.00,	0.1250,	12.27,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(457,	311,	'177622',	'AA2387496A',	'RWL',	'2025-09-08',	'2026-09-08',	NULL,	NULL,	NULL,	2070.00,	0.1250,	168.19,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(458,	312,	'894557',	'A96777516PLA',	'RWL',	'2025-09-27',	'2026-09-27',	NULL,	NULL,	NULL,	4150.00,	0.1250,	337.19,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(459,	313,	'251675',	'P96392302HAB',	'RWL',	'2025-09-10',	'2026-09-10',	NULL,	NULL,	NULL,	490.00,	0.2000,	63.70,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(460,	314,	'753948',	'P96507667HAB',	'RWL',	'2025-09-10',	'2026-09-10',	NULL,	NULL,	NULL,	1244.00,	0.2000,	161.72,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(461,	315,	'753948',	'A96502060PLA',	'RWL',	'2025-09-10',	'2026-09-10',	NULL,	NULL,	NULL,	1430.00,	0.1250,	116.19,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(462,	316,	'464723',	'GA9916155729',	'XLC',	'2023-12-20',	'2024-12-19',	NULL,	NULL,	NULL,	-344.00,	0.1250,	-27.95,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(463,	317,	'731696',	'540539132',	'NBS',	'2025-08-22',	'2026-08-22',	NULL,	NULL,	NULL,	5211.00,	0.1250,	423.39,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(464,	318,	'613833',	'501426951',	'RWL',	'2025-09-26',	'2026-09-26',	NULL,	NULL,	NULL,	1425.00,	0.1250,	115.78,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(465,	319,	'166108',	'A50000532525',	'RWL',	'2025-09-13',	'2026-09-13',	NULL,	NULL,	NULL,	3136.00,	0.1250,	254.80,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(466,	319,	'166108',	'A50000532525',	'PCH',	'2025-09-13',	'2026-09-13',	NULL,	NULL,	NULL,	251.00,	0.1250,	20.39,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(467,	320,	'166108',	'H50000532451',	'RWL',	'2025-09-13',	'2026-09-13',	NULL,	NULL,	NULL,	693.00,	0.2000,	90.09,	'2025-09',	'2026-01-02',	'2026-01-08',	NULL),
(468,	321,	'504712',	'040365775',	'RWL',	'2025-10-26',	'2026-10-26',	NULL,	NULL,	NULL,	2152.00,	0.2000,	279.76,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(469,	322,	'556319',	'40110651',	'RWL',	'2025-10-10',	'2026-10-10',	NULL,	3,	9,	1427.00,	0.2000,	185.51,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(470,	323,	'195387',	'502765780',	'NBS',	'2025-10-30',	'2026-10-30',	NULL,	NULL,	NULL,	4058.00,	0.1250,	329.71,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(471,	324,	'195387',	'502765886',	'NBS',	'2025-10-30',	'2026-10-30',	NULL,	NULL,	NULL,	841.00,	0.2000,	109.33,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(472,	325,	'646711',	'500162676',	'RWL',	'2025-10-10',	'2026-10-10',	NULL,	NULL,	NULL,	3710.00,	0.1250,	301.44,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(473,	326,	'611437',	'751299970A',	'RWL',	'2025-10-31',	'2026-10-31',	NULL,	NULL,	NULL,	2268.00,	0.1250,	184.28,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(474,	327,	'508367',	'KT38GM773A',	'NBS',	'2025-10-09',	'2026-10-09',	NULL,	NULL,	NULL,	2682.00,	0.1250,	217.91,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(475,	328,	'994545',	'DQZCXLPI',	'NBS',	'2025-02-23',	'2026-02-23',	NULL,	NULL,	NULL,	301.00,	0.2000,	39.13,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(476,	329,	'225563',	'040366248',	'RWL',	'2025-10-23',	'2026-10-23',	NULL,	NULL,	NULL,	2095.00,	0.2000,	272.35,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(477,	330,	'252780',	'A001257146',	'NBS',	'2025-10-11',	'2026-10-11',	NULL,	NULL,	NULL,	2035.00,	0.1250,	165.34,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(478,	331,	'252780',	'P000707140',	'NBS',	'2025-10-11',	'2026-10-11',	NULL,	NULL,	NULL,	1141.00,	0.2000,	148.33,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(479,	332,	'667027',	'P96529827HAB',	'RWL',	'2025-10-13',	'2026-10-13',	NULL,	NULL,	NULL,	1538.00,	0.2000,	199.94,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(480,	333,	'667027',	'A96529774PLA',	'REW',	'2025-10-13',	'2026-10-13',	NULL,	NULL,	NULL,	5002.00,	0.1250,	406.41,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(481,	334,	'403137',	'040364140',	'RWL',	'2025-10-01',	'2026-10-01',	NULL,	NULL,	NULL,	747.00,	0.2000,	97.11,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(482,	335,	'517849',	'AA2720764H',	'RWL',	'2025-10-23',	'2026-10-23',	NULL,	NULL,	NULL,	1734.00,	0.2000,	225.42,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(483,	336,	'517849',	'AA2720764A',	'RWL',	'2025-10-23',	'2026-10-23',	NULL,	NULL,	NULL,	3899.00,	0.1250,	316.79,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(484,	336,	'517849',	'AA2720764A',	'PCH',	'2025-10-23',	'2026-10-23',	NULL,	NULL,	NULL,	-524.00,	0.1250,	-42.58,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(485,	337,	'713225',	'502710943',	'NBS',	'2025-10-14',	'2026-10-14',	NULL,	NULL,	NULL,	1589.00,	0.1250,	129.11,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(486,	338,	'713225',	'502715925',	'NBS',	'2025-10-17',	'2026-10-17',	NULL,	NULL,	NULL,	390.00,	0.2000,	50.70,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(487,	339,	'563068',	'040285558',	'RWL',	'2025-10-21',	'2026-10-21',	NULL,	NULL,	NULL,	2904.00,	0.2000,	377.52,	'2025-10',	'2026-01-02',	'2026-01-08',	NULL),
(488,	30,	'158317',	'P000566884',	'RWL',	'2025-11-20',	'2026-11-20',	NULL,	7,	6,	283.00,	0.2000,	36.79,	'2025-11',	'2026-01-08',	'2026-01-08',	NULL),
(489,	30,	'158317',	'P000566884',	'RWL',	'2025-11-20',	'2026-11-20',	NULL,	7,	6,	283.00,	0.2000,	36.79,	'2025-11',	'2026-01-08',	'2026-01-08',	NULL),
(490,	340,	'158317',	'P000566884',	'NBS',	'2025-11-20',	'2026-11-20',	NULL,	7,	6,	283.00,	0.2000,	36.79,	NULL,	'2026-01-08',	'2026-01-08',	NULL),
(491,	340,	'158317',	'P000566884',	'PCH',	'2026-01-08',	NULL,	NULL,	7,	6,	-48.00,	0.2000,	-6.24,	'2025-11',	'2026-01-08',	'2026-01-08',	NULL),
(492,	341,	'812628',	'501288700',	'RWL',	'2026-01-20',	'2027-01-20',	'2026-01-20',	3,	3,	4663.00,	0.2000,	606.19,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(493,	342,	'742394',	'A97346122PLA',	'RWL',	'2026-01-18',	'2027-01-18',	'2026-01-18',	4,	1,	4101.00,	0.1250,	333.21,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(494,	343,	'431234',	'A96806758PLA',	'RWL',	'2026-01-13',	'2027-01-13',	'2026-01-13',	4,	1,	3197.00,	0.1250,	259.76,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(495,	344,	'358827',	'501116854',	'RWL',	'2026-01-25',	'2027-01-25',	'2026-01-25',	7,	9,	623.00,	0.2000,	80.99,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(496,	345,	'818135',	'44459960',	'RWL',	'2026-01-13',	'2027-01-13',	'2026-01-13',	4,	12,	4704.00,	0.1250,	382.20,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(497,	346,	'221429',	'V901661727',	'RWL',	'2026-01-24',	'2027-01-24',	'2026-01-24',	3,	4,	1438.00,	0.2000,	186.94,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(498,	347,	'143308',	'502380424',	'RWL',	'2026-01-18',	'2027-01-18',	'2026-01-18',	7,	9,	2649.00,	0.2000,	344.37,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(499,	348,	'255682',	'500496225',	'RWL',	'2026-01-10',	'2027-01-10',	'2026-01-10',	7,	9,	544.00,	0.2000,	70.72,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(500,	349,	'255682',	'500248063',	'RWL',	'2026-01-10',	'2027-01-10',	'2026-01-10',	4,	9,	5653.00,	0.1250,	459.31,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(501,	350,	'206779',	'501292533',	'RWL',	'2026-01-18',	'2027-01-18',	'2026-01-18',	3,	9,	8114.00,	0.2000,	1054.82,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(502,	351,	'449521',	'7M7997775H',	'RWL',	'2026-01-27',	'2027-01-27',	'2026-01-27',	7,	3,	3101.00,	0.2000,	403.13,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(503,	352,	'449521',	'7M7997775A',	'RWL',	'2026-01-27',	'2027-01-27',	'2026-01-27',	4,	3,	10547.00,	0.1250,	856.94,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(504,	353,	'472362',	'40291339',	'RWL',	'2026-01-23',	'2027-01-23',	'2026-01-23',	3,	9,	4739.00,	0.2000,	616.07,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(505,	354,	'174085',	'H50000111785',	'RWL',	'2026-01-08',	'2027-01-08',	'2026-01-08',	7,	4,	1537.00,	0.2000,	199.81,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(506,	355,	'699631',	'A000851406',	'RWL',	'2026-01-17',	'2027-01-17',	'2026-01-17',	4,	6,	3066.00,	0.1250,	249.11,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(507,	356,	'236984',	'A10996114PLA',	'RWL',	'2026-01-11',	'2027-01-11',	'2026-01-11',	4,	1,	4072.00,	0.1250,	330.85,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(508,	357,	'236984',	'P96983551HAB',	'RWL',	'2026-01-11',	'2027-01-11',	'2026-01-11',	7,	1,	558.00,	0.2000,	72.54,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(509,	358,	'587462',	'501360923',	'RWL',	'2026-01-02',	'2027-01-02',	'2026-01-02',	3,	3,	3557.00,	0.2000,	462.41,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(510,	359,	'587462',	'704021176',	'RWL',	'2026-01-02',	'2027-01-02',	'2026-01-02',	6,	3,	2000.00,	0.1250,	162.50,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(511,	360,	'204125',	'X321051602',	'RWL',	'2025-07-06',	'2026-01-06',	'2025-07-06',	4,	10,	5507.00,	0.1250,	447.44,	'2025-11',	'2026-01-09',	'2026-01-09',	NULL),
(512,	361,	'204125',	'X321051602',	'RWL',	'2026-01-06',	'2026-07-06',	'2026-01-06',	4,	10,	5373.00,	0.1250,	436.56,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(513,	362,	'113502',	'1574163H01',	'RWL',	'2026-01-04',	'2027-01-04',	'2026-01-04',	7,	2,	1359.00,	0.2000,	176.67,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(514,	363,	'160681',	'502358583',	'RWL',	'2026-01-06',	'2027-01-06',	'2026-01-06',	4,	9,	10786.00,	0.1250,	876.36,	'2026-01',	'2026-01-09',	'2026-01-09',	NULL),
(515,	364,	'422520',	'10039401',	'RWL',	'2025-10-28',	'2026-10-28',	'2025-11-11',	1,	13,	17500.00,	0.1500,	1706.25,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(516,	365,	'957201',	'P97142548HAB',	'NBS',	'2025-11-28',	'2026-11-28',	'2025-11-18',	7,	1,	775.00,	0.2000,	100.75,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(517,	187,	'318810',	'C847443015',	'PCH',	'2025-04-29',	NULL,	'2025-11-15',	3,	4,	5507.00,	0.2000,	715.91,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(518,	366,	'717394',	'10050016',	'RWL',	'2025-10-31',	'2026-10-31',	NULL,	1,	13,	21000.00,	0.1250,	1706.25,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(519,	367,	'785885',	'A97470775PLA',	'NBS',	'2025-11-01',	'2026-11-01',	'2025-11-15',	4,	1,	3221.00,	0.1250,	261.71,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(520,	368,	'785885',	'P97470780HAB',	'NBS',	'2025-11-01',	'2026-11-01',	'2025-11-15',	7,	1,	444.00,	0.2000,	57.72,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(521,	369,	'771991',	'6741289265',	'RWL',	'2025-10-20',	'2026-10-20',	NULL,	4,	1,	1532.00,	0.1250,	124.47,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(522,	370,	'797678',	'4M7934840H',	'RWL',	'2025-11-09',	'2026-11-09',	NULL,	7,	3,	2027.00,	0.2000,	263.51,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(523,	19,	'329611',	'501089509',	'PCH',	'2024-12-17',	NULL,	NULL,	4,	9,	38.37,	0.1250,	3.12,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(524,	371,	'260209',	'501066144',	'RWL',	'2025-11-18',	'2026-11-18',	'2025-11-18',	7,	9,	571.00,	0.2000,	74.23,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(525,	372,	'989660',	'40115269',	'RWL',	'2025-11-20',	'2026-11-20',	'2025-11-20',	3,	9,	1996.00,	0.2000,	259.48,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(526,	134,	'585572',	'7M7998863A',	'PCH',	'2025-04-07',	NULL,	'2025-11-15',	4,	3,	139.00,	0.1250,	11.29,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(527,	373,	'335032',	'502799334',	'NBS',	'2025-11-20',	'2026-11-20',	'2025-11-20',	4,	9,	3607.00,	0.1250,	293.07,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(528,	373,	'335032',	'502799334',	'PCH',	'2025-11-20',	NULL,	'2025-11-20',	4,	9,	2517.00,	0.1250,	204.51,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(529,	222,	'622910',	'A000904160',	'PCH',	'2025-05-13',	NULL,	'2025-11-28',	4,	6,	504.00,	0.1250,	40.95,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(530,	374,	'797693',	'A13240197PLA',	'RWL',	'2025-11-20',	'2026-11-20',	'2025-11-20',	4,	1,	1625.00,	0.1250,	132.03,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(531,	375,	'328930',	'A001136028',	'RWL',	'2025-11-15',	'2026-11-15',	'2026-11-15',	4,	6,	2511.00,	0.1250,	204.02,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(532,	376,	'328930',	'P000645157',	'RWL',	'2025-11-15',	'2026-11-15',	'2025-11-15',	7,	6,	1368.00,	0.2000,	177.84,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(533,	377,	'834202',	'82182953',	'NBS',	'2025-09-08',	'2026-09-08',	'2025-11-18',	3,	1,	8542.00,	0.2000,	1110.46,	'2025-11',	'2026-01-11',	'2026-01-11',	NULL),
(535,	281,	'547678',	'00409789CL01',	'PCH',	'2025-08-01',	NULL,	NULL,	NULL,	17,	25.00,	0.1500,	2.44,	'2026-02',	'2026-01-12',	'2026-01-12',	NULL),
(536,	281,	'547678',	'00409789CL01',	'PCH',	'2025-08-01',	NULL,	NULL,	NULL,	17,	50.00,	0.1500,	4.88,	'2026-01',	'2026-01-12',	'2026-01-12',	NULL);

DROP TABLE IF EXISTS "policy_type";
DROP SEQUENCE IF EXISTS policy_type_id_seq;
CREATE SEQUENCE policy_type_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."policy_type" (
    "id" integer DEFAULT nextval('policy_type_id_seq') NOT NULL,
    "name" character varying(128) NOT NULL,
    "commission_rate" numeric(5,4) NOT NULL,
    "raw_lobs" character varying(512),
    CONSTRAINT "policy_type_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX policy_type_name_key ON public.policy_type USING btree (name);

INSERT INTO "policy_type" ("id", "name", "commission_rate", "raw_lobs") VALUES
(1,	'12.5% Commercial',	0.1250,	NULL),
(2,	'15% Commercial',	0.1500,	NULL),
(3,	'20% Commercial',	0.2000,	NULL),
(4,	'AUTO',	0.1250,	NULL),
(5,	'FLEET',	0.1250,	NULL),
(6,	'Garage',	0.1250,	NULL),
(7,	'HOME',	0.2000,	NULL);

DROP TABLE IF EXISTS "referral";
DROP SEQUENCE IF EXISTS referral_id_seq;
CREATE SEQUENCE referral_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."referral" (
    "id" integer DEFAULT nextval('referral_id_seq') NOT NULL,
    "referrer_customer_code" character varying(10),
    "prospect_name" character varying(256) NOT NULL,
    "prospect_phone" character varying(32),
    "prospect_email" character varying(256),
    "status" character varying(32) NOT NULL,
    "notes" text,
    "created_at" date NOT NULL,
    "updated_at" date NOT NULL,
    "converted_customer_code" character varying(10),
    CONSTRAINT "referral_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_referral_referrer_customer_code ON public.referral USING btree (referrer_customer_code);

CREATE INDEX ix_referral_status ON public.referral USING btree (status);


DROP TABLE IF EXISTS "refresh_tokens";
DROP SEQUENCE IF EXISTS refresh_tokens_id_seq;
CREATE SEQUENCE refresh_tokens_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."refresh_tokens" (
    "id" integer DEFAULT nextval('refresh_tokens_id_seq') NOT NULL,
    "user_id" integer NOT NULL,
    "token_hash" character varying(128) NOT NULL,
    "issued_at" date,
    "expires_at" date,
    "revoked" boolean,
    "replaced_by" integer,
    CONSTRAINT "refresh_tokens_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX refresh_tokens_token_hash_key ON public.refresh_tokens USING btree (token_hash);


DROP TABLE IF EXISTS "roles";
DROP SEQUENCE IF EXISTS roles_id_seq;
CREATE SEQUENCE roles_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."roles" (
    "id" integer DEFAULT nextval('roles_id_seq') NOT NULL,
    "name" character varying(80) NOT NULL,
    "description" character varying(255),
    CONSTRAINT "roles_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX roles_name_key ON public.roles USING btree (name);

INSERT INTO "roles" ("id", "name", "description") VALUES
(1,	'admin',	'Administrator');

DROP TABLE IF EXISTS "roles_users";
CREATE TABLE "public"."roles_users" (
    "user_id" integer NOT NULL,
    "role_id" integer NOT NULL,
    CONSTRAINT "roles_users_pkey" PRIMARY KEY ("user_id", "role_id")
)
WITH (oids = false);

INSERT INTO "roles_users" ("user_id", "role_id") VALUES
(1,	1);

DROP TABLE IF EXISTS "sessions";
DROP SEQUENCE IF EXISTS sessions_id_seq;
CREATE SEQUENCE sessions_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."sessions" (
    "id" integer DEFAULT nextval('sessions_id_seq') NOT NULL,
    "session_id" character varying(255),
    "data" bytea,
    "expiry" timestamp,
    CONSTRAINT "sessions_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX sessions_session_id_key ON public.sessions USING btree (session_id);


DROP TABLE IF EXISTS "system_settings";
DROP SEQUENCE IF EXISTS system_settings_id_seq;
CREATE SEQUENCE system_settings_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."system_settings" (
    "id" integer DEFAULT nextval('system_settings_id_seq') NOT NULL,
    "key" character varying(128) NOT NULL,
    "value" text,
    "value_type" character varying(32) NOT NULL,
    "category" character varying(64) NOT NULL,
    "description" character varying(512),
    "is_editable" boolean NOT NULL,
    "created_at" timestamp,
    "updated_at" timestamp,
    CONSTRAINT "system_settings_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);


DROP TABLE IF EXISTS "tax_bracket";
DROP SEQUENCE IF EXISTS tax_bracket_id_seq;
CREATE SEQUENCE tax_bracket_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."tax_bracket" (
    "id" integer DEFAULT nextval('tax_bracket_id_seq') NOT NULL,
    "year" integer NOT NULL,
    "jurisdiction" character varying(32) NOT NULL,
    "bracket_min" numeric(12,2) NOT NULL,
    "bracket_max" numeric(12,2),
    "rate" numeric(5,4) NOT NULL,
    "basic_personal_amount" numeric(12,2),
    "lowest_rate" numeric(5,4),
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "tax_bracket_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX uq_tax_bracket ON public.tax_bracket USING btree (year, jurisdiction, bracket_min);

CREATE INDEX ix_tax_bracket_year ON public.tax_bracket USING btree (year);


DROP TABLE IF EXISTS "tax_category";
DROP SEQUENCE IF EXISTS tax_category_id_seq;
CREATE SEQUENCE tax_category_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."tax_category" (
    "id" integer DEFAULT nextval('tax_category_id_seq') NOT NULL,
    "value" character varying(64) NOT NULL,
    "label" character varying(256) NOT NULL,
    "category_group" character varying(64),
    "is_active" boolean,
    "display_order" integer,
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "tax_category_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_tax_category_is_active ON public.tax_category USING btree (is_active);

CREATE UNIQUE INDEX ix_tax_category_value ON public.tax_category USING btree (value);

INSERT INTO "tax_category" ("id", "value", "label", "category_group", "is_active", "display_order", "created_at", "updated_at") VALUES
(0,	'',	'None',	NULL,	'1',	0,	'2026-01-06',	'2026-01-06'),
(2,	'advertising',	'T2125 - Advertising',	'T2125',	'1',	1,	'2026-01-06',	'2026-01-06'),
(3,	'meals',	'T2125 - Meals & Entertainment',	'T2125',	'1',	2,	'2026-01-06',	'2026-01-06'),
(4,	'insurance',	'T2125 - Business Insurance',	'T2125',	'1',	3,	'2026-01-06',	'2026-01-06'),
(5,	'interest',	'T2125 - Interest & Bank Charges',	'T2125',	'1',	4,	'2026-01-06',	'2026-01-06'),
(6,	'office',	'T2125 - Office Expenses',	'T2125',	'1',	5,	'2026-01-06',	'2026-01-06'),
(7,	'supplies',	'T2125 - Supplies',	'T2125',	'1',	6,	'2026-01-06',	'2026-01-06'),
(8,	'telephone',	'T2125 - Telephone & Internet',	'T2125',	'1',	7,	'2026-01-06',	'2026-01-06'),
(9,	'travel',	'T2125 - Travel',	'T2125',	'1',	8,	'2026-01-06',	'2026-01-06'),
(10,	'utilities',	'T2125 - Utilities',	'T2125',	'1',	9,	'2026-01-06',	'2026-01-06'),
(11,	'professional',	'T2125 - Professional Fees',	'T2125',	'1',	10,	'2026-01-06',	'2026-01-06'),
(12,	'rent',	'T2125 - Rent',	'T2125',	'1',	11,	'2026-01-06',	'2026-01-06'),
(13,	'other',	'T2125 - Other Business Expense',	'T2125',	'1',	12,	'2026-01-06',	'2026-01-06'),
(14,	'vehicle_fuel',	'Business Vehicle - Fuel (Gasoline, Oil)',	'vehicle',	'1',	13,	'2026-01-06',	'2026-01-06'),
(15,	'vehicle_insurance',	'Business Vehicle - Insurance',	'vehicle',	'1',	14,	'2026-01-06',	'2026-01-06'),
(16,	'vehicle_license',	'Business Vehicle - License & Registration',	'vehicle',	'1',	15,	'2026-01-06',	'2026-01-06'),
(17,	'vehicle_maintenance',	'Business Vehicle - Maintenance & Repairs',	'vehicle',	'1',	16,	'2026-01-06',	'2026-01-06'),
(18,	'vehicle_interest',	'Business Vehicle - Interest on Vehicle Loan',	'vehicle',	'1',	17,	'2026-01-06',	'2026-01-06'),
(19,	'vehicle_lease',	'Business Vehicle - Lease Payments',	'vehicle',	'1',	18,	'2026-01-06',	'2026-01-06'),
(20,	'home_heat',	'Business Use of Home - Heat',	'home',	'1',	19,	'2026-01-06',	'2026-01-06'),
(21,	'home_electricity',	'Business Use of Home - Electricity',	'home',	'1',	20,	'2026-01-06',	'2026-01-06'),
(22,	'home_insurance',	'Business Use of Home - Insurance',	'home',	'1',	21,	'2026-01-06',	'2026-01-06'),
(23,	'home_maintenance',	'Business Use of Home - Maintenance',	'home',	'1',	22,	'2026-01-06',	'2026-01-06'),
(24,	'home_mortgage_interest',	'Business Use of Home - Mortgage Interest',	'home',	'1',	23,	'2026-01-06',	'2026-01-06'),
(25,	'home_property_tax',	'Business Use of Home - Property Tax',	'home',	'1',	24,	'2026-01-06',	'2026-01-06'),
(26,	'home_rent',	'Business Use of Home - Rent',	'home',	'1',	25,	'2026-01-06',	'2026-01-06'),
(27,	'home_other',	'Business Use of Home - Other',	'home',	'1',	26,	'2026-01-06',	'2026-01-06');

DROP TABLE IF EXISTS "tax_profile";
DROP SEQUENCE IF EXISTS tax_profile_id_seq;
CREATE SEQUENCE tax_profile_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."tax_profile" (
    "id" integer DEFAULT nextval('tax_profile_id_seq') NOT NULL,
    "user_id" integer NOT NULL,
    "year" integer NOT NULL,
    "marital_status" character varying(32),
    "spouse_income" numeric(12,2),
    "number_of_children" integer,
    "children_under_7" integer,
    "vehicle_business_percent" numeric(5,2),
    "home_office_business_percent" numeric(5,2),
    "advertising" numeric(12,2),
    "insurance" numeric(12,2),
    "interest_bank_charges" numeric(12,2),
    "professional_fees" numeric(12,2),
    "office_expenses" numeric(12,2),
    "supplies" numeric(12,2),
    "meals_entertainment" numeric(12,2),
    "rent" numeric(12,2),
    "salaries_wages" numeric(12,2),
    "telephone_utilities" numeric(12,2),
    "travel" numeric(12,2),
    "other_expenses" numeric(12,2),
    "cca" numeric(12,2),
    "vehicle_fuel" numeric(12,2),
    "vehicle_license" numeric(12,2),
    "vehicle_maintenance" numeric(12,2),
    "rrsp_contributions" numeric(12,2),
    "childcare_expenses" numeric(12,2),
    "medical_expenses" numeric(12,2),
    "tuition_fees" numeric(12,2),
    "other_income" numeric(12,2),
    "tax_installments_paid" numeric(12,2),
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "tax_profile_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX uq_tax_profile_user_year ON public.tax_profile USING btree (user_id, year);

CREATE INDEX ix_tax_profile_user_id ON public.tax_profile USING btree (user_id);

CREATE INDEX ix_tax_profile_year ON public.tax_profile USING btree (year);

INSERT INTO "tax_profile" ("id", "user_id", "year", "marital_status", "spouse_income", "number_of_children", "children_under_7", "vehicle_business_percent", "home_office_business_percent", "advertising", "insurance", "interest_bank_charges", "professional_fees", "office_expenses", "supplies", "meals_entertainment", "rent", "salaries_wages", "telephone_utilities", "travel", "other_expenses", "cca", "vehicle_fuel", "vehicle_license", "vehicle_maintenance", "rrsp_contributions", "childcare_expenses", "medical_expenses", "tuition_fees", "other_income", "tax_installments_paid", "created_at", "updated_at") VALUES
(1,	1,	2025,	'single',	0.00,	1,	0,	0.00,	0.00,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	NULL,	0.00,	0.00,	0.00,	0.00,	0.00,	0.00,	'2026-01-11',	'2026-01-11'),
(2,	2,	2025,	'single',	0.00,	1,	1,	40.00,	20.00,	2900.00,	0.00,	360.00,	310.00,	0.00,	0.00,	0.00,	0.00,	0.00,	810.00,	0.00,	0.00,	0.00,	1260.00,	0.00,	0.00,	0.00,	2600.00,	0.00,	0.00,	1.00,	5400.00,	'2026-01-11',	'2026-01-15');

DROP TABLE IF EXISTS "todo_items";
DROP SEQUENCE IF EXISTS todo_items_id_seq;
CREATE SEQUENCE todo_items_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."todo_items" (
    "id" integer DEFAULT nextval('todo_items_id_seq') NOT NULL,
    "note" text NOT NULL,
    "description" text,
    "follow_up_date" date,
    "completed" boolean,
    "completed_at" date,
    "reminder_sent" boolean,
    "created_at" date,
    "updated_at" date,
    "priority" character varying(16) NOT NULL,
    "category" character varying(32) NOT NULL,
    "client_customer_code" character varying(6),
    "completed_by" character varying(128),
    CONSTRAINT "todo_items_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE INDEX ix_todo_items_completed ON public.todo_items USING btree (completed);

CREATE INDEX ix_todo_items_category ON public.todo_items USING btree (category);

CREATE INDEX ix_todo_items_client_customer_code ON public.todo_items USING btree (client_customer_code);

CREATE INDEX ix_todo_items_priority ON public.todo_items USING btree (priority);

INSERT INTO "todo_items" ("id", "note", "description", "follow_up_date", "completed", "completed_at", "reminder_sent", "created_at", "updated_at", "priority", "category", "client_customer_code", "completed_by") VALUES
(1,	'Renewal Review',	'Renewal Review',	'2026-01-14',	'1',	NULL,	'0',	'2026-01-10',	'2026-01-16',	'normal',	'renewal',	'436718',	NULL),
(2,	'teset',	'test',	'2025-01-20',	'0',	NULL,	'0',	'2026-01-15',	'2026-01-16',	'low',	'general',	'436718',	NULL);

DROP TABLE IF EXISTS "users";
DROP SEQUENCE IF EXISTS users_id_seq;
CREATE SEQUENCE users_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."users" (
    "id" integer DEFAULT nextval('users_id_seq') NOT NULL,
    "email" character varying(256) NOT NULL,
    "username" character varying(128),
    "password" character varying(255) NOT NULL,
    "active" boolean,
    "confirmed_at" timestamp,
    "fs_uniquifier" character varying(255),
    "is_admin" boolean,
    "created_at" date,
    CONSTRAINT "users_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX users_username_key ON public.users USING btree (username);

CREATE UNIQUE INDEX users_fs_uniquifier_key ON public.users USING btree (fs_uniquifier);

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);

INSERT INTO "users" ("id", "email", "username", "password", "active", "confirmed_at", "fs_uniquifier", "is_admin", "created_at") VALUES
(1,	'kmartel@gmail.com',	NULL,	'$argon2id$v=19$m=65536,t=3,p=4$HAPAeG+NsXau9f5fK4UQIg$wcC5sAksp2GTkrWLT4+TvX4TYy0AqbyLCMWTnM7wbLc',	'1',	NULL,	NULL,	'0',	'2026-01-06'),
(2,	'kmartel@all-risks.com',	'admin',	'$argon2id$v=19$m=65536,t=3,p=4$j6JuBlBKW3hyqe1ZZDJAWQ$Pnb4a0Gmr5xO29MMNS4rbI/NNmC9JhPeROWNwq+dM5E',	'1',	'2026-01-08 14:02:51.347244',	'kmartel@all-risks.com_1767898971.34725',	'0',	'2026-01-08'),
(4,	'new@example.com',	'new',	'$argon2id$v=19$m=65536,t=3,p=4$qZrBeLde5JphJOS2Mtaskw$Mn/+REntCG7X3pu8I6KojauWKWQrQNV7w0CCQkdttB8',	'1',	'2026-01-13 01:11:27.737835',	'new@example.com_1768284687.737836',	'0',	'2026-01-12');

DROP TABLE IF EXISTS "vehicle_expense";
DROP SEQUENCE IF EXISTS vehicle_expense_id_seq;
CREATE SEQUENCE vehicle_expense_id_seq INCREMENT 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1;

CREATE TABLE "public"."vehicle_expense" (
    "id" integer DEFAULT nextval('vehicle_expense_id_seq') NOT NULL,
    "user_id" integer NOT NULL,
    "year" integer NOT NULL,
    "vehicle_description" character varying(256),
    "purchase_date" date,
    "purchase_price" numeric(12,2),
    "sale_date" date,
    "sale_price" numeric(12,2),
    "odometer_start" integer,
    "odometer_end" integer,
    "business_km" integer,
    "personal_km" integer,
    "cca_class" character varying(16),
    "cca_rate" numeric(5,4),
    "ucc_beginning" numeric(12,2),
    "cca_claimed" numeric(12,2),
    "ucc_ending" numeric(12,2),
    "fuel" numeric(12,2),
    "insurance" numeric(12,2),
    "license_registration" numeric(12,2),
    "maintenance_repairs" numeric(12,2),
    "lease_payments" numeric(12,2),
    "loan_interest" numeric(12,2),
    "created_at" date,
    "updated_at" date,
    CONSTRAINT "vehicle_expense_pkey" PRIMARY KEY ("id")
)
WITH (oids = false);

CREATE UNIQUE INDEX uq_vehicle_user_year_desc ON public.vehicle_expense USING btree (user_id, year, vehicle_description);

CREATE INDEX ix_vehicle_expense_year ON public.vehicle_expense USING btree (year);

CREATE INDEX ix_vehicle_expense_user_id ON public.vehicle_expense USING btree (user_id);

INSERT INTO "vehicle_expense" ("id", "user_id", "year", "vehicle_description", "purchase_date", "purchase_price", "sale_date", "sale_price", "odometer_start", "odometer_end", "business_km", "personal_km", "cca_class", "cca_rate", "ucc_beginning", "cca_claimed", "ucc_ending", "fuel", "insurance", "license_registration", "maintenance_repairs", "lease_payments", "loan_interest", "created_at", "updated_at") VALUES
(1,	2,	2025,	'2024 GV70',	NULL,	0.00,	NULL,	0.00,	0,	0,	0,	0,	'10',	0.3000,	0.00,	0.00,	0.00,	0.00,	0.00,	0.00,	0.00,	0.00,	0.00,	'2026-01-11',	'2026-01-11');

ALTER TABLE ONLY "public"."budget" ADD CONSTRAINT "budget_tax_category_id_fkey" FOREIGN KEY (tax_category_id) REFERENCES tax_category(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."budget" ADD CONSTRAINT "budget_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."budget_month" ADD CONSTRAINT "budget_month_budget_id_fkey" FOREIGN KEY (budget_id) REFERENCES budget(id) ON DELETE CASCADE NOT DEFERRABLE;

ALTER TABLE ONLY "public"."client_document" ADD CONSTRAINT "client_document_client_customer_code_fkey" FOREIGN KEY (client_customer_code) REFERENCES client(customer_code) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."client_document" ADD CONSTRAINT "client_document_policy_id_fkey" FOREIGN KEY (policy_id) REFERENCES policy(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."commercial_coverage" ADD CONSTRAINT "commercial_coverage_insurance_company_id_fkey" FOREIGN KEY (insurance_company_id) REFERENCES insurance_company(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."commercial_coverage" ADD CONSTRAINT "commercial_coverage_policy_id_fkey" FOREIGN KEY (policy_id) REFERENCES policy(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."document_generation_log" ADD CONSTRAINT "document_generation_log_document_id_fkey" FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL NOT DEFERRABLE;
ALTER TABLE ONLY "public"."document_generation_log" ADD CONSTRAINT "document_generation_log_template_id_fkey" FOREIGN KEY (template_id) REFERENCES document_templates(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."documents" ADD CONSTRAINT "documents_client_customer_code_fkey" FOREIGN KEY (client_customer_code) REFERENCES client(customer_code) ON DELETE CASCADE NOT DEFERRABLE;
ALTER TABLE ONLY "public"."documents" ADD CONSTRAINT "documents_document_category_id_fkey" FOREIGN KEY (document_category_id) REFERENCES document_categories(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."documents" ADD CONSTRAINT "documents_policy_id_fkey" FOREIGN KEY (policy_id) REFERENCES policy(id) ON DELETE SET NULL NOT DEFERRABLE;
ALTER TABLE ONLY "public"."documents" ADD CONSTRAINT "documents_tax_category_id_fkey" FOREIGN KEY (tax_category_id) REFERENCES tax_category(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."documents" ADD CONSTRAINT "documents_template_id_fkey" FOREIGN KEY (template_id) REFERENCES document_templates(id) ON DELETE SET NULL NOT DEFERRABLE;
ALTER TABLE ONLY "public"."documents" ADD CONSTRAINT "documents_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE NOT DEFERRABLE;

ALTER TABLE ONLY "public"."home_office_expense" ADD CONSTRAINT "home_office_expense_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."home_office_settings" ADD CONSTRAINT "home_office_settings_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."personal_info" ADD CONSTRAINT "personal_info_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."policy" ADD CONSTRAINT "policy_client_customer_code_fkey" FOREIGN KEY (client_customer_code) REFERENCES client(customer_code) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."policy" ADD CONSTRAINT "policy_insurance_company_id_fkey" FOREIGN KEY (insurance_company_id) REFERENCES insurance_company(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."policy" ADD CONSTRAINT "policy_line_of_business_id_fkey" FOREIGN KEY (line_of_business_id) REFERENCES policy_type(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."policy_event" ADD CONSTRAINT "policy_event_client_customer_code_fkey" FOREIGN KEY (client_customer_code) REFERENCES client(customer_code) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."policy_event" ADD CONSTRAINT "policy_event_insurance_company_id_fkey" FOREIGN KEY (insurance_company_id) REFERENCES insurance_company(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."policy_event" ADD CONSTRAINT "policy_event_line_of_business_id_fkey" FOREIGN KEY (line_of_business_id) REFERENCES policy_type(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."policy_event" ADD CONSTRAINT "policy_event_policy_id_fkey" FOREIGN KEY (policy_id) REFERENCES policy(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."referral" ADD CONSTRAINT "referral_converted_customer_code_fkey" FOREIGN KEY (converted_customer_code) REFERENCES client(customer_code) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."referral" ADD CONSTRAINT "referral_referrer_customer_code_fkey" FOREIGN KEY (referrer_customer_code) REFERENCES client(customer_code) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."refresh_tokens" ADD CONSTRAINT "refresh_tokens_replaced_by_fkey" FOREIGN KEY (replaced_by) REFERENCES refresh_tokens(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."refresh_tokens" ADD CONSTRAINT "refresh_tokens_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."roles_users" ADD CONSTRAINT "roles_users_role_id_fkey" FOREIGN KEY (role_id) REFERENCES roles(id) NOT DEFERRABLE;
ALTER TABLE ONLY "public"."roles_users" ADD CONSTRAINT "roles_users_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."tax_profile" ADD CONSTRAINT "tax_profile_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."todo_items" ADD CONSTRAINT "todo_items_client_customer_code_fkey" FOREIGN KEY (client_customer_code) REFERENCES client(customer_code) NOT DEFERRABLE;

ALTER TABLE ONLY "public"."vehicle_expense" ADD CONSTRAINT "vehicle_expense_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) NOT DEFERRABLE;

-- 2026-01-17 15:29:54 UTC
