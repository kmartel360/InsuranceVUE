import { api } from "@/services/api";

// ─── Types ─────────────────────────────────────────────────────────────────

export interface DocumentCategory {
  id: number;
  name: string;
  description: string | null;
  category_type: "client_document" | "tax_document" | "general";
  requires_policy: boolean;
  sort_order: number;
  is_active: boolean;
  document_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface DocumentCategoryForm {
  name: string;
  description: string;
  category_type: "client_document" | "tax_document" | "general";
  requires_policy: boolean;
  sort_order: number;
  is_active: boolean;
}

export interface CategoryOrder {
  id: number;
  sort_order: number;
}

// ─── API calls ─────────────────────────────────────────────────────────────

/** Fetch all categories including inactive ones */
export async function getAllCategories(): Promise<DocumentCategory[]> {
  const res = await api.get<{ data: DocumentCategory[]; total: number }>("/document-categories", {
    params: { active_only: false },
  });
  return res.data.data;
}

/** Create a new document category */
export async function createCategory(data: DocumentCategoryForm): Promise<DocumentCategory> {
  const res = await api.post<{ message: string; category: DocumentCategory }>(
    "/document-categories",
    data,
  );
  return res.data.category;
}

/** Update an existing document category */
export async function updateCategory(
  id: number,
  data: Partial<DocumentCategoryForm>,
): Promise<DocumentCategory> {
  const res = await api.put<{ message: string; category: DocumentCategory }>(
    `/document-categories/${id}`,
    data,
  );
  return res.data.category;
}

/** Delete a category (only allowed when document_count === 0) */
export async function deleteCategory(id: number): Promise<{ message: string }> {
  const res = await api.delete<{ message: string }>(`/document-categories/${id}`);
  return res.data;
}

/** Toggle a category's active / inactive status */
export async function toggleCategoryActive(id: number): Promise<DocumentCategory> {
  const res = await api.post<{ message: string; category: DocumentCategory }>(
    `/document-categories/${id}/toggle-active`,
  );
  return res.data.category;
}

/** Batch-update sort_order values after drag-and-drop reorder */
export async function reorderCategories(categories: CategoryOrder[]): Promise<{ message: string }> {
  const res = await api.post<{ message: string }>("/document-categories/reorder", { categories });
  return res.data;
}
