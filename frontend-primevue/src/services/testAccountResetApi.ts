import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type TestAccountResetPreview = components["schemas"]["TestAccountResetPreviewResponse"];
export type TestAccountResetState = components["schemas"]["TestAccountResetStateData"];
export type TestAccountResetResult = components["schemas"]["TestAccountResetResultData"];
export type PendingTestAccountReset = components["schemas"]["PendingTestAccountResetItem"];

export const testAccountResetApi = {
  async inspect(code: string): Promise<TestAccountResetState> {
    const { data } = await api.get<{ data: TestAccountResetState }>(`/accounts/${code}/test-reset`);
    return data.data;
  },
  async mark(
    code: string,
    version: number,
    confirmation: string,
    isTestData: boolean,
  ): Promise<Pick<TestAccountResetState, "is_test_data" | "version">> {
    const { data } = await api.put<{
      data: Pick<TestAccountResetState, "is_test_data" | "version">;
    }>(`/accounts/${code}/test-reset`, {
      version,
      confirmation_code: confirmation,
      is_test_data: isTestData,
    });
    return data.data;
  },
  async reset(
    code: string,
    preview: TestAccountResetPreview,
    confirmation: string,
  ): Promise<TestAccountResetResult> {
    const { data } = await api.delete<{ data: TestAccountResetResult }>(
      `/accounts/${code}/test-reset`,
      {
        data: {
          version: preview.version,
          preview_token: preview.preview_token,
          confirmation_code: confirmation,
        },
      },
    );
    return data.data;
  },
  async pending(): Promise<PendingTestAccountReset[]> {
    const { data } = await api.get<{ data: PendingTestAccountReset[] }>(
      "/test-account-resets/pending",
    );
    return data.data;
  },
  async retry(id: string): Promise<TestAccountResetResult> {
    const { data } = await api.post<{ data: TestAccountResetResult }>(
      `/test-account-resets/${id}/cleanup`,
    );
    return data.data;
  },
};
