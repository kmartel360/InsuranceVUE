import { expect, it } from "vite-plus/test";
import {
  blankPage,
  isPageAnswers,
  isPreviewBlocks,
  keyErrors,
  pageOutput,
  pinKey,
  placementErrors,
  suggestKey,
  withoutBlockMemberChoices,
  type PreviewBlock,
} from "./pageDefinition";
import { blankDraft, newField, newGroup, newSection } from "./definition";
import type { CoverageField } from "./coverageBuilderApi";

const placement = (id: string, key: string) => ({ id, key, component_id: 1, version: 1 });
function block(id: string, key: string, field: Partial<CoverageField> = {}): PreviewBlock {
  const draft = blankDraft();
  const section = newSection();
  const group = newGroup();
  group.fields.push({ ...newField(), id: `${id}-field`, key: "answer", label: "Answer", ...field });
  section.groups.push(group);
  draft.definition.sections.push(section);
  return { id, key, title: `Block ${id}`, definition: draft.definition };
}

it("starts as an empty regular page", () => {
  expect(blankPage()).toEqual({
    name: "",
    description: "",
    kind: "standard",
    definition: { schema_version: 1, components: [] },
  });
});

it.each([
  ["Vehicle Coverage", "vehicle_coverage"],
  ["  Responsabilité civile (Québec)  ", "responsabilite_civile_quebec"],
  ["2024 Endorsements", "c_2024_endorsements"],
  ["***", "component"],
  ["", "component"],
])("suggests a valid snake_case key for %j", (name, key) => {
  expect(suggestKey(name, [])).toBe(key);
});

it("keeps suggested keys unique and within the API limit", () => {
  expect(suggestKey("Vehicle", ["vehicle", "vehicle_2"])).toBe("vehicle_3");
  const long = suggestKey("a".repeat(200), []);
  expect(long).toHaveLength(94);
  expect(suggestKey("a".repeat(200), [long])).toHaveLength(96);
  expect(placementErrors({ schema_version: 1, components: [placement("p", long)] })).toEqual({});
});

it("lets a caller choose the prefix and fallback for names with nothing usable", () => {
  const style = { prefix: "p_", fallback: "page" };
  expect(suggestKey("2024 Roof", [], style)).toBe("p_2024_roof");
  expect(suggestKey("***", [], style)).toBe("page");
  expect(suggestKey("***", ["page"], style)).toBe("page_2");
  expect(suggestKey("2024 Roof", [])).toBe("c_2024_roof");
});

it("words the repeated-key message for the list being checked", () => {
  const errors = keyErrors([placement("a", "x"), placement("b", "x")], "Taken on this list.");
  expect(errors).toEqual({ b: "Taken on this list." });
});

it("identifies a pinned version as id@version", () => {
  expect(pinKey(7, 3)).toBe("7@3");
});

it("flags blank, malformed, overlong and repeated keys on the placement that has them", () => {
  const errors = placementErrors({
    schema_version: 1,
    components: [
      placement("ok", "vehicle"),
      placement("blank", "  "),
      placement("bad", "Vehicle-2"),
      placement("digit", "2vehicle"),
      placement("long", `a${"b".repeat(100)}`),
      placement("repeat", "vehicle"),
    ],
  });
  expect(Object.keys(errors)).toEqual(["blank", "bad", "digit", "long", "repeat"]);
  expect(errors.blank).toBe("Enter a key.");
  expect(errors.repeat).toContain("already uses this key");
});

it("only accepts per-block answers whose values are plain answers", () => {
  expect(isPageAnswers({ a: { x: "1", y: true, z: 2, n: null }, b: {} })).toBe(true);
  expect(isPageAnswers({})).toBe(true);
  expect(isPageAnswers([])).toBe(false);
  expect(isPageAnswers(null)).toBe(false);
  expect(isPageAnswers({ a: [] })).toBe(false);
  expect(isPageAnswers({ a: { x: { nested: 1 } } })).toBe(false);
});

it("only accepts preview blocks that can be rendered", () => {
  expect(isPreviewBlocks([block("a", "a")])).toBe(true);
  expect(isPreviewBlocks([])).toBe(true);
  expect(isPreviewBlocks("blocks")).toBe(false);
  expect(isPreviewBlocks([{ id: "a", key: "a", title: "A" }])).toBe(false);
  expect(isPreviewBlocks([{ ...block("a", "a"), id: 1 }])).toBe(false);
  expect(isPreviewBlocks([null])).toBe(false);
});

it("clears member picker choices only for blocks that have a picker", () => {
  const picker = block("a", "a", { type: "member" });
  const plain = block("b", "b");
  const answers = withoutBlockMemberChoices([picker, plain], {
    a: { "a-field": 7, other: "kept" },
    b: { "b-field": "kept" },
    gone: { x: 1 },
  });
  expect(answers).toEqual({ a: { other: "kept" }, b: { "b-field": "kept" }, gone: { x: 1 } });
});

it("reports each block's active output under its key, falling back to the id", () => {
  const first = block("a", "vehicle");
  const repeat = block("b", "vehicle");
  const blank = block("c", "");
  const output = pageOutput([first, repeat, blank], {
    a: { "a-field": "one" },
    b: { "b-field": "two" },
  });
  expect(output).toEqual({
    vehicle: { answer: "one" },
    b: { answer: "two" },
    c: {},
  });
});
