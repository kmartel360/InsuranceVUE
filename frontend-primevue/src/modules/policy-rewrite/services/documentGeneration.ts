import type {
  PolicyRewriteChangeLetters,
  PolicyRewriteRevision,
  RewriteCancellation,
  PolicyRewriteLineQuote,
} from "@/services/policyRewriteApi";
import {
  REWRITE_DOCUMENT_PURPOSES,
  type RewriteDocumentInputField,
  type RewriteDocumentInputType,
  type RewriteDocumentInputValue,
  type RewriteDocumentInputValues,
  type RewriteDocumentPurpose,
  type RewriteDocumentTemplate,
} from "@/services/policyRewriteDocumentsApi";
import { formatDate } from "@/utils/formatters";
import { isAxiosError } from "axios";

export interface DocumentRowOverflow {
  rows: { source: string; saved_rows: number; pdf_slots: number }[];
  confirmation_token: string;
}

export function documentRowOverflow(cause: unknown): DocumentRowOverflow | null {
  if (
    !isAxiosError<{ error?: string; details?: unknown }>(cause) ||
    cause.response?.data.error !== "DOCUMENT_ROW_OVERFLOW"
  )
    return null;
  const details = cause.response.data.details;
  if (
    typeof details !== "object" ||
    details === null ||
    !("rows" in details) ||
    !Array.isArray(details.rows) ||
    !("confirmation_token" in details) ||
    typeof details.confirmation_token !== "string"
  )
    return null;
  const rows: DocumentRowOverflow["rows"] = [];
  for (const row of details.rows) {
    if (
      typeof row !== "object" ||
      row === null ||
      !("source" in row) ||
      typeof row.source !== "string" ||
      !("saved_rows" in row) ||
      typeof row.saved_rows !== "number" ||
      !("pdf_slots" in row) ||
      typeof row.pdf_slots !== "number"
    )
      return null;
    rows.push({ source: row.source, saved_rows: row.saved_rows, pdf_slots: row.pdf_slots });
  }
  return { rows, confirmation_token: details.confirmation_token };
}

/** One-off values typed into the generation dialog. They are never persisted. */
export type InputDrafts = Record<string, unknown>;

/** A saved quote or immutable event source for generation. */
export interface DocumentSource {
  key: string;
  kind: "quote" | "revision" | "cancellation";
  id: number;
  label: string;
  changeIssue: boolean;
  reversed: boolean;
}

export interface RewriteDocumentContext {
  contractType: NonNullable<PolicyRewriteLineQuote["contract_type"]>;
  lineOfBusinessId: number;
  formId?: number;
  formVersion?: number;
}

export function documentContextForQuote(
  quote: Pick<
    PolicyRewriteLineQuote,
    "contract_type" | "coverage_type" | "contract_data" | "line_of_business_id"
  >,
): RewriteDocumentContext | null {
  const contractType =
    quote.contract_type ??
    (quote.coverage_type === "auto"
      ? "auto"
      : quote.coverage_type === "home"
        ? "home"
        : quote.coverage_type === "garage_auto"
          ? "garage_auto"
          : quote.coverage_type === "commercial"
            ? "commercial"
            : null);
  if (!contractType) return null;
  const context = { contractType, lineOfBusinessId: quote.line_of_business_id };
  if (contractType !== "form") return context;
  const data = quote.contract_data;
  if (!data || typeof data !== "object") return null;
  const formId = "form_id" in data ? data.form_id : null;
  const formVersion = "form_version" in data ? data.form_version : null;
  if (
    typeof formId !== "number" ||
    !Number.isSafeInteger(formId) ||
    formId < 1 ||
    typeof formVersion !== "number" ||
    !Number.isSafeInteger(formVersion) ||
    formVersion < 1
  )
    return null;
  return { ...context, formId, formVersion };
}

export function savedQuoteSource(quoteId: number, status: string): DocumentSource {
  return {
    key: "quote",
    kind: "quote",
    id: quoteId,
    label: status === "issued" ? "Current saved policy details" : "Current saved quote",
    changeIssue: false,
    reversed: false,
  };
}

const timeOf = (value: string): number => {
  const time = Date.parse(value);
  return Number.isNaN(time) ? 0 : time;
};

export interface TemplateOptionGroup {
  label: string;
  items: { label: string; value: number }[];
}

/** Picker options: templates under their purpose, purposes in the standard order. */
export function groupTemplatesByPurpose(
  templates: RewriteDocumentTemplate[],
): TemplateOptionGroup[] {
  return REWRITE_DOCUMENT_PURPOSES.map((purpose) => ({
    label: purpose.label,
    items: templates
      .filter((template) => template.purpose === purpose.value)
      .map((template) => ({ label: template.name, value: template.id })),
  })).filter((group) => group.items.length > 0);
}

function revisionLabel(revision: PolicyRewriteRevision<unknown>): string {
  if (revision.revision_type !== "change_issue") {
    return `Issued policy · ${formatDate(revision.created_at)}`;
  }
  const change =
    revision.change_id == null ? "Policy change" : `Policy change #${revision.change_id}`;
  const effective = revision.contract_snapshot._change?.effective_at;
  const when = effective ? `effective ${formatDate(effective)}` : formatDate(revision.created_at);
  return `${change} · ${when}${revision.change_status === "reversed" ? " · Reversed" : ""}`;
}

function cancellationLabel(cancellation: RewriteCancellation): string {
  const kind =
    cancellation.cancellation_type === "renewal" ? "Renewal cancellation" : "Cancellation";
  return `${kind} · effective ${formatDate(cancellation.effective_at)}`;
}

/**
 * Snapshots a document can be based on, newest first: issued revisions, then
 * cancellations that have not been reversed. Review revisions are drafts and
 * the backend refuses them.
 */
export function documentSources(
  revisions: PolicyRewriteRevision<unknown>[],
  cancellations: RewriteCancellation[],
): DocumentSource[] {
  const fromRevisions = revisions
    .filter(
      (revision) => revision.revision_type === "issue" || revision.revision_type === "change_issue",
    )
    .sort((a, b) => timeOf(b.created_at) - timeOf(a.created_at) || b.id - a.id)
    .map((revision): DocumentSource => ({
      key: `revision:${revision.id}`,
      kind: "revision",
      id: revision.id,
      label: revisionLabel(revision),
      changeIssue: revision.revision_type === "change_issue",
      reversed: revision.change_status === "reversed",
    }));
  const fromCancellations = cancellations
    .filter((cancellation) => cancellation.restored_at == null)
    .sort((a, b) => b.id - a.id)
    .map((cancellation): DocumentSource => ({
      key: `cancellation:${cancellation.id}`,
      kind: "cancellation",
      id: cancellation.id,
      label: cancellationLabel(cancellation),
      changeIssue: false,
      reversed: false,
    }));
  return [...fromRevisions, ...fromCancellations];
}

/** Prefer matching event sources; a saved quote is also available for signing/preparation. */
export function sourcesForPurpose(
  sources: DocumentSource[],
  purpose: RewriteDocumentPurpose,
): DocumentSource[] {
  if (purpose === "cancellation_letter") {
    return sources.filter((source) => source.kind === "cancellation" || source.kind === "quote");
  }
  if (purpose === "change_letter") {
    return sources.filter(
      (source) => source.kind === "quote" || (source.kind === "revision" && source.changeIssue),
    );
  }
  return sources.filter((source) => source.kind !== "cancellation");
}

/** A reversed change is still allowed by the backend but is never the sensible default. */
export function defaultSource(sources: DocumentSource[]): DocumentSource | null {
  return sources.find((source) => !source.reversed) ?? sources[0] ?? null;
}

export function missingSourceMessage(purpose: RewriteDocumentPurpose): string {
  if (purpose === "cancellation_letter") {
    return "This policy has no active cancellation to base a cancellation letter on.";
  }
  if (purpose === "change_letter") {
    return "This policy has no issued policy changes yet, so there is nothing to write a change letter about.";
  }
  return "This policy has no issued revision to generate this document from.";
}

function emptyDraft(type: RewriteDocumentInputType): unknown {
  if (type === "text") return "";
  if (type === "checkbox") return false;
  return null;
}

export function initialInputDrafts(fields: RewriteDocumentInputField[]): InputDrafts {
  return Object.fromEntries(fields.map((field) => [field.key, emptyDraft(field.type)]));
}

function contactId(value: unknown): number | null {
  if (typeof value !== "object" || value === null) return null;
  const id = (value as { id?: unknown }).id;
  return typeof id === "number" && Number.isInteger(id) && id >= 1 ? id : null;
}

// The calendar date the user picked, not its UTC rendering.
function localDateText(value: unknown): string | null {
  if (!(value instanceof Date) || Number.isNaN(value.getTime())) return null;
  const year = String(value.getFullYear()).padStart(4, "0");
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function inputValue(field: RewriteDocumentInputField, draft: unknown): RewriteDocumentInputValue {
  switch (field.type) {
    case "choice":
      return typeof draft === "string" && draft !== "" ? draft : null;
    case "text": {
      const text = typeof draft === "string" ? draft.trim() : "";
      return text === "" ? null : text;
    }
    case "date":
      return localDateText(draft);
    case "number":
      return typeof draft === "number" && Number.isFinite(draft) ? draft : null;
    case "checkbox":
      return draft === true;
    case "entity":
      return contactId(draft);
  }
}

/** Labels of required inputs still empty. A checkbox is always answered, so never missing. */
export function missingRequiredInputs(
  fields: RewriteDocumentInputField[],
  drafts: InputDrafts,
): string[] {
  return fields
    .filter(
      (field) =>
        field.required &&
        field.type !== "checkbox" &&
        inputValue(field, drafts[field.key]) === null,
    )
    .map((field) => field.label);
}

/** The request payload: only the template's declared inputs, in the form the server validates. */
export function buildInputValues(
  fields: RewriteDocumentInputField[],
  drafts: InputDrafts,
): RewriteDocumentInputValues {
  return Object.fromEntries(
    fields.map((field) => [field.key, inputValue(field, drafts[field.key])]),
  );
}

export function invalidInputMessages(
  fields: RewriteDocumentInputField[],
  drafts: InputDrafts,
): string[] {
  return fields.flatMap((field) => {
    const value = inputValue(field, drafts[field.key]);
    if (value === null) return [];
    if (field.type === "choice" && !field.options?.some((option) => option.value === value))
      return [`${field.label}: choose an available option.`];
    if (field.type !== "number" || typeof value !== "number") return [];
    if (field.integer && !Number.isInteger(value)) return [`${field.label}: enter a whole number.`];
    if (field.min !== undefined && value < field.min)
      return [`${field.label}: minimum ${field.min}.`];
    if (field.max !== undefined && value > field.max)
      return [`${field.label}: maximum ${field.max}.`];
    return [];
  });
}
/**
 * Message for a failed generate call. The API client rejects a 409 with the
 * response body itself, so the message can sit on the error or in its response.
 */
export function documentErrorMessage(error: unknown, fallback: string): string {
  if (typeof error !== "object" || error === null) return fallback;
  const served = (error as { response?: { data?: { message?: unknown } } }).response?.data?.message;
  if (typeof served === "string" && served.trim() !== "") return served;
  const own = (error as { message?: unknown }).message;
  return typeof own === "string" && own.trim() !== "" ? own : fallback;
}

/** PrimeIcons file icon for a generated document, chosen by its extension. */
export function documentFileIcon(filename: string): string {
  const dot = filename.lastIndexOf(".");
  const extension = dot === -1 ? "" : filename.slice(dot + 1).toLowerCase();
  if (extension === "pdf") return "pi pi-file-pdf";
  if (extension === "docx" || extension === "doc") return "pi pi-file-word";
  return "pi pi-file";
}

export interface ChangeLetterOutcome {
  /** Confirmation of the letters that were added, or null when none were. */
  added: string | null;
  /** One sentence for each letter that was skipped or could not be generated. */
  attention: string[];
}

/** What to tell staff after issuing a change that was allowed to write its change letters. */
export function changeLetterOutcome(
  documents: PolicyRewriteChangeLetters | undefined,
): ChangeLetterOutcome {
  if (!documents) return { added: null, attention: [] };
  const { generated, skipped, failed } = documents;
  let added: string | null = null;
  if (generated.length === 1) {
    added = `Change letter "${generated[0]?.name}" was added to the policy's Documents.`;
  } else if (generated.length > 1) {
    added = `${generated.length} change letters were added to the policy's Documents.`;
  }
  const attention = [
    ...skipped.map((letter) =>
      letter.reason === "requires_inputs"
        ? `"${letter.name}" needs details entered for each letter, so it was not generated automatically.`
        : `"${letter.name}" was not generated because earlier letters took too long.`,
    ),
    ...failed.map((letter) =>
      letter.name === null
        ? `Could not generate change letters: ${letter.message}`
        : `Could not generate "${letter.name}": ${letter.message}`,
    ),
  ];
  return { added, attention };
}
