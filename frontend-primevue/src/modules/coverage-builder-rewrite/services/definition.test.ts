import { describe, expect, it } from "vite-plus/test";
import type { CoverageDefinition, CoverageField, SourceContext } from "./coverageBuilderApi";
import {
  activeFields,
  addressKey,
  addressLines,
  effectiveAnswers,
  formatPostalCode,
  isLocked,
  isSourceContext,
  sourceCaption,
  withoutMemberChoices,
  activeOutput,
  activeRows,
  answerErrors,
  blankDraft,
  cellKey,
  effectiveOptions,
  fieldsOf,
  identityIds,
  includedKey,
  isAnswers,
  isChoiceType,
  move,
  newColumn,
  newField,
  newGroup,
  newRow,
  newSection,
  normalizeDefinition,
} from "./definition";

function form() {
  const definition = blankDraft().definition;
  const section = newSection(),
    group = newGroup();
  const check: CoverageField = {
    ...newField(),
    key: "included",
    label: "Included",
    type: "checkbox" as const,
  };
  const limit = {
    ...newField(),
    key: "limit",
    label: "Limit",
    required: true,
    type: "currency" as const,
    show_when: { field_id: check.id, operator: "equals" as const, value: true },
  };
  group.fields.push(check, limit);
  section.groups.push(group);
  definition.sections.push(section);
  return { definition, check, limit };
}
describe("rewrite answer semantics", () => {
  it("retains hidden answers but excludes them from active output and validation", () => {
    const { definition, check, limit } = form();
    const answers = { [check.id]: false, [limit.id]: 250000 };
    expect(activeOutput(definition, answers)).toEqual({ included: false });
    expect(answerErrors(definition, answers)).toEqual({});
    expect(answers[limit.id]).toBe(250000);
    answers[check.id] = true;
    expect(activeOutput(definition, answers)).toEqual({ included: true, limit: 250000 });
  });
  it("validates only visible fields and accepts zero numeric values", () => {
    const { definition, check, limit } = form();
    expect(answerErrors(definition, { [check.id]: true })).toEqual({
      [limit.id]: "This field is required.",
    });
    expect(answerErrors(definition, { [check.id]: true, [limit.id]: 0 })).toEqual({});
  });
  it("does not let retained answers on hidden controllers activate dependants", () => {
    const { definition, check, limit } = form();
    const third = {
      ...newField(),
      key: "detail",
      show_when: { field_id: limit.id, operator: "truthy" as const },
    };
    definition.sections[0]!.groups[0]!.fields.push(third);
    expect(
      activeFields(definition, { [check.id]: false, [limit.id]: 100 }).map((f) => f.id),
    ).toEqual([check.id]);
  });
  it("does not consider an unanswered checkbox an explicit no", () => {
    const { definition, check, limit } = form();
    limit.show_when.value = false;
    expect(activeFields(definition, {}).map((f) => f.id)).toEqual([check.id]);
    expect(activeFields(definition, { [check.id]: false })).toHaveLength(2);
  });
  it("rejects circular and missing references instead of silently showing fields", () => {
    const { definition, check, limit } = form();
    check.show_when = { field_id: limit.id, operator: "truthy" };
    expect(() => activeFields(definition, {})).toThrow("Circular");
    check.show_when.field_id = "missing";
    expect(() => activeOutput(definition, {})).toThrow("missing field");
  });
  it("uses stable option values rather than labels and rejects removed choices", () => {
    const { definition, check } = form();
    check.type = "select";
    check.options = [{ id: crypto.randomUUID(), label: "Included", value: "yes" }];
    expect(answerErrors(definition, { [check.id]: "old" })[check.id]).toBe(
      "Choose a current option.",
    );
    expect(activeOutput(definition, { [check.id]: "yes" })).toEqual({ included: "yes" });
  });
  it("treats radio fields as single-choice controllers with the same value rules as select", () => {
    const { definition, check, limit } = form();
    check.type = "radio";
    check.required = true;
    check.options = [
      { id: crypto.randomUUID(), label: "Frame", value: "frame" },
      { id: crypto.randomUUID(), label: "Masonry", value: "masonry" },
    ];
    (limit as CoverageField).show_when = {
      field_id: check.id,
      operator: "equals",
      value: "masonry",
    };
    expect(answerErrors(definition, {})[check.id]).toBe("This field is required.");
    expect(answerErrors(definition, { [check.id]: "steel" })[check.id]).toBe(
      "Choose a current option.",
    );
    expect(activeOutput(definition, { [check.id]: "frame", [limit.id]: 5 })).toEqual({
      included: "frame",
    });
    expect(activeOutput(definition, { [check.id]: "masonry", [limit.id]: 5 })).toEqual({
      included: "masonry",
      limit: 5,
    });
    expect(isChoiceType("radio") && isChoiceType("select") && !isChoiceType("checkbox")).toBe(true);
  });
  it("keeps stable field identities and answers across group reordering and label edits", () => {
    const { definition, check, limit } = form();
    const original = fieldsOf(definition).map((f) => f.id);
    const group = definition.sections[0]!.groups[0]!;
    move(group.fields, 1, -1);
    limit.label = "Replacement value";
    expect(fieldsOf(definition).map((f) => f.id)).toEqual(original.reverse());
    expect(activeOutput(definition, { [check.id]: true, [limit.id]: 123 })).toEqual({
      included: true,
      limit: 123,
    });
  });
  it("accepts only flat primitive answer maps for preview messaging", () => {
    expect(isAnswers({ a: true, b: null, c: 0, d: "value" })).toBe(true);
    expect(isAnswers({ a: { nested: true } })).toBe(false);
    expect(isAnswers([true])).toBe(false);
    expect(isAnswers({ a: Infinity })).toBe(false);
  });
});

function tableForm() {
  const definition = blankDraft().definition;
  const section = newSection(),
    fieldsGroup = newGroup(),
    tableGroup = newGroup("table");
  const hasPool: CoverageField = {
    ...newField(),
    key: "has_pool",
    label: "Pool",
    type: "checkbox" as const,
  };
  fieldsGroup.fields.push(hasPool);
  const table = tableGroup.table!;
  const [deductible, limit] = table.columns as [
    ReturnType<typeof newColumn>,
    ReturnType<typeof newColumn>,
  ];
  const form = newColumn("Form", "form", "select");
  form.options = [{ id: crypto.randomUUID(), label: "Broad", value: "broad" }];
  table.columns.push(form);
  const water = { ...newRow(), key: "water", label: "Water damage", required: true };
  const pool = {
    ...newRow(),
    key: "pool",
    label: "Pool liability",
    na_column_ids: [deductible.id],
    show_when: { field_id: hasPool.id, operator: "equals" as const, value: true },
  };
  table.rows.push(water, pool);
  section.groups.push(fieldsGroup, tableGroup);
  definition.sections.push(section);
  return { definition, table, hasPool, deductible, limit, form, water, pool };
}
describe("rewrite coverage tables", () => {
  it("outputs one object per row and omits declined, N/A and hidden values", () => {
    const { definition, hasPool, deductible, limit, water, pool } = tableForm();
    const answers = {
      [hasPool.id]: false,
      [includedKey(water.id)]: true,
      [cellKey(water.id, deductible.id)]: 1000,
      [cellKey(water.id, limit.id)]: 50000,
      [includedKey(pool.id)]: true,
      [cellKey(pool.id, deductible.id)]: 99,
      [cellKey(pool.id, limit.id)]: 1000000,
    };
    expect(activeOutput(definition, answers)).toEqual({
      has_pool: false,
      water: { included: true, deductible: 1000, limit: 50000 },
    });
    answers[hasPool.id] = true;
    answers[includedKey(water.id)] = false;
    expect(activeOutput(definition, answers)).toEqual({
      has_pool: true,
      water: { included: false },
      pool: { included: true, limit: 1000000 },
    });
    expect(answers[cellKey(water.id, deductible.id)]).toBe(1000);
  });
  it("requires applicable cells only while a row is visible and included", () => {
    const { definition, hasPool, deductible, limit, form, water, pool } = tableForm();
    expect(answerErrors(definition, {})).toEqual({});
    const errors = answerErrors(definition, { [includedKey(water.id)]: true });
    expect(errors).toEqual({
      [cellKey(water.id, deductible.id)]: "Required.",
      [cellKey(water.id, limit.id)]: "Required.",
      [cellKey(water.id, form.id)]: "Required.",
    });
    pool.required = true;
    const poolErrors = answerErrors(definition, {
      [hasPool.id]: true,
      [includedKey(pool.id)]: true,
    });
    expect(poolErrors[cellKey(pool.id, deductible.id)]).toBeUndefined();
    expect(poolErrors[cellKey(pool.id, limit.id)]).toBe("Required.");
  });
  it("uses row option overrides and rejects stale or non-numeric cells", () => {
    const { definition, table, form, water } = tableForm();
    table.included_column = false;
    water.required = false;
    water.option_overrides = [
      {
        column_id: form.id,
        options: [{ id: crypto.randomUUID(), label: "Named perils", value: "named" }],
      },
    ];
    expect(effectiveOptions(water, form).map((option) => option.value)).toEqual(["named"]);
    expect(
      answerErrors(definition, {
        [cellKey(water.id, form.id)]: "broad",
        [cellKey(water.id, table.columns[0]!.id)]: "1000",
      }),
    ).toEqual({
      [cellKey(water.id, form.id)]: "Choose a current option.",
      [cellKey(water.id, table.columns[0]!.id)]: "Enter a valid number.",
    });
    expect(activeOutput(definition, { [cellKey(water.id, form.id)]: "named" })).toEqual({
      water: { form: "named" },
    });
  });
  it("shows conditional rows only when their visible controller matches", () => {
    const { definition, hasPool, water, pool } = tableForm();
    expect([...activeRows(definition, {})]).toEqual([water.id]);
    expect([...activeRows(definition, { [hasPool.id]: true })]).toEqual([water.id, pool.id]);
    pool.show_when!.field_id = "missing";
    expect(() => activeRows(definition, {}, [])).toThrow("missing field");
  });
  it("collects immutable identities from fields, columns, rows and row options", () => {
    const { definition, table, hasPool, form, water } = tableForm();
    water.option_overrides = [
      { column_id: form.id, options: [{ id: "override-option", label: "A", value: "a" }] },
    ];
    const { identities, options } = identityIds(definition);
    expect(identities).toEqual(
      new Set([hasPool.id, ...table.columns.map((c) => c.id), ...table.rows.map((r) => r.id)]),
    );
    expect(options).toEqual(new Set([form.options[0]!.id, "override-option"]));
  });
  it("fills tone and kind defaults on drafts saved before tables existed", () => {
    const legacy = {
      schema_version: 1,
      layout: "compact",
      sections: [{ id: "s", title: "", columns: 1, groups: [{ id: "g", title: "", column: 1 }] }],
    } as unknown as CoverageDefinition;
    const group = normalizeDefinition(legacy).sections[0]!.groups[0]!;
    expect(group).toMatchObject({ tone: "neutral", kind: "fields", fields: [] });
  });
  it("defaults radio layout on fields saved before radio buttons existed", () => {
    const { definition, check } = form();
    delete (check as Partial<CoverageField>).radio_layout;
    normalizeDefinition(definition);
    expect(check.radio_layout).toBe("horizontal");
    expect(newField().radio_layout).toBe("horizontal");
  });
});

function sourceForm() {
  const definition = blankDraft().definition;
  const section = newSection(),
    group = newGroup();
  const field = (patch: Partial<CoverageField>): CoverageField => ({ ...newField(), ...patch });
  const picker = field({ key: "insured", label: "Insured", type: "member" });
  const mailing = field({
    key: "mailing",
    label: "Mailing address",
    type: "address",
    required: true,
    source: { entity: "account", attribute: "address", picker_field_id: null, address_type: null },
  });
  const memberName = field({
    key: "insured_name",
    label: "Insured name",
    required: true,
    source: { entity: "member", attribute: "name", picker_field_id: picker.id, address_type: null },
  });
  const risk = field({
    key: "risk",
    label: "Risk address",
    type: "address",
    required: true,
    address_line2: false,
    default_province: "ON",
  });
  const ontarioOnly = field({
    key: "ontario_only",
    label: "Ontario only",
    show_when: { field_id: risk.id, operator: "equals", value: "ON" },
  });
  const riskEntered = field({
    key: "risk_entered",
    label: "Risk entered",
    show_when: { field_id: risk.id, operator: "truthy" },
  });
  const noMember = field({
    key: "no_member",
    label: "No member",
    show_when: { field_id: picker.id, operator: "falsy" },
  });
  group.fields.push(picker, mailing, memberName, risk, ontarioOnly, riskEntered, noMember);
  section.groups.push(group);
  definition.sections.push(section);
  const context: SourceContext = {
    account: {
      customer_code: "123456",
      name: "Doe Household",
      phone: null,
      email: "home@example.com",
      address: {
        address1: "1 Main St",
        address2: null,
        city: "Ottawa",
        province: "ON",
        postal_code: null,
      },
    },
    members: [
      {
        id: 7,
        name: "John Doe",
        first_name: "John",
        last_name: "Doe",
        company_name: null,
        date_of_birth: "1980-02-03",
        relationship: null,
        member_type: "insured",
        is_primary: true,
        phone: null,
        email: null,
        addresses: { primary: null, mailing: null, home: null, billing: null },
      },
      {
        id: 8,
        name: "Jane Doe",
        first_name: "Jane",
        last_name: "Doe",
        company_name: null,
        date_of_birth: null,
        relationship: "Spouse",
        member_type: "insured",
        is_primary: false,
        phone: null,
        email: null,
        addresses: { primary: null, mailing: null, home: null, billing: null },
      },
    ],
    primary_insured_id: 7,
  };
  return {
    definition,
    picker,
    mailing,
    memberName,
    risk,
    ontarioOnly,
    riskEntered,
    noMember,
    context,
  };
}

describe("rewrite address and locked fields", () => {
  it("resolves picker defaults, province defaults and locked values without touching raw answers", () => {
    const { definition, picker, mailing, memberName, risk, context } = sourceForm();
    const raw = { [memberName.id]: "Typed over", [addressKey(mailing.id, "city")]: "Typed" };
    const answers = effectiveAnswers(definition, raw, context);
    expect(raw).toEqual({
      [memberName.id]: "Typed over",
      [addressKey(mailing.id, "city")]: "Typed",
    });
    expect(answers).toMatchObject({
      [picker.id]: 7,
      [memberName.id]: "John Doe",
      [addressKey(mailing.id, "address1")]: "1 Main St",
      [addressKey(mailing.id, "city")]: "Ottawa",
      [addressKey(mailing.id, "province")]: "ON",
      [addressKey(risk.id, "province")]: "ON",
    });
    expect(addressKey(mailing.id, "postal_code") in answers).toBe(false);
    expect(effectiveAnswers(definition, { [picker.id]: 8 }, context)[memberName.id]).toBe(
      "Jane Doe",
    );
    const cleared = effectiveAnswers(definition, { [picker.id]: null }, context);
    expect(cleared[picker.id]).toBeNull();
    expect(memberName.id in cleared).toBe(false);
    picker.member_default = "none";
    expect(picker.id in effectiveAnswers(definition, {}, context)).toBe(false);
    expect(effectiveAnswers(definition, {}, null)).toEqual({
      [addressKey(risk.id, "province")]: "ON",
    });
  });
  it("locks a field only while its source reads the field's own type", () => {
    const { mailing, memberName } = sourceForm();
    expect(isLocked(mailing) && isLocked(memberName)).toBe(true);
    expect(isLocked({ ...memberName, type: "date" })).toBe(false);
    expect(isLocked({ ...memberName, source: null })).toBe(false);
  });
  it("evaluates address province, address answered and member chosen conditions", () => {
    const { definition, picker, risk, ontarioOnly, riskEntered, noMember, context } = sourceForm();
    const visible = (raw: Record<string, string | number | null>) =>
      activeFields(definition, effectiveAnswers(definition, raw, context)).map((field) => field.id);
    expect(visible({})).toContain(ontarioOnly.id);
    expect(visible({})).not.toContain(riskEntered.id);
    expect(visible({})).not.toContain(noMember.id);
    expect(visible({ [addressKey(risk.id, "province")]: "QC" })).not.toContain(ontarioOnly.id);
    expect(visible({ [addressKey(risk.id, "city")]: "Ottawa" })).toContain(riskEntered.id);
    expect(visible({ [picker.id]: null })).toContain(noMember.id);
  });
  it("outputs complete address objects and locked values", () => {
    const { definition, risk, context } = sourceForm();
    const output = activeOutput(
      definition,
      {
        [addressKey(risk.id, "address1")]: " 9 Side Rd ",
        [addressKey(risk.id, "address2")]: "Unit 2",
        [addressKey(risk.id, "city")]: "Kingston",
        [addressKey(risk.id, "postal_code")]: "k7l3n6",
      },
      context,
    );
    expect(output).toMatchObject({
      insured: 7,
      insured_name: "John Doe",
      mailing: {
        address1: "1 Main St",
        address2: null,
        city: "Ottawa",
        province: "ON",
        postal_code: null,
      },
      risk: {
        address1: "9 Side Rd",
        address2: null,
        city: "Kingston",
        province: "ON",
        postal_code: "K7L 3N6",
      },
    });
    expect("risk" in activeOutput(definition, {}, context)).toBe(false);
  });
  it("explains address, locked and member errors", () => {
    const { definition, picker, mailing, memberName, risk, context } = sourceForm();
    expect(answerErrors(definition, {}, context)).toEqual({
      [mailing.id]: "The account has no postal code on file. Update the account.",
      [addressKey(risk.id, "address1")]: "Enter the street address.",
      [addressKey(risk.id, "city")]: "Enter the city.",
      [addressKey(risk.id, "postal_code")]: "Enter the postal code.",
    });
    const errors = answerErrors(
      definition,
      {
        [picker.id]: null,
        [addressKey(risk.id, "address1")]: "9 Side Rd",
        [addressKey(risk.id, "city")]: "Kingston",
        [addressKey(risk.id, "province")]: null,
        [addressKey(risk.id, "postal_code")]: "12345",
      },
      context,
    );
    expect(errors[memberName.id]).toBe("Choose a member in Insured.");
    expect(errors[addressKey(risk.id, "province")]).toBe("Choose a province.");
    expect(errors[addressKey(risk.id, "postal_code")]).toBe("Enter a postal code like A1A 1A1.");
    risk.required = false;
    expect(answerErrors(definition, { [picker.id]: 99 }, context)[picker.id]).toBe(
      "Choose a member on this account.",
    );
    expect(answerErrors(definition, {}, null)[mailing.id]).toBe(
      "Load an account to fill this field.",
    );
    picker.required = true;
    expect(answerErrors(definition, {}, null)[picker.id]).toBe(
      "Load an account to choose a member.",
    );
    expect(answerErrors(definition, { [picker.id]: null }, context)[picker.id]).toBe(
      "This field is required.",
    );
    picker.required = false;
    context.account.address = {
      address1: null,
      address2: null,
      city: null,
      province: null,
      postal_code: null,
    };
    expect(answerErrors(definition, {}, context)[mailing.id]).toBe(
      "The account has no address on file. Update the account.",
    );
  });
  it("captions sources, resets member choices and validates context messages", () => {
    const { definition, picker, mailing, memberName, risk } = sourceForm();
    expect(sourceCaption(mailing, definition)).toBe("From account · Address");
    expect(sourceCaption(memberName, definition)).toBe("From Insured · Full or company name");
    memberName.source = { ...memberName.source!, attribute: "address", address_type: "home" };
    expect(sourceCaption(memberName, definition)).toBe("From Insured · Home address");
    expect(sourceCaption(risk, definition)).toBe("");
    expect(withoutMemberChoices(definition, { [picker.id]: 8, other: "kept" })).toEqual({
      other: "kept",
    });
    expect(formatPostalCode(" k1a0b1 ")).toBe("K1A 0B1");
    expect(formatPostalCode("90210")).toBe("90210");
    expect(
      addressLines({
        address1: "1 Main St",
        address2: "Unit 4",
        city: "Ottawa",
        province: "ON",
        postal_code: "K1A 0B1",
      }),
    ).toEqual(["1 Main St", "Unit 4", "Ottawa, ON K1A 0B1"]);
    expect(
      addressLines({
        address1: null,
        address2: null,
        city: null,
        province: "QC",
        postal_code: null,
      }),
    ).toEqual(["QC"]);
    expect(isSourceContext(sourceForm().context)).toBe(true);
    expect(isSourceContext({ account: {}, members: "x" })).toBe(false);
  });
  it("defaults address and member properties on fields saved before they existed", () => {
    const { definition, risk } = sourceForm();
    const legacy = risk as Partial<CoverageField>;
    delete legacy.address_line2;
    delete legacy.default_province;
    delete legacy.member_default;
    delete legacy.source;
    normalizeDefinition(definition);
    expect(risk).toMatchObject({
      address_line2: true,
      default_province: null,
      member_default: "primary_insured",
      source: null,
    });
  });
});
