import { ref } from "vue";

export interface ApiErrorState {
  visible: boolean;
  status?: number;
  url?: string;
  detail: string;
  raw?: unknown;
}

// Reactive singleton — ApiErrorDialog reads this directly
export const errorState = ref<ApiErrorState>({ visible: false, detail: "" });

export function showApiError(
  status: number | undefined,
  url: string,
  detail: string,
  raw?: unknown,
) {
  errorState.value = {
    visible: true,
    ...(status !== undefined && { status }),
    url,
    detail,
    ...(raw !== undefined && { raw }),
  };
}
