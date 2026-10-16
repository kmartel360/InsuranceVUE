import { api } from "@/services/api";

export interface CommAppSignOff {
  id: number;
  name: string;
  description: string | null;
  category: string;
  original_filename: string;
  file_size: number | null;
  placeholders: string[];
  is_active: boolean;
  order_priority: number;
  created_at: string;
  updated_at: string;
}

export const commappSignoffsApi = {
  list(includeInactive = false): Promise<{ data: CommAppSignOff[]; categories: string[] }> {
    return api
      .get("/commapp-signoffs/", { params: { include_inactive: includeInactive } })
      .then((r) => r.data);
  },

  get(id: number): Promise<CommAppSignOff> {
    return api.get(`/commapp-signoffs/${id}`).then((r) => r.data.data);
  },

  upload(
    file: File,
    name: string,
    category: string,
    description?: string,
  ): Promise<CommAppSignOff> {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("name", name);
    fd.append("category", category);
    if (description) fd.append("description", description);
    return api.post("/commapp-signoffs/", fd).then((r) => r.data.data);
  },

  update(
    id: number,
    payload: Partial<
      Pick<CommAppSignOff, "name" | "description" | "category" | "is_active" | "order_priority">
    >,
  ): Promise<CommAppSignOff> {
    return api.put(`/commapp-signoffs/${id}`, payload).then((r) => r.data.data);
  },

  del(id: number): Promise<void> {
    return api.delete(`/commapp-signoffs/${id}`).then(() => undefined);
  },
};
