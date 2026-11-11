import { describe, expect, it } from "vite-plus/test";
import type {
  Answers,
  CoverageDefinition,
  CoverageField,
  SourceContext,
} from "./coverageBuilderApi";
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
  fieldLines,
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
  addRepeatItem,
  allowedControllers,
  itemFieldId,
  itemNoun,
  itemsKey,
  itemTitle,
  newRowInput,
  operatorChoices,
  removeRepeatItem,
  repeatItems,
  ruleFits,
  scopeProblem,
  topFieldsOf,
  withOperator,
  useRowLayout,
} from "./definition";

describe("row layout", () => {
  it("packs equal cells with full lines, explicit breaks and no answer-dependent positions", () => {
    const fields = Array.from({ length: 7 }, () => newField());
    fields[1]!.cell_span = 2;
    fields[3]!.new_line = true;
    fields[4]!.cell_span = "full";
    fields[5]!.type = "spacer";
    expect(
      fieldLines(fields, 4, "rows").map((line) =>
        line.map((cell) => [fields.indexOf(cell.field), cell.start, cell.span]),
      ),
    ).toEqual([
      [
        [0, 1, 1],
        [1, 2, 2],
        [2, 4, 1],
      ],
      [[3, 1, 1]],
      [[4, 1, 4]],
      [
        [5, 1, 1],
        [6, 2, 1],
      ],
    ]);
  });
  it("converts legacy columns by pairing rows without changing field identities or output", () => {
    const group = newGroup();
    delete group.field_layout;
    group.field_columns = 2;
    const left = { ...newField(), key: "left", label: "Left" };
    const right = { ...newField(), column: 2 as const, key: "right", label: "Right" };
    const second = { ...newField(), column: 2 as const, key: "second", label: "Second" };
    group.fields = [left, right, second];
    const before = fieldLines(group.fields, 2, group.field_layout).map((line) =>
      line.map(({ field, start }) => [field.id, start]),
    );
    expect(useRowLayout(group)).toBe(true);
    expect(group.field_layout).toBe("rows");
    const after = fieldLines(group.fields, 2, group.field_layout).map((line) =>
      line
        .filter(({ field }) => field.type !== "spacer")
        .map(({ field, start }) => [field.id, start]),
    );
    expect(after).toEqual(before);
    const section = newSection();
    section.groups = [group];
    const definition = blankDraft().definition;
    definition.sections = [section];
    expect(activeOutput(definition, { [left.id]: "a", [right.id]: "b", [second.id]: "c" })).toEqual(
      { left: "a", right: "b", second: "c" },
    );
    const snapshot = structuredClone(group);
    expect(useRowLayout(group)).toBe(true);
    expect(group).toEqual(snapshot);
  });
});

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
  it("uses each row's Included setting and ignores retained flags on rows without a checkbox", () => {
    const { definition, table, hasPool, deductible, limit, water, pool } = tableForm();
    water.included_checkbox = false;
    pool.included_checkbox = true;
    const answers = {
      [hasPool.id]: true,
      [includedKey(water.id)]: false,
      [cellKey(water.id, deductible.id)]: 1000,
      [cellKey(water.id, limit.id)]: 50000,
      [includedKey(pool.id)]: false,
      [cellKey(pool.id, limit.id)]: 1000000,
    };
    for (const defaultIncluded of [true, false]) {
      table.included_column = defaultIncluded;
      expect(activeOutput(definition, answers)).toEqual({
        has_pool: true,
        water: { deductible: 1000, limit: 50000 },
        pool: { included: false },
      });
      expect(answerErrors(definition, {})).toHaveProperty(
        cellKey(water.id, deductible.id),
        "Required.",
      );
    }
    answers[includedKey(pool.id)] = true;
    expect(activeOutput(definition, answers).pool).toEqual({ included: true, limit: 1000000 });
  });
  it("omits blank rows from output, validation, active coverage and published identities", () => {
    const { definition, table, water, deductible } = tableForm();
    const spacer = newRow("spacer");
    table.rows.splice(1, 0, spacer);
    const answers = {
      [includedKey(spacer.id)]: true,
      [cellKey(spacer.id, deductible.id)]: "not a number",
      [includedKey(water.id)]: false,
    };
    expect(activeRows(definition, answers).has(spacer.id)).toBe(false);
    expect(activeOutput(definition, answers)).toEqual({ water: { included: false } });
    expect(answerErrors(definition, answers)).toEqual({});
    expect(identityIds(definition).identities.has(spacer.id)).toBe(false);
  });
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
  it("defaults number grouping off for new fields and older field, column and row inputs", () => {
    const { definition, check } = form();
    delete (check as Partial<CoverageField>).use_grouping;
    const tableGroup = newGroup("table");
    const table = tableGroup.table!;
    const column = table.columns[0]!;
    delete (column as Partial<typeof column>).use_grouping;
    const row = newRow();
    const input = newRowInput();
    delete (input as Partial<typeof input>).use_grouping;
    row.inputs.push(input);
    table.rows.push(row);
    definition.sections[0]!.groups.push(tableGroup);

    normalizeDefinition(definition);

    expect(check.use_grouping).toBe(false);
    expect(column.use_grouping).toBe(false);
    expect(input.use_grouping).toBe(false);
    expect(newField().use_grouping).toBe(false);
    expect(newColumn().use_grouping).toBe(false);
    expect(newRowInput().use_grouping).toBe(false);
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
  it("uses frozen locked values instead of re-resolving account and member sources", () => {
    const { definition, mailing, memberName, context } = sourceForm();
    const frozen = {
      [memberName.id]: "Saved member name",
      [mailing.id]: null,
      [addressKey(mailing.id, "address1")]: "Saved street",
      [addressKey(mailing.id, "city")]: null,
    };
    const answers = effectiveAnswers(definition, {}, context, frozen);
    expect(answers[memberName.id]).toBe("Saved member name");
    expect(answers[addressKey(mailing.id, "address1")]).toBe("Saved street");
    expect(addressKey(mailing.id, "city") in answers).toBe(false);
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

const option = (value: string) => ({ id: crypto.randomUUID(), label: value, value });
function vehicleForm() {
  const definition = blankDraft().definition;
  const section = newSection(),
    policy = newGroup(),
    vehicles = newGroup("repeat");
  const commercial: CoverageField = {
    ...newField(),
    key: "commercial",
    label: "Commercial",
    type: "checkbox",
  };
  const year: CoverageField = { ...newField(), key: "year", label: "Year", type: "number" };
  const make: CoverageField = { ...newField(), key: "make", label: "Make" };
  const leased: CoverageField = { ...newField(), key: "leased", label: "Leased", type: "checkbox" };
  const lessor: CoverageField = {
    ...newField(),
    key: "lessor",
    label: "Lessor",
    required: true,
    show_when: { field_id: leased.id, operator: "equals", value: true },
  };
  const usage: CoverageField = {
    ...newField(),
    key: "usage",
    label: "Business use",
    show_when: { field_id: commercial.id, operator: "equals", value: true },
  };
  policy.fields.push(commercial);
  vehicles.fields.push(year, make, leased, lessor, usage);
  vehicles.repeat = {
    ...vehicles.repeat!,
    key: "vehicles",
    item_label: "Vehicle",
    min_items: 1,
    max_items: 2,
    title_field_ids: [year.id, make.id],
  };
  section.groups.push(policy, vehicles);
  definition.sections.push(section);
  return { definition, policy, vehicles, commercial, year, make, leased, lessor, usage };
}
describe("rewrite repeating groups", () => {
  it("starts with the minimum items and outputs one record per item", () => {
    const { definition, vehicles, year, make, leased, lessor } = vehicleForm();
    const first = `${vehicles.id}-item-1`;
    expect(repeatItems(vehicles, {})).toEqual([first]);
    const answers = addRepeatItem(vehicles, {
      [itemFieldId(first, year.id)]: 2019,
      [itemFieldId(first, make.id)]: "Honda",
      // A same-group rule reads this item's own answers, so item 1 keeps the lessor hidden.
      [itemFieldId(first, lessor.id)]: "Ignored",
    });
    const second = repeatItems(vehicles, answers)[1]!;
    answers[itemFieldId(second, leased.id)] = true;
    answers[itemFieldId(second, lessor.id)] = "Bank";
    expect(activeOutput(definition, answers)).toEqual({
      vehicles: [
        { year: 2019, make: "Honda" },
        { leased: true, lessor: "Bank" },
      ],
    });
    expect(itemTitle(vehicles, first, 0, answers)).toBe("Vehicle 1 · 2019 Honda");
    expect(itemTitle(vehicles, second, 1, answers)).toBe("Vehicle 2");
  });
  it("lets item fields follow top-level controllers", () => {
    const { definition, vehicles, commercial, usage } = vehicleForm();
    const item = `${vehicles.id}-item-1`;
    const answers: Answers = { [itemFieldId(item, usage.id)]: "Deliveries" };
    expect(activeOutput(definition, answers)).toEqual({ vehicles: [{}] });
    answers[commercial.id] = true;
    expect(activeOutput(definition, answers)).toEqual({
      commercial: true,
      vehicles: [{ usage: "Deliveries" }],
    });
  });
  it("validates each item and the item count", () => {
    const { definition, vehicles, leased, lessor } = vehicleForm();
    const first = `${vehicles.id}-item-1`;
    expect(answerErrors(definition, { [itemFieldId(first, leased.id)]: true })).toEqual({
      [itemFieldId(first, lessor.id)]: "This field is required.",
    });
    expect(answerErrors(definition, { [itemsKey(vehicles.id)]: [] })).toEqual({
      [itemsKey(vehicles.id)]: "Add at least 1 vehicle.",
    });
    expect(answerErrors(definition, { [itemsKey(vehicles.id)]: ["a", "b", "c"] })).toEqual({
      [itemsKey(vehicles.id)]: "Keep at most 2 vehicles.",
    });
  });
  it("drops a removed item's answers", () => {
    const { vehicles, make } = vehicleForm();
    const first = `${vehicles.id}-item-1`;
    const answers = addRepeatItem(vehicles, { [itemFieldId(first, make.id)]: "Honda" });
    const second = repeatItems(vehicles, answers)[1]!;
    answers[itemFieldId(second, make.id)] = "Ford";
    expect(removeRepeatItem(vehicles, answers, first)).toEqual({
      [itemsKey(vehicles.id)]: [second],
      [itemFieldId(second, make.id)]: "Ford",
    });
  });
  it("scopes controllers to top-level fields and the owner's own group", () => {
    const { definition, policy, commercial, year, make, lessor, usage } = vehicleForm();
    const spacer: CoverageField = { ...newField(), type: "spacer" };
    policy.fields.push(spacer);
    expect(allowedControllers(definition, lessor.id).map((field) => field.key)).toEqual([
      "commercial",
      "year",
      "make",
      "leased",
      "usage",
    ]);
    expect(allowedControllers(definition, commercial.id)).toEqual([]);
    expect(topFieldsOf(definition)).toEqual([commercial, spacer]);
    expect(scopeProblem(definition)).toBe("");
    commercial.show_when = { field_id: year.id, operator: "truthy" };
    expect(scopeProblem(definition)).toBe("rule");
    delete commercial.show_when;
    make.source = {
      entity: "member",
      attribute: "first_name",
      picker_field_id: usage.id,
      address_type: null,
    };
    policy.fields.push({ ...make, id: crypto.randomUUID(), source: make.source });
    expect(scopeProblem(definition)).toBe("picker");
  });
  it("pluralizes item names and keeps acronyms", () => {
    expect(itemNoun("Vehicle", 1)).toBe("vehicle");
    expect(itemNoun("Vehicle", 2)).toBe("vehicles");
    expect(itemNoun("Property", 3)).toBe("properties");
    expect(itemNoun("Boat Shed", 2)).toBe("boat sheds");
    expect(itemNoun("ATV", 2)).toBe("ATVs");
    expect(itemNoun("  ", 2)).toBe("items");
  });
});
describe("rewrite builder controls", () => {
  function controls() {
    const definition = blankDraft().definition;
    const section = newSection(),
      group = newGroup();
    const features: CoverageField = {
      ...newField(),
      key: "features",
      label: "Protection",
      type: "checkbox_group",
      required: true,
      options: [option("alarm"), option("sprinkler")],
    };
    const monitor: CoverageField = {
      ...newField(),
      key: "monitor",
      label: "Alarm company",
      show_when: { field_id: features.id, operator: "contains", value: "alarm" },
    };
    const spacer: CoverageField = { ...newField(), type: "spacer" };
    group.fields.push(features, spacer, monitor);
    section.groups.push(group);
    definition.sections.push(section);
    return { definition, features, monitor, spacer };
  }
  it("answers checkbox groups with option lists and checks included options", () => {
    const { definition, features, monitor } = controls();
    expect(answerErrors(definition, {})).toEqual({
      [features.id]: "Choose at least one option.",
    });
    expect(answerErrors(definition, { [features.id]: ["gone"] })).toEqual({
      [features.id]: "Choose current options.",
    });
    const answers = { [features.id]: ["sprinkler"], [monitor.id]: "Acme" };
    expect(activeOutput(definition, answers)).toEqual({ features: ["sprinkler"] });
    answers[features.id] = ["alarm", "sprinkler"];
    expect(activeOutput(definition, answers)).toEqual({
      features: ["alarm", "sprinkler"],
      monitor: "Acme",
    });
    monitor.show_when = { field_id: features.id, operator: "not_contains", value: "alarm" };
    expect(activeOutput(definition, answers)).toEqual({ features: ["alarm", "sprinkler"] });
    monitor.show_when = { field_id: features.id, operator: "falsy" };
    expect(activeOutput(definition, {})).toEqual({});
    expect(activeOutput(definition, { [features.id]: [], [monitor.id]: "x" })).toEqual({
      features: [],
      monitor: "x",
    });
    expect(answerErrors(definition, { [monitor.id]: ["a"] })[monitor.id]).toBeUndefined();
  });
  it("rejects lists on single-value fields", () => {
    const { definition, features, monitor } = controls();
    expect(answerErrors(definition, { [features.id]: ["alarm"], [monitor.id]: ["a"] })).toEqual({
      [monitor.id]: "Enter a single value.",
    });
  });
  it("leaves blank rows out of output, validation, identities and controllers", () => {
    const { definition, features, monitor, spacer } = controls();
    expect(activeOutput(definition, { [features.id]: ["alarm"], [spacer.id]: "x" })).toEqual({
      features: ["alarm"],
    });
    expect(identityIds(definition).identities.has(spacer.id)).toBe(false);
    expect(allowedControllers(definition, monitor.id)).toEqual([features]);
  });
  it("treats labels as visible content, never answers or rule controllers", () => {
    const { definition, features, monitor } = controls();
    const label: CoverageField = {
      ...newField(),
      type: "label",
      label: "Building details",
      key: "ignored",
      required: true,
    };
    definition.sections[0]!.groups[0]!.fields.push(label);
    const answers = { [features.id]: ["alarm"], [label.id]: "Must not become output" };
    expect(activeFields(definition, effectiveAnswers(definition, answers))).toContainEqual(label);
    expect(activeOutput(definition, answers)).toEqual({ features: ["alarm"] });
    expect(answerErrors(definition, { [features.id]: ["alarm"] })).toEqual({});
    expect(identityIds(definition).identities.has(label.id)).toBe(false);
    expect(allowedControllers(definition, monitor.id)).toEqual([features]);
    expect(ruleFits({ field_id: label.id, operator: "truthy" }, label)).toBe(false);
  });
  it("offers operators that fit the controller and checks rules after type changes", () => {
    const { features, monitor } = controls();
    expect(operatorChoices(features).map((choice) => choice.value)).toEqual([
      "contains",
      "not_contains",
      "truthy",
      "falsy",
    ]);
    const rule = monitor.show_when!;
    expect(ruleFits(rule, features)).toBe(true);
    expect(ruleFits(rule, { ...features, type: "select" })).toBe(false);
    expect(ruleFits(rule, { ...features, type: "spacer" })).toBe(false);
    expect(ruleFits({ ...rule, operator: "truthy" }, { ...features, type: "text" })).toBe(true);
    expect(
      ruleFits({ ...rule, operator: "equals", value: true }, { ...features, type: "text" }),
    ).toBe(false);
    expect(
      ruleFits({ ...rule, operator: "equals", value: "ON" }, { ...features, type: "address" }),
    ).toBe(true);
    expect(withOperator(rule, "truthy", features)).toEqual({
      field_id: features.id,
      operator: "truthy",
    });
    expect(
      withOperator({ field_id: features.id, operator: "truthy" }, "contains", features),
    ).toEqual({ field_id: features.id, operator: "contains", value: "alarm" });
  });
  it("merges row inputs into the row only while it is included", () => {
    const definition = blankDraft().definition;
    const section = newSection(),
      group = newGroup("table");
    const table = group.table!;
    const row = { ...newRow(), key: "outbuilding", label: "Outbuilding", required: true };
    const area = { ...newRowInput(), key: "sq_ft", label: "Area", unit: "sq ft" };
    row.inputs.push(area);
    table.rows.push(row);
    section.groups.push(group);
    definition.sections.push(section);
    const [deductible, limit] = table.columns;
    const answers = {
      [includedKey(row.id)]: true,
      [area.id]: 240,
      [cellKey(row.id, deductible!.id)]: 500,
      [cellKey(row.id, limit!.id)]: 20000,
    };
    expect(activeOutput(definition, answers)).toEqual({
      outbuilding: { included: true, sq_ft: 240, deductible: 500, limit: 20000 },
    });
    expect(activeOutput(definition, { ...answers, [includedKey(row.id)]: false })).toEqual({
      outbuilding: { included: false },
    });
    expect(answerErrors(definition, { ...answers, [area.id]: null })).toEqual({
      [area.id]: "Required.",
    });
    expect(answerErrors(definition, { ...answers, [area.id]: "big" })).toEqual({
      [area.id]: "Enter a valid number.",
    });
    expect(identityIds(definition).identities.has(area.id)).toBe(true);
  });
  it("fills layout, unit and row input defaults on drafts saved before they existed", () => {
    const { definition, features } = controls();
    const group = definition.sections[0]!.groups[0]! as Partial<
      (typeof definition.sections)[0]["groups"][0]
    >;
    delete group.span;
    delete group.field_columns;
    const legacy = features as Partial<CoverageField>;
    delete legacy.label_display;
    delete legacy.column;
    delete legacy.unit;
    const tableGroup = newGroup("table");
    const row = newRow() as Partial<ReturnType<typeof newRow>>;
    delete row.inputs;
    tableGroup.table!.rows.push(row as ReturnType<typeof newRow>);
    delete (tableGroup.table as Partial<typeof tableGroup.table>)!.included_position;
    definition.sections[0]!.groups.push(tableGroup);
    normalizeDefinition(definition);
    expect(group).toMatchObject({ span: false, field_columns: 1 });
    expect(features).toMatchObject({ label_display: "visible", column: 1, unit: "" });
    expect(tableGroup.table).toMatchObject({ included_position: "right" });
    expect(row.inputs).toEqual([]);
  });
});
