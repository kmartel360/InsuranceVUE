import type { Answers, CoverageDefinition, OutputValue, SourceContext } from "./coverageBuilderApi";
import { activeOutput, isAnswers, withoutMemberChoices } from "./definition";
import type { PageDefinition, PageDraft, PageKind } from "./pagesApi";

export const MAX_PLACEMENTS = 50;
export const MAX_KEY_LENGTH = 100;
const KEY_PATTERN = /^[a-z][a-z0-9_]*$/;

export const pageKinds: { label: string; value: PageKind; help: string }[] = [
  {
    label: "Regular page",
    value: "standard",
    help: "Part of every policy form that includes it.",
  },
  {
    label: "Specialty page",
    value: "specialty",
    help: "Offered by forms. Staff add it to a policy from a dropdown when it applies.",
  },
];
export const kindLabel = (kind: PageKind) =>
  pageKinds.find((item) => item.value === kind)?.label ?? kind;

export function blankPage(): PageDraft {
  return {
    name: "",
    description: "",
    kind: "standard",
    definition: { schema_version: 1, components: [] },
  };
}

/** The `id@version` identity of a pinned published component or page version. */
export const pinKey = (id: number, version: number) => `${id}@${version}`;

export interface KeyStyle {
  /** Put in front of a name that would otherwise start with a digit. */
  prefix: string;
  /** Used when the name has nothing a key can be made from. */
  fallback: string;
}
const componentKeyStyle: KeyStyle = { prefix: "c_", fallback: "component" };

/** A snake_case key from a name, made unique against the keys already taken. */
export function suggestKey(
  name: string,
  taken: Iterable<string>,
  style: KeyStyle = componentKeyStyle,
): string {
  const blocked = new Set(taken);
  let base = name
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  if (!/^[a-z]/.test(base)) base = base ? `${style.prefix}${base}` : style.fallback;
  base = base.slice(0, MAX_KEY_LENGTH - 6);
  let candidate = base;
  for (let suffix = 2; blocked.has(candidate); suffix++) candidate = `${base}_${suffix}`;
  return candidate;
}

/** Mirrors the API's key rules so mistakes show next to the field before saving. */
export function keyErrors(
  placements: Iterable<{ id: string; key: string }>,
  repeated: string,
): Record<string, string> {
  const errors: Record<string, string> = {};
  const seen = new Set<string>();
  for (const { id, key } of placements) {
    if (!key.trim()) errors[id] = "Enter a key.";
    else if (key.length > MAX_KEY_LENGTH) errors[id] = `Use at most ${MAX_KEY_LENGTH} characters.`;
    else if (!KEY_PATTERN.test(key))
      errors[id] = "Start with a lowercase letter, then use only lowercase letters, numbers or _.";
    else if (seen.has(key)) errors[id] = repeated;
    seen.add(key);
  }
  return errors;
}
export const placementErrors = (definition: PageDefinition) =>
  keyErrors(definition.components, "Another component on this page already uses this key.");

export interface PreviewBlock {
  id: string;
  key: string;
  title: string;
  definition: CoverageDefinition;
}
/** Test answers for a stacked preview, one answers object per placement id. */
export type PageAnswers = Record<string, Answers>;

export function isPageAnswers(value: unknown): value is PageAnswers {
  return (
    !!value &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.values(value).every(isAnswers)
  );
}
export function isPreviewBlocks(value: unknown): value is PreviewBlock[] {
  return (
    Array.isArray(value) &&
    value.every(
      (block) =>
        !!block &&
        typeof block === "object" &&
        typeof block.id === "string" &&
        typeof block.key === "string" &&
        typeof block.title === "string" &&
        Array.isArray(block.definition?.sections),
    )
  );
}

/** Clears member picker choices in every block so they fall back for a newly loaded account. */
export function withoutBlockMemberChoices(
  blocks: PreviewBlock[],
  answers: PageAnswers,
): PageAnswers {
  return Object.fromEntries(
    Object.entries(answers).map(([id, value]) => {
      const block = blocks.find((item) => item.id === id);
      return [id, block ? withoutMemberChoices(block.definition, value) : value];
    }),
  );
}

/** Active output per block, named by its key; a blank or repeated key falls back to the id. */
export function pageOutput(
  blocks: PreviewBlock[],
  answers: PageAnswers,
  context?: SourceContext | null,
  frozenLockedAnswers: PageAnswers = {},
): Record<string, Record<string, OutputValue>> {
  const output: Record<string, Record<string, OutputValue>> = {};
  for (const block of blocks) {
    const name = block.key && !(block.key in output) ? block.key : block.id;
    output[name] = activeOutput(
      block.definition,
      answers[block.id] ?? {},
      context,
      frozenLockedAnswers[block.id],
    );
  }
  return output;
}
