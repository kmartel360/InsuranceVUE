import { expect, it } from "vite-plus/test";
import {
  blankForm,
  blocksOf,
  duplicateComponents,
  formKeyErrors,
  formLists,
  formRuleSources,
  formRuleSourceKey,
  lightPin,
  pinOf,
  suggestPageKey,
  type FormPin,
} from "./formDefinition";
import type { FormPlacement, ResolvedPage } from "./formsApi";
import type { PublishedPage, ResolvedComponent } from "./pagesApi";
import { blankDraft, newField, newGroup, newSection } from "./definition";

const placement = (id: string, key: string, pageId = 1, version = 1): FormPlacement => ({
  id,
  key,
  page_id: pageId,
  version,
});
const pin = (name: string, ...components: [number, string][]): FormPin => ({
  name,
  kind: "standard",
  components: components.map(([component_id, componentName]) => ({
    component_id,
    name: componentName,
    version: 1,
  })),
});

it("starts as an empty form with no regular or specialty pages", () => {
  expect(blankForm()).toEqual({
    name: "",
    description: "",
    definition: { schema_version: 1, pages: [], specialty_pages: [] },
  });
});

it("ties each list to the page type it accepts", () => {
  expect(formLists.pages).toEqual({ kind: "standard", limit: 50 });
  expect(formLists.specialty_pages).toEqual({ kind: "specialty", limit: 50 });
});

it.each([
  ["Roof & Water Damage", "roof_water_damage"],
  ["2024 Endorsements", "p_2024_endorsements"],
  ["***", "page"],
  ["", "page"],
])("suggests a valid snake_case page key for %j", (name, key) => {
  expect(suggestPageKey(name, [])).toBe(key);
});

it("keeps suggested page keys unique", () => {
  expect(suggestPageKey("Roof", ["roof", "roof_2"])).toBe("roof_3");
});

it("checks keys across the regular and specialty lists together", () => {
  const errors = formKeyErrors({
    schema_version: 1,
    pages: [placement("a", "roof"), placement("blank", " "), placement("bad", "Roof-2")],
    specialty_pages: [placement("b", "roof"), placement("c", "pool")],
  });
  expect(Object.keys(errors)).toEqual(["blank", "bad", "b"]);
  expect(errors.blank).toBe("Enter a key.");
  expect(errors.b).toBe("Another page in this form already uses this key.");
});

it("reports nothing when no component is on two pages", () => {
  const pins: Record<string, FormPin> = {
    "1@1": pin("Roof", [1, "Dwelling"]),
    "2@1": pin("Liability", [2, "Liability"]),
  };
  expect(
    duplicateComponents(
      [placement("a", "roof", 1), placement("b", "liability", 2)],
      (item) => pins[`${item.page_id}@${item.version}`],
    ),
  ).toEqual({});
});

it("names the other pages in the API's wording, whichever list they are in", () => {
  const pins: Record<string, FormPin> = {
    "1@1": pin("Roof", [1, "Dwelling"]),
    "2@1": pin("Water damage", [1, "Dwelling"], [3, "Liability"]),
    "3@1": pin("Pool", [1, "Dwelling"], [3, "Liability"]),
  };
  expect(
    duplicateComponents(
      [placement("a", "roof", 1), placement("b", "water", 2), placement("c", "pool", 3)],
      (item) => pins[`${item.page_id}@${item.version}`],
    ),
  ).toEqual({
    a: '"Dwelling" is also on "Water damage" and "Pool".',
    b: '"Dwelling" is also on "Roof" and "Pool". "Liability" is also on "Pool".',
    c: '"Dwelling" is also on "Roof" and "Water damage". "Liability" is also on "Water damage".',
  });
});

it("matches a component by id even when the pages pin different versions of it", () => {
  const older: FormPin = {
    ...pin("Roof"),
    components: [{ component_id: 1, name: "Dwelling", version: 1 }],
  };
  const newer: FormPin = {
    ...pin("Pool"),
    components: [{ component_id: 1, name: "Dwelling", version: 4 }],
  };
  const pins: Record<string, FormPin> = { "1@1": older, "2@3": newer };
  expect(
    duplicateComponents(
      [placement("a", "roof", 1, 1), placement("b", "pool", 2, 3)],
      (item) => pins[`${item.page_id}@${item.version}`],
    ),
  ).toEqual({
    a: '"Dwelling" is also on "Pool".',
    b: '"Dwelling" is also on "Roof".',
  });
});

it("skips placements whose pinned version is not known yet", () => {
  const pins: Record<string, FormPin> = { "1@1": pin("Roof", [1, "Dwelling"]) };
  expect(
    duplicateComponents(
      [placement("a", "roof", 1), placement("b", "pool", 2)],
      (item) => pins[`${item.page_id}@${item.version}`],
    ),
  ).toEqual({});
});

function definitionOf(title: string) {
  const draft = blankDraft();
  const section = newSection();
  const group = newGroup();
  section.title = title;
  group.fields.push({ ...newField(), id: `${title}-field`, key: "limit", label: "Limit" });
  section.groups.push(group);
  draft.definition.sections.push(section);
  return draft.definition;
}
const resolvedComponent = (placementId: string, componentId: number, name: string) =>
  ({
    placement_id: placementId,
    component_id: componentId,
    name,
    version: 2,
    latest_version: 2,
    update_available: false,
    definition: definitionOf(name),
  }) satisfies ResolvedComponent;
const publishedPage = (): PublishedPage => ({
  number: 3,
  name: "Roof",
  description: "",
  kind: "specialty",
  published_at: "2026-11-10",
  published_by: "Admin",
  definition: {
    schema_version: 1,
    components: [
      { id: "second", key: "liability", component_id: 2, version: 2 },
      { id: "first", key: "dwelling", component_id: 1, version: 2 },
      { id: "gone", key: "missing", component_id: 9, version: 1 },
    ],
  },
  components: [
    resolvedComponent("first", 1, "Dwelling"),
    resolvedComponent("second", 2, "Liability"),
  ],
});

it("builds preview blocks in the page's component order and skips unresolved ones", () => {
  const blocks = blocksOf(publishedPage());
  expect(blocks.map(({ id, key, title }) => ({ id, key, title }))).toEqual([
    { id: "second", key: "liability", title: "Liability" },
    { id: "first", key: "dwelling", title: "Dwelling" },
  ]);
  expect(blocks[1]!.definition.sections[0]!.title).toBe("Dwelling");
});

it("keeps what a form needs from a published page, with its preview blocks", () => {
  const result = pinOf(publishedPage());
  expect(result.name).toBe("Roof");
  expect(result.kind).toBe("specialty");
  expect(result.components).toEqual([
    { component_id: 1, name: "Dwelling", version: 2 },
    { component_id: 2, name: "Liability", version: 2 },
  ]);
  expect(result.blocks).toHaveLength(2);
  expect(JSON.stringify(result.components)).not.toContain("definition");
});

it("lists a page from the form payload alone, without preview blocks", () => {
  const page: ResolvedPage = {
    placement_id: "a",
    page_id: 1,
    name: "Roof",
    kind: "standard",
    version: 2,
    latest_version: 3,
    update_available: true,
    components: [{ component_id: 1, name: "Dwelling", version: 2 }],
  };
  expect(lightPin(page)).toEqual({
    name: "Roof",
    kind: "standard",
    components: [{ component_id: 1, name: "Dwelling", version: 2 }],
  });
  expect(lightPin(page).blocks).toBeUndefined();
});

it("offers only fields from pages before the placement, with readable source labels", () => {
  const first = placement("first-page", "first", 1);
  const second = placement("second-page", "second", 2);
  const block = {
    id: "first-component",
    key: "details",
    title: "Property",
    definition: definitionOf("Property"),
  };
  const sources = formRuleSources([first, second], second.id, () => ({
    ...pin("Location"),
    blocks: [block],
  }));
  expect(sources).toHaveLength(1);
  expect(sources[0]).toMatchObject({
    key: formRuleSourceKey(first.id, block.id, "Property-field"),
    label: "Location · Property · Limit",
    page_placement_id: first.id,
    component_placement_id: block.id,
    field: { id: "Property-field", label: "Limit" },
  });
  expect(formRuleSources([first, second], first.id, () => pin("Location"))).toEqual([]);
});
it("leaves repeating item fields, labels and blank rows out of page rules", () => {
  const first = placement("first-page", "first", 1);
  const second = placement("second-page", "second", 2);
  const definition = definitionOf("Property");
  const vehicles = newGroup("repeat");
  vehicles.fields.push({ ...newField(), id: "make", key: "make", label: "Make" });
  definition.sections[0]!.groups[0]!.fields.push({ ...newField(), id: "gap", type: "spacer" });
  definition.sections[0]!.groups[0]!.fields.push({
    ...newField(),
    id: "caption",
    type: "label",
    label: "Property details",
  });
  definition.sections[0]!.groups.push(vehicles);
  const block = { id: "first-component", key: "details", title: "Property", definition };
  const sources = formRuleSources([first, second], second.id, () => ({
    ...pin("Location"),
    blocks: [block],
  }));
  expect(sources.map((source) => source.field.id)).toEqual(["Property-field"]);
});
