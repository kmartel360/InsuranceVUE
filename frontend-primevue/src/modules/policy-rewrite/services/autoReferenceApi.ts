import { api } from "@/services/api";
import type { AppliedQuoteResult, AutoDriver } from "./autoEditor";

/** Read-only rewrite endpoints; never exposes legacy policy mutations. */
export const autoReferenceApi = {
  async parseQuote(file: File): Promise<AppliedQuoteResult> {
    const form = new FormData();
    form.append("file", file);
    const { data } = await api.post<{ success: boolean; data: AppliedQuoteResult }>(
      "/policy-rewrite/auto/parse-quote",
      form,
      { headers: { "Content-Type": "multipart/form-data" } },
    );
    return data.data;
  },

  async getLatestDriverForMember(
    memberId: number,
    excludeId?: number,
  ): Promise<{ data: AutoDriver | null; candidates?: AutoDriver[] }> {
    const { data } = await api.get<{
      data: AutoDriver | null;
      candidates?: AutoDriver[];
    }>(`/policy-rewrite/auto/members/${memberId}/driver-history`, {
      params: excludeId ? { exclude_id: excludeId } : undefined,
    });
    return {
      data: data.data,
      ...(data.candidates === undefined ? {} : { candidates: data.candidates }),
    };
  },
};
