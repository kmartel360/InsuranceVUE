import { inject, type InjectionKey } from "vue";
import type {
  Answer,
  Answers,
  CoverageDefinition,
  SourceContext,
} from "../services/coverageBuilderApi";

/** What the renderer shares with its field, table and repeating-group pieces. Getters stay reactive. */
export interface RendererState {
  readonly definition: CoverageDefinition;
  /** Effective answers (defaults and locked values) for display. */
  readonly answers: Answers;
  /** Raw answers; writes always go here. */
  readonly raw: Answers;
  readonly errors: Record<string, string>;
  /** Visible field IDs: template IDs in design mode, item-scoped IDs otherwise. */
  readonly visible: Set<string>;
  readonly rows: Set<string>;
  readonly context: SourceContext | null;
  readonly design: boolean;
  readonly readOnly: boolean;
  readonly selectedId: string | undefined;
  /** Scopes ids and radio names so two renderers on one page never collide. */
  readonly uid: string;
  setAnswer(key: string, value: Answer): void;
  setAnswers(answers: Answers): void;
  select(id: string): void;
}

export const rendererKey: InjectionKey<RendererState> = Symbol("coverage-rewrite-renderer");

export function useRenderer(): RendererState {
  const state = inject(rendererKey);
  if (!state) throw new Error("Coverage form pieces must render inside CoverageRewriteRenderer.");
  return state;
}

/** Shows booleans as Yes/No and empty answers as a dash. */
export const display = (value: Answer | undefined) =>
  value === true
    ? "Yes"
    : value === false
      ? "No"
      : value === null || value === undefined || value === ""
        ? "—"
        : Array.isArray(value)
          ? value.join(", ") || "—"
          : value;
