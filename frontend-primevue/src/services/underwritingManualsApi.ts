import { api } from "@/services/api";

export type UnderwritingLineCategory =
  | "personal_auto"
  | "property"
  | "commercial_auto"
  | "commercial_property"
  | "other";

export const UNDERWRITING_LINE_OPTIONS: Array<{
  label: string;
  value: UnderwritingLineCategory;
}> = [
  { label: "Personal Auto", value: "personal_auto" },
  { label: "Property / Habitational", value: "property" },
  { label: "Commercial Auto", value: "commercial_auto" },
  { label: "Commercial Property / CGL", value: "commercial_property" },
  { label: "Other", value: "other" },
];

export interface UnderwritingManual {
  id: number;
  insurance_company_id: number | null;
  insurance_company_name: string | null;
  carrier_name: string;
  line_category: UnderwritingLineCategory;
  line_category_label: string;
  title: string;
  edition: string | null;
  effective_date: string | null;
  original_filename: string;
  stored_filename: string;
  file_size: number | null;
  file_exists: boolean;
  page_count: number;
  chunk_count: number;
  is_active: boolean;
  notes: string | null;
  uploaded_by: string | null;
  last_indexed_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  view_url: string;
  admin_file_url: string;
}

export interface UnderwritingUntrackedFile {
  filename: string;
  file_size: number;
  inferred_carrier: string;
  inferred_line_category: UnderwritingLineCategory;
  inferred_title: string;
}

export interface UnderwritingManualSummary {
  total_manuals: number;
  active_manuals: number;
  total_pages: number;
  total_chunks: number;
  untracked_count: number;
  manuals_dir: string;
}

export interface UnderwritingManualListData {
  manuals: UnderwritingManual[];
  untracked_files: UnderwritingUntrackedFile[];
  summary: UnderwritingManualSummary;
}

export interface UnderwritingManualUploadPayload {
  insurance_company_id?: number | null;
  carrier_name?: string | null;
  line_category: UnderwritingLineCategory;
  title?: string | null;
  edition?: string | null;
  effective_date?: string | null;
  is_active?: boolean;
  notes?: string | null;
}

export interface UnderwritingManualUpdatePayload {
  insurance_company_id?: number | null;
  carrier_name?: string | null;
  line_category?: UnderwritingLineCategory;
  title?: string;
  edition?: string | null;
  effective_date?: string | null;
  is_active?: boolean;
  notes?: string | null;
}

export interface UnderwritingManualScanResult {
  imported_count: number;
  manuals: UnderwritingManual[];
  errors: string[];
  index_stats: Record<string, number>;
}

interface Envelope<T> {
  success: boolean;
  data: T;
  message?: string;
}

export const underwritingManualsApi = {
  async list(): Promise<UnderwritingManualListData> {
    const res = await api.get<Envelope<UnderwritingManualListData>>("/admin/underwriting-manuals");
    return res.data.data;
  },

  async upload(
    file: File,
    metadata: UnderwritingManualUploadPayload,
  ): Promise<UnderwritingManual> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("metadata", JSON.stringify(metadata));
    const res = await api.post<Envelope<UnderwritingManual>>(
      "/admin/underwriting-manuals",
      formData,
    );
    return res.data.data;
  },

  async scan(): Promise<UnderwritingManualScanResult> {
    const res = await api.post<Envelope<UnderwritingManualScanResult>>(
      "/admin/underwriting-manuals/scan",
    );
    return res.data.data;
  },

  async reindex(): Promise<Record<string, number>> {
    const res = await api.post<Envelope<Record<string, number>>>(
      "/admin/underwriting-manuals/reindex",
    );
    return res.data.data;
  },

  async update(
    manualId: number,
    payload: UnderwritingManualUpdatePayload,
  ): Promise<UnderwritingManual> {
    const res = await api.patch<Envelope<UnderwritingManual>>(
      `/admin/underwriting-manuals/${manualId}`,
      payload,
    );
    return res.data.data;
  },

  async replaceFile(
    manualId: number,
    file: File,
    options?: { edition?: string | null; effective_date?: string | null },
  ): Promise<UnderwritingManual> {
    const formData = new FormData();
    formData.append("file", file);
    if (options?.edition !== undefined && options.edition !== null) {
      formData.append("edition", options.edition);
    }
    if (options?.effective_date !== undefined && options.effective_date !== null) {
      formData.append("effective_date", options.effective_date);
    }
    const res = await api.post<Envelope<UnderwritingManual>>(
      `/admin/underwriting-manuals/${manualId}/replace`,
      formData,
    );
    return res.data.data;
  },

  async delete(manualId: number): Promise<void> {
    await api.delete(`/admin/underwriting-manuals/${manualId}`);
  },

  async fetchPdfBlob(manualId: number, download = false): Promise<Blob> {
    const res = await api.get<Blob>(`/admin/underwriting-manuals/${manualId}/file`, {
      params: { download },
      responseType: "blob",
    });
    return res.data;
  },
};
