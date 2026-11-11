import { expect, it } from "vite-plus/test";
import { blankDraft, newField, newGroup, newSection } from "./definition";
import type { CoverageField } from "./coverageBuilderApi";
import { evaluateFormPageVisibility, type PageVisibility } from "./formRules";
import type { FormVisibilityRule } from "./formsApi";
import type { PreviewPage } from "./formDefinition";
import type { PageAnswers, PreviewBlock } from "./pageDefinition";

const field = (id: string, type: "checkbox" | "select" = "checkbox") => ({
  ...newField(),
  id,
  key: id,
  label: id,
  type,
  options: type === "select" ? [{ id: `${id}-option`, label: "Yes", value: "yes" }] : [],
});
const block = (id: string, ...fields: CoverageField[]): PreviewBlock => {
  const definition = blankDraft().definition;
  const section = newSection();
  const group = newGroup();
  group.fields.push(...fields);
  section.groups.push(group);
  definition.sections.push(section);
  return { id, key: id, title: id, definition };
};
const page = (
  id: string,
  blocks: PreviewBlock[] | null,
  show_when?: FormVisibilityRule,
  error = "",
): PreviewPage => ({ id, name: id, blocks, error, ...(show_when ? { show_when } : {}) });
const rule = (
  page_placement_id: string,
  component_placement_id: string,
  field_id: string,
  value: string | number | boolean = true,
): FormVisibilityRule => ({
  page_placement_id,
  component_placement_id,
  field_id,
  operator: "equals",
  value,
});
const states = (
  pages: PreviewPage[],
  answers: Record<string, PageAnswers> = {},
): Record<string, PageVisibility> => evaluateFormPageVisibility(pages, answers).states;

it("shows unconditional pages and gates a later page on its prior typed answer", () => {
  const inFloodZone = field("flood-zone");
  const location = page("location", [block("location-block", inFloodZone)]);
  const flood = page(
    "flood",
    [block("flood-block", field("limit"))],
    rule(location.id, "location-block", inFloodZone.id),
  );
  expect(states([location, flood])).toEqual({ location: "visible", flood: "hidden" });
  expect(
    states([location, flood], {
      location: { "location-block": { [inFloodZone.id]: true } },
    }),
  ).toEqual({ location: "visible", flood: "visible" });
  expect(
    states([location, flood], {
      location: { "location-block": { [inFloodZone.id]: false } },
    }),
  ).toEqual({ location: "visible", flood: "hidden" });
});

it("uses the same choice values and does not coerce controller types", () => {
  const choice = field("occupancy", "select");
  const first = page("first", [block("first-block", choice)]);
  const second = page("second", [block("second-block")], {
    ...rule(first.id, "first-block", choice.id, "yes"),
    operator: "equals",
  });

  expect(
    states([first, second], {
      first: { "first-block": { [choice.id]: "yes" } },
    }).second,
  ).toBe("visible");
  expect(
    states([first, second], {
      first: { "first-block": { [choice.id]: true } },
    }).second,
  ).toBe("hidden");
});

it("evaluates page rules using frozen locked values", () => {
  const controller = newField();
  controller.key = "account_name";
  controller.label = "Account name";
  controller.type = "text";
  controller.source = {
    entity: "account",
    attribute: "name",
    picker_field_id: null,
    address_type: null,
  };
  const first = page("first", [block("first-block", controller)]);
  const second = page(
    "second",
    [block("second-block")],
    rule(first.id, "first-block", controller.id, "Saved account name"),
  );
  expect(
    evaluateFormPageVisibility(
      [first, second],
      {},
      null,
      { first: { "first-block": { [controller.id]: "Saved account name" } } },
    ).states.second,
  ).toBe("visible");
});

it("does not use a retained answer from a hidden controller field", () => {
  const enabled = field("enabled");
  const controller = field("controller");
  controller.show_when = { field_id: enabled.id, operator: "truthy" };
  const first = page("first", [block("first-block", enabled, controller)]);
  const second = page(
    "second",
    [block("second-block")],
    rule(first.id, "first-block", controller.id),
  );
  expect(
    states([first, second], {
      first: { "first-block": { [enabled.id]: false, [controller.id]: true } },
    }).second,
  ).toBe("hidden");
});

it("does not show a page when its controller page is itself hidden", () => {
  const firstField = field("first-field");
  const first = page("first", [block("first-block", firstField)]);
  const secondField = field("second-field");
  const second = page(
    "second",
    [block("second-block", secondField)],
    rule(first.id, "first-block", firstField.id),
  );
  const third = page(
    "third",
    [block("third-block")],
    rule(second.id, "second-block", secondField.id),
  );
  expect(
    states([first, second, third], {
      first: { "first-block": { [firstField.id]: false } },
      second: { "second-block": { [secondField.id]: true } },
    }),
  ).toEqual({ first: "visible", second: "hidden", third: "hidden" });
});

it("holds dependent pages in a pending state while a controller pin loads", () => {
  const firstField = field("first-field");
  const first = page("first", null);
  const second = page(
    "second",
    [block("second-block")],
    rule(first.id, "first-block", firstField.id),
  );
  expect(states([first, second])).toEqual({ first: "visible", second: "pending" });
});

it("surfaces an unavailable controller page and invalid stored references", () => {
  const first = page("first", null, undefined, "Network unavailable.");
  const second = page("second", [block("second-block")], rule(first.id, "first-block", "missing"));
  const unavailable = evaluateFormPageVisibility([first, second], {});
  expect(unavailable.states.second).toBe("error");
  expect(unavailable.errors.second).toContain("Network unavailable.");

  const invalid = page(
    "invalid",
    [block("invalid-block")],
    rule("invalid", "invalid-block", "missing"),
  );
  const result = evaluateFormPageVisibility([invalid], {});
  expect(result.states.invalid).toBe("error");
  expect(result.errors.invalid).toBe("A page may only depend on an earlier regular page.");
});
