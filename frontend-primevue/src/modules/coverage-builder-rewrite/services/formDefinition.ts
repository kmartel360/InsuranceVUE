import type { FormDefinition, FormDraft, ResolvedPage, ResolvedPageComponent } from "./formsApi";
import type { FormPlacement, FormVisibilityRule } from "./formsApi";
import type { CoverageField } from "./coverageBuilderApi";
import { isAnswerField, topFieldsOf } from "./definition";
import { keyErrors, suggestKey, type KeyStyle, type PreviewBlock } from "./pageDefinition";
import type { PageKind, PublishedPage } from "./pagesApi";

export const MAX_PAGES = 50;
export const MAX_SPECIALTY_PAGES = 50;

/** The two lists of a form: regular pages are always part of it, specialty pages are offered. */
export type FormList = "pages" | "specialty_pages";
export const formLists: Record<FormList, { kind: PageKind; limit: number }> = {
  pages: { kind: "standard", limit: MAX_PAGES },
  specialty_pages: { kind: "specialty", limit: MAX_SPECIALTY_PAGES },
};

export function blankForm(): FormDraft {
  return {
    name: "",
    description: "",
    definition: { schema_version: 1, pages: [], specialty_pages: [] },
  };
}

const pageKeyStyle: KeyStyle = { prefix: "p_", fallback: "page" };
/** A snake_case key from a page name, made unique against the keys already taken. */
export const suggestPageKey = (name: string, taken: Iterable<string>) =>
  suggestKey(name, taken, pageKeyStyle);

/** Both lists share one key namespace, because a policy stores answers under each page's key. */
export const formKeyErrors = (definition: FormDefinition) =>
  keyErrors(
    [...definition.pages, ...definition.specialty_pages],
    "Another page in this form already uses this key.",
  );

/** A pinned page version as the editor knows it. */
export interface FormPin {
  name: string;
  kind: PageKind;
  components: ResolvedPageComponent[];
  /** Present once the version's component definitions have been loaded for the preview. */
  blocks?: PreviewBlock[];
}

/** What the form payload already says about a pinned version; enough to list it and find clashes. */
export const lightPin = (page: ResolvedPage): FormPin => ({
  name: page.name,
  kind: page.kind,
  components: page.components,
});

/** Stacked preview blocks for a published page, in the page's own component order. */
export function blocksOf(page: PublishedPage): PreviewBlock[] {
  const resolved = new Map(page.components.map((item) => [item.placement_id, item]));
  return page.definition.components.flatMap((placement) => {
    const found = resolved.get(placement.id);
    return found
      ? [
          {
            id: placement.id,
            key: placement.key,
            title: found.name,
            definition: found.definition,
          },
        ]
      : [];
  });
}
export function pinOf(page: PublishedPage): FormPin {
  return {
    name: page.name,
    kind: page.kind,
    components: page.components.map(({ component_id, name, version }) => ({
      component_id,
      name,
      version,
    })),
    blocks: blocksOf(page),
  };
}

const quoted = (names: string[]) => {
  const items = names.map((name) => `"${name}"`);
  return items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
};

/**
 * Mirrors the API's rule that a form places each component only once, across its regular and
 * specialty pages. Returns one message per form page placement that shares a component.
 */
export function duplicateComponents(
  placements: Iterable<{ id: string; page_id: number; version: number }>,
  pinned: (placement: { page_id: number; version: number }) => FormPin | undefined,
): Record<string, string> {
  const holders = new Map<number, { id: string; page: string; component: string }[]>();
  for (const placement of placements) {
    const pin = pinned(placement);
    if (!pin) continue;
    for (const component of pin.components) {
      const entries = holders.get(component.component_id) ?? [];
      entries.push({ id: placement.id, page: pin.name, component: component.name });
      holders.set(component.component_id, entries);
    }
  }
  const errors: Record<string, string> = {};
  for (const entries of holders.values()) {
    if (entries.length < 2) continue;
    for (const entry of entries) {
      const others = entries.filter((other) => other.id !== entry.id).map((other) => other.page);
      const message = `"${entry.component}" is also on ${quoted(others)}.`;
      errors[entry.id] = errors[entry.id] ? `${errors[entry.id]} ${message}` : message;
    }
  }
  return errors;
}

/** One page of the whole-form preview. `blocks` stays null until its pinned version has loaded. */
export interface PreviewPage {
  /** The form placement id, which also names this page's test answers. */
  id: string;
  name: string;
  blocks: PreviewBlock[] | null;
  error: string;
  show_when?: FormVisibilityRule;
}

export interface FormRuleSource {
  key: string;
  label: string;
  page_placement_id: string;
  component_placement_id: string;
  field: CoverageField;
}

export function formRuleSourceKey(
  pagePlacementId: string,
  componentPlacementId: string,
  fieldId: string,
) {
  return JSON.stringify([pagePlacementId, componentPlacementId, fieldId]);
}

export function formRuleSources(
  placements: FormPlacement[],
  placementId: string,
  pinned: (placement: FormPlacement) => FormPin | undefined,
): FormRuleSource[] {
  const index = placements.findIndex((placement) => placement.id === placementId);
  if (index <= 0) return [];
  const scope = placements[index]?.scope ?? "policy";
  return placements
    .slice(0, index)
    .filter((placement) => (placement.scope ?? "policy") === scope)
    .flatMap((placement) => {
      const pin = pinned(placement);
      if (!pin?.blocks) return [];
      // Repeating items and display-only fields have no single answer a page could depend on.
      return pin.blocks.flatMap((block) =>
        topFieldsOf(block.definition)
          .filter(isAnswerField)
          .map((field) => ({
            key: formRuleSourceKey(placement.id, block.id, field.id),
            label: `${pin.name} · ${block.title} · ${field.label || field.key || "Untitled field"}`,
            page_placement_id: placement.id,
            component_placement_id: block.id,
            field,
          })),
      );
    });
}

/** One placement as the list section shows it. */
export interface FormRow {
  id: string;
  key: string;
  scope?: "policy" | "location";
  name: string;
  version: number;
  /** The newer published version staff can move to, or 0 when this is the latest. */
  newer: number;
  /** Names of the components on the pinned page version, or empty while unknown. */
  components: string;
  loading: boolean;
  /** Published placements keep their key and page for good. */
  frozen: boolean;
  /** Blocking message for this placement: a bad key or something the API refused. */
  error: string;
  /** A component this page shares with another page. Publishing needs it resolved. */
  warning: string;
  /** Why the pinned page version could not be loaded. */
  loadError: string;
  showWhen?: FormVisibilityRule;
  previousPageCount: number;
  ruleSources: FormRuleSource[];
  ruleSourcesLoading: boolean;
  ruleSourcesError: string;
}
