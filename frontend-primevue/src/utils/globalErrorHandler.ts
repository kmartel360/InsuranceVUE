import { ref } from "vue";

export interface ApiErrorState {
  visible: boolean;
  status?: number;
  url?: string;
  requestId?: string;
  detail: string;
  raw?: unknown;
  isVersionConflict?: boolean;
}

// Reactive singleton — ApiErrorDialog reads this directly
export const errorState = ref<ApiErrorState>({ visible: false, detail: "" });

export function showApiError(
  status: number | undefined,
  url: string,
  detail: string,
  raw?: unknown,
  requestId?: string,
  options?: { isVersionConflict?: boolean },
) {
  errorState.value = {
    visible: true,
    ...(status !== undefined && { status }),
    url,
    ...(requestId ? { requestId } : {}),
    detail,
    ...(raw !== undefined && { raw }),
    isVersionConflict: Boolean(options?.isVersionConflict),
  };
}
