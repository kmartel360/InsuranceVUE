import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface ClientDocument {
  id: number;
  filename: string;
  file_path: string | null;
  mime_type?: string | null;
  file_size?: number | null;
  uploaded_at: string | null;
  created_at: string | null;
  notes: string | null;
  policy_id: number | null;
  document_category_id?: number | null;
  category?: { id?: number; name: string } | null;
  document_category?: { id?: number; name: string } | null;
  policy?: { policy_number: string } | null;
}

export interface UntrackedFile {
  filename: string;
  file_path: string;
  file_size: number;
  mime_type: string;
  policy_id: number | null;
}

export interface ImportFileItem {
  file_path: string;
  filename: string;
  document_category_id: number | null;
  policy_id?: number | null;
  mime_type?: string;
  notes?: string;
}

export interface MergeRequest {
  document_ids: number[];
  output_filename: string;
  client_customer_code: string;
  policy_id?: number | null;
  category_id?: number | null;
  notes?: string;
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const documentsApi = {
  /** List all documents for an account (optionally filtered by category/policy). */
  list(
    customerCode: string,
    params: { category_id?: number; policy_id?: number } = {},
  ): Promise<ClientDocument[]> {
    return api
      .get<{ data: ClientDocument[] }>(`/accounts/${customerCode}/documents`, { params })
      .then((r) => r.data.data ?? (r.data as unknown as ClientDocument[]));
  },

  /** Upload a file to an account's document storage. */
  upload(customerCode: string, form: FormData): Promise<ClientDocument> {
    return api
      .post<{ document: ClientDocument }>(`/accounts/${customerCode}/documents`, form)
      .then((r) => r.data.document ?? (r.data as unknown as ClientDocument));
  },

  /** Get document metadata by ID. */
  get(documentId: number): Promise<ClientDocument> {
    return api.get<ClientDocument>(`/documents/${documentId}`).then((r) => r.data);
  },

  /** Open a document inline in the browser (returns Blob). */
  view(documentId: number): Promise<Blob> {
    return api
      .get<Blob>(`/documents/${documentId}/view`, { responseType: "blob" })
      .then((r) => r.data);
  },

  /** Download a document (returns Blob). */
  download(documentId: number): Promise<Blob> {
    return api
      .get<Blob>(`/documents/${documentId}/download`, { responseType: "blob" })
      .then((r) => r.data);
  },

  /** Update document metadata (category, notes, policy). */
  update(
    documentId: number,
    payload: {
      document_category_id?: number | null;
      notes?: string | null;
      policy_id?: number | null;
    },
  ): Promise<ClientDocument> {
    return api
      .put<{ document: ClientDocument }>(`/documents/${documentId}`, payload)
      .then((r) => r.data.document ?? (r.data as unknown as ClientDocument));
  },

  /** Reassign a document to a different policy (or general folder if null). */
  reassign(documentId: number, policyId: number | null): Promise<ClientDocument> {
    return api
      .post<{ document: ClientDocument }>(`/documents/${documentId}/reassign`, {
        policy_id: policyId,
      })
      .then((r) => r.data.document ?? (r.data as unknown as ClientDocument));
  },

  /** Delete a document from the database and filesystem. */
  delete(documentId: number): Promise<void> {
    return api.delete(`/documents/${documentId}`).then(() => undefined);
  },

  /** Merge multiple documents into a single PDF. */
  merge(payload: MergeRequest): Promise<{ message: string; document: ClientDocument }> {
    return api
      .post<{ message: string; document: ClientDocument }>("/documents/merge", payload)
      .then((r) => r.data);
  },

  /** Scan the filesystem for files not yet tracked in the database. */
  scan(customerCode: string): Promise<{ files: UntrackedFile[] }> {
    return api
      .get<{ files: UntrackedFile[] }>(`/accounts/${customerCode}/documents/scan`)
      .then((r) => r.data);
  },

  /** Register scanned filesystem files into the database. */
  import(customerCode: string, files: ImportFileItem[]): Promise<{ imported_count: number }> {
    return api
      .post<{ imported_count: number }>(`/accounts/${customerCode}/documents/import`, { files })
      .then((r) => r.data);
  },
};
