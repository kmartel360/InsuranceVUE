import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

// ─── Types (Generated from FastAPI OpenAPI) ───────────────────────────────────

export type LineOfBusiness = components["schemas"]["LineOfBusinessResponse"];
export type Brokerage = components["schemas"]["BrokerageResponse"];
export type BrokerageCreatePayload = components["schemas"]["BrokerageCreateRequest"];
export type BrokerageUpdatePayload = components["schemas"]["BrokerageUpdateRequest"];
export type Branch = components["schemas"]["BranchResponse"];
export type BranchCreatePayload = components["schemas"]["BranchCreateRequest"];
export type BranchUpdatePayload = components["schemas"]["BranchUpdateRequest"];
export type BranchUser = components["schemas"]["BranchUserSummary"];
export type BrokerageAgreement = components["schemas"]["BrokerageAgreementResponse"];
export type BrokerageAgreementCreatePayload =
  components["schemas"]["BrokerageAgreementCreateRequest"];
export type BrokerageAgreementUpdatePayload =
  components["schemas"]["BrokerageAgreementUpdateRequest"];
export type UserAgreement = components["schemas"]["UserAgreementResponse"];
export type UserAgreementCreatePayload = components["schemas"]["UserAgreementCreateRequest"];
export type UserAgreementUpdatePayload = components["schemas"]["UserAgreementUpdateRequest"];
export type UnassignedUser = components["schemas"]["UnassignedUserSummary"];
export type BranchStats = components["schemas"]["BranchStatsResponse"];
export type BranchDetailResponse = components["schemas"]["BranchDetailResponse"];
export type BranchPerformanceResponse = components["schemas"]["BranchPerformanceResponse"];

// ─── LOB ─────────────────────────────────────────────────────────────────────

export const lobApi = {
  async list(params?: { include_inactive?: boolean }): Promise<LineOfBusiness[]> {
    const res = await api.get<LineOfBusiness[]>("/line-of-business", { params });
    return res.data;
  },

  async create(
    data: components["schemas"]["LineOfBusinessCreateRequest"],
  ): Promise<LineOfBusiness> {
    const res = await api.post<LineOfBusiness>("/line-of-business", data);
    return res.data;
  },

  async update(
    id: number,
    data: components["schemas"]["LineOfBusinessUpdateRequest"],
  ): Promise<LineOfBusiness> {
    const res = await api.put<LineOfBusiness>(`/line-of-business/${id}`, data);
    return res.data;
  },

  async remove(id: number): Promise<void> {
    await api.delete(`/line-of-business/${id}`);
  },
};

// ─── Brokerages ──────────────────────────────────────────────────────────────

export const brokeragesApi = {
  async list(params?: {
    search?: string;
    is_active?: boolean;
  }): Promise<components["schemas"]["BrokeragesListResponse"]> {
    const res = await api.get<components["schemas"]["BrokeragesListResponse"]>(
      "/organizations/brokerages",
      { params },
    );
    return res.data;
  },

  async create(
    data: BrokerageCreatePayload,
  ): Promise<components["schemas"]["BrokerageMutationResponse"]> {
    const res = await api.post<components["schemas"]["BrokerageMutationResponse"]>(
      "/organizations/brokerages",
      data,
    );
    return res.data;
  },

  async update(
    id: number,
    data: BrokerageUpdatePayload,
  ): Promise<components["schemas"]["BrokerageMutationResponse"]> {
    const res = await api.put<components["schemas"]["BrokerageMutationResponse"]>(
      `/organizations/brokerages/${id}`,
      data,
    );
    return res.data;
  },

  async remove(id: number): Promise<void> {
    await api.delete(`/organizations/brokerages/${id}`);
  },
};

// ─── Branches ────────────────────────────────────────────────────────────────

export const branchesApi = {
  async list(params?: {
    search?: string;
    is_active?: boolean;
    brokerage_id?: number;
  }): Promise<components["schemas"]["BranchesListResponse"]> {
    const res = await api.get<components["schemas"]["BranchesListResponse"]>(
      "/organizations/branches",
      { params },
    );
    return res.data;
  },

  async get(id: number): Promise<BranchDetailResponse> {
    const res = await api.get<BranchDetailResponse>(`/organizations/branches/${id}`);
    return res.data;
  },

  async create(
    data: BranchCreatePayload,
  ): Promise<components["schemas"]["BranchMutationResponse"]> {
    const res = await api.post<components["schemas"]["BranchMutationResponse"]>(
      "/organizations/branches",
      data,
    );
    return res.data;
  },

  async update(
    id: number,
    data: BranchUpdatePayload,
  ): Promise<components["schemas"]["BranchMutationResponse"] & { error?: string }> {
    const res = await api.put<components["schemas"]["BranchMutationResponse"]>(
      `/organizations/branches/${id}`,
      data,
    );
    return res.data;
  },

  async remove(
    id: number,
  ): Promise<components["schemas"]["OrganizationDeleteResponse"] & { error?: string }> {
    const res = await api.delete<components["schemas"]["OrganizationDeleteResponse"]>(
      `/organizations/branches/${id}`,
    );
    return res.data;
  },

  // Brokerage agreements
  async createBrokerageAgreement(
    branchId: number,
    data: BrokerageAgreementCreatePayload,
  ): Promise<components["schemas"]["BrokerageAgreementMutationResponse"]> {
    const res = await api.post<components["schemas"]["BrokerageAgreementMutationResponse"]>(
      `/organizations/branches/${branchId}/agreements/brokerage`,
      data,
    );
    return res.data;
  },

  async updateBrokerageAgreement(
    branchId: number,
    agrId: number,
    data: BrokerageAgreementUpdatePayload,
  ): Promise<components["schemas"]["BrokerageAgreementMutationResponse"]> {
    const res = await api.put<components["schemas"]["BrokerageAgreementMutationResponse"]>(
      `/organizations/branches/${branchId}/agreements/brokerage/${agrId}`,
      data,
    );
    return res.data;
  },

  async deleteBrokerageAgreement(
    branchId: number,
    agrId: number,
  ): Promise<components["schemas"]["OrganizationDeleteResponse"]> {
    const res = await api.delete<components["schemas"]["OrganizationDeleteResponse"]>(
      `/organizations/branches/${branchId}/agreements/brokerage/${agrId}`,
    );
    return res.data;
  },

  // User assignments
  async getUnassignedUsers(): Promise<components["schemas"]["UnassignedUsersResponse"]> {
    const res = await api.get<components["schemas"]["UnassignedUsersResponse"]>(
      "/organizations/users/unassigned",
    );
    return res.data;
  },

  async assignUser(
    branchId: number,
    userId: number,
  ): Promise<components["schemas"]["AssignUserResponse"]> {
    const res = await api.post<components["schemas"]["AssignUserResponse"]>(
      `/organizations/branches/${branchId}/users/${userId}/assign`,
    );
    return res.data;
  },

  async removeUser(
    branchId: number,
    userId: number,
  ): Promise<components["schemas"]["RemoveUserResponse"]> {
    const res = await api.delete<components["schemas"]["RemoveUserResponse"]>(
      `/organizations/branches/${branchId}/users/${userId}/remove`,
    );
    return res.data;
  },

  // User commission agreements
  async createUserAgreement(
    branchId: number,
    data: UserAgreementCreatePayload,
  ): Promise<components["schemas"]["UserAgreementMutationResponse"] & { error?: string }> {
    const res = await api.post<components["schemas"]["UserAgreementMutationResponse"]>(
      `/organizations/branches/${branchId}/agreements/users`,
      data,
    );
    return res.data;
  },

  async updateUserAgreement(
    branchId: number,
    agrId: number,
    data: UserAgreementUpdatePayload,
  ): Promise<components["schemas"]["UserAgreementMutationResponse"] & { error?: string }> {
    const res = await api.put<components["schemas"]["UserAgreementMutationResponse"]>(
      `/organizations/branches/${branchId}/agreements/users/${agrId}`,
      data,
    );
    return res.data;
  },

  async deleteUserAgreement(
    branchId: number,
    agrId: number,
  ): Promise<components["schemas"]["OrganizationDeleteResponse"] & { error?: string }> {
    const res = await api.delete<components["schemas"]["OrganizationDeleteResponse"]>(
      `/organizations/branches/${branchId}/agreements/users/${agrId}`,
    );
    return res.data;
  },
};

// ─── User Commission Agreements (by user) ────────────────────────────────────

export const userAgreementsApi = {
  async getUserCommissionAgreements(
    userId: number,
    includeInactive = false,
    allBranches = true,
  ): Promise<components["schemas"]["UserAgreementsListResponse"]> {
    const res = await api.get<components["schemas"]["UserAgreementsListResponse"]>(
      `/organizations/users/${userId}/commission-agreements`,
      {
        params: {
          include_inactive: includeInactive,
          all_branches: allBranches,
        },
      },
    );
    return res.data;
  },
};
