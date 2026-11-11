import { activeFields, effectiveAnswers, topFieldsOf, visibilityMatches } from "./definition";
import type { SourceContext } from "./coverageBuilderApi";
import type { PreviewPage } from "./formDefinition";
import type { PageAnswers } from "./pageDefinition";

export type PageVisibility = "visible" | "hidden" | "pending" | "error";
export interface FormPageVisibility {
  states: Record<string, PageVisibility>;
  errors: Record<string, string>;
}

export function evaluateFormPageVisibility(
  pages: PreviewPage[],
  answers: Record<string, PageAnswers>,
  context?: SourceContext | null,
  frozenLockedAnswers: Record<string, PageAnswers> = {},
): FormPageVisibility {
  const states: Record<string, PageVisibility> = {};
  const errors: Record<string, string> = {};

  for (const [index, page] of pages.entries()) {
    const rule = page.show_when;
    if (!rule) {
      states[page.id] = "visible";
      continue;
    }

    const sourceIndex = pages.findIndex((candidate) => candidate.id === rule.page_placement_id);
    if (sourceIndex < 0 || sourceIndex >= index) {
      states[page.id] = "error";
      errors[page.id] = "A page may only depend on an earlier regular page.";
      continue;
    }
    const sourcePage = pages[sourceIndex]!;
    const sourceState = states[sourcePage.id];
    if (sourceState === "hidden") {
      states[page.id] = "hidden";
      continue;
    }
    if (sourceState === "pending") {
      states[page.id] = "pending";
      continue;
    }
    if (sourceState === "error") {
      states[page.id] = "error";
      errors[page.id] = `Unable to evaluate this rule because "${sourcePage.name}" is unavailable.`;
      continue;
    }
    if (!sourcePage.blocks) {
      if (sourcePage.error) {
        states[page.id] = "error";
        errors[page.id] =
          `Unable to evaluate this rule because "${sourcePage.name}" could not be loaded: ` +
          sourcePage.error;
      } else {
        states[page.id] = "pending";
      }
      continue;
    }

    const block = sourcePage.blocks.find(
      (candidate) => candidate.id === rule.component_placement_id,
    );
    if (!block) {
      states[page.id] = "error";
      errors[page.id] =
        "The visibility condition references a component that is not on the earlier page.";
      continue;
    }
    const field = topFieldsOf(block.definition).find((candidate) => candidate.id === rule.field_id);
    if (!field) {
      states[page.id] = "error";
      errors[page.id] =
        "The visibility condition references a field that is not on the earlier page.";
      continue;
    }

    try {
      const sourceAnswers = effectiveAnswers(
        block.definition,
        answers[sourcePage.id]?.[block.id] ?? {},
        context,
        frozenLockedAnswers[sourcePage.id]?.[block.id],
      );
      const active = activeFields(block.definition, sourceAnswers);
      states[page.id] =
        active.some((candidate) => candidate.id === field.id) &&
        visibilityMatches(field, rule, sourceAnswers)
          ? "visible"
          : "hidden";
    } catch (cause) {
      states[page.id] = "error";
      errors[page.id] =
        cause instanceof Error ? cause.message : "The visibility condition could not be evaluated.";
    }
  }

  return { states, errors };
}
