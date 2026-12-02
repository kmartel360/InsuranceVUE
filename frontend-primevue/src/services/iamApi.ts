import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type IamUser = components["schemas"]["IamUserResponse"];
export type IamRole = components["schemas"]["IamRoleResponse"];
export type IamRoleSummary = components["schemas"]["IamRoleSummary"];
export type EffectiveAccess = components["schemas"]["EffectiveAccessResponse"];
export type PermissionDefinition = components["schemas"]["PermissionDefinitionResponse"];
export type IamOverview = components["schemas"]["IamOverviewResponse"];
export type IamAuditLogItem = components["schemas"]["IamAuditLogItem"];
export type IamAuditLogsResponse = components["schemas"]["IamAuditLogsResponse"];
export type UserSession = components["schemas"]["UserSessionResponse"];
export type AdminActiveSession = components["schemas"]["AdminActiveSessionResponse"];
export type AdminActiveSessionsResponse = components["schemas"]["AdminActiveSessionsResponse"];
export type UsersListResponse = components["schemas"]["UsersListResponse"];
export type AdminCreateUserPayload = components["schemas"]["AdminCreateUserRequest"];
export type AdminUpdateUserPayload = components["schemas"]["AdminUpdateUserRequest"];
export type UpdateSelfProfilePayload = components["schemas"]["UpdateSelfProfileRequest"];
export type ChangeSelfPasswordPayload = components["schemas"]["ChangeSelfPasswordRequest"];
export type UpdateBranchAccessPayload = components["schemas"]["UpdateBranchAccessRequest"];
export type CreateRolePayload = components["schemas"]["CreateRoleRequest"];
export type UpdateRolePayload = components["schemas"]["UpdateRoleRequest"];
export type AuthProviderInfo = components["schemas"]["AuthProviderInfo"];
export type PersonalInfo = components["schemas"]["PersonalInfoResponse"];
export type BranchRef = components["schemas"]["BranchRefResponse"];

export interface IamUsersFilterParams {
  page?: number;
  per_page?: number;
  search?: string;
  active?: string | boolean;
  role?: string;
  brokerage_id?: number | string;
  scope?: string;
}

export interface IamAuditLogsParams {
  page?: number;
  per_page?: number;
  operation?: string;
  operator?: string;
}

export interface IamSessionsParams {
  page?: number;
  per_page?: number;
  search?: string;
  user_id?: number;
}

export function sessionDeviceIcon(deviceLabel: string | null | undefined): string {
  const lower = (deviceLabel || "").toLowerCase();
  if (lower.includes("iphone") || lower.includes("android")) return "pi pi-mobile";
  if (lower.includes("ipad") || lower.includes("tablet")) return "pi pi-tablet";
  return "pi pi-desktop";
}

const iamApi = {
  async getMe(): Promise<IamUser> {
    const { data } = await api.get<IamUser>("/users/me");
    return data;
  },

  async updateMe(payload: UpdateSelfProfilePayload): Promise<IamUser> {
    const { data } = await api.put<IamUser>("/users/me", payload);
    return data;
  },

  async changeMyPassword(
    payload: ChangeSelfPasswordPayload,
  ): Promise<components["schemas"]["MessageResponse"]> {
    const { data } = await api.post<components["schemas"]["MessageResponse"]>(
      "/users/me/change-password",
      payload,
    );
    return data;
  },

  async getMySessions(): Promise<UserSession[]> {
    const { data } = await api.get<components["schemas"]["UserSessionsEnvelope"]>(
      "/users/me/sessions",
    );
    return data.data;
  },

  async revokeMyOtherSessions(): Promise<components["schemas"]["RevokeSessionsResponse"]> {
    const { data } = await api.post<components["schemas"]["RevokeSessionsResponse"]>(
      "/users/me/sessions/revoke-others",
    );
    return data;
  },

  async revokeMySession(sessionId: number): Promise<components["schemas"]["MessageResponse"]> {
    const { data } = await api.delete<components["schemas"]["MessageResponse"]>(
      `/users/me/sessions/${sessionId}`,
    );
    return data;
  },

  async getOverview(): Promise<IamOverview> {
    const { data } = await api.get<IamOverview>("/iam/overview");
    return data;
  },

  async getPermissions(): Promise<PermissionDefinition[]> {
    const { data } = await api.get<components["schemas"]["PermissionCatalogueResponse"]>(
      "/iam/permissions",
    );
    return data.data;
  },

  async getUsers(params?: IamUsersFilterParams): Promise<UsersListResponse> {
    const { data } = await api.get<UsersListResponse>("/users", { params });
    return data;
  },

  async getUsersByBranch(
    branchId: number,
    params?: { is_active?: string | boolean; user_level?: string },
  ): Promise<IamUser[]> {
    const { data } = await api.get<components["schemas"]["UsersByBranchResponse"]>(
      `/users/by-branch/${branchId}`,
      { params },
    );
    return data.users;
  },

  async updateUser(
    userId: number,
    payload: AdminUpdateUserPayload,
  ): Promise<components["schemas"]["UserMutationResponse"]> {
    const { data } = await api.put<components["schemas"]["UserMutationResponse"]>(
      `/users/${userId}`,
      payload,
    );
    return data;
  },

  async updateBranchAccess(
    userId: number,
    payload: UpdateBranchAccessPayload,
  ): Promise<components["schemas"]["BranchAccessUpdateResponse"]> {
    const { data } = await api.put<components["schemas"]["BranchAccessUpdateResponse"]>(
      `/users/${userId}/branch-access`,
      payload,
    );
    return data;
  },

  async deactivateUser(userId: number): Promise<components["schemas"]["DeactivateUserResponse"]> {
    const { data } = await api.delete<components["schemas"]["DeactivateUserResponse"]>(
      `/users/${userId}`,
    );
    return data;
  },

  async resetPassword(
    userId: number,
    newPassword: string,
  ): Promise<components["schemas"]["PasswordResetResponse"]> {
    const { data } = await api.post<components["schemas"]["PasswordResetResponse"]>(
      `/users/${userId}/reset-password`,
      { new_password: newPassword },
    );
    return data;
  },

  async getAllSessions(params?: IamSessionsParams): Promise<AdminActiveSessionsResponse> {
    const { data } = await api.get<AdminActiveSessionsResponse>("/iam/sessions", { params });
    return data;
  },

  async revokeSessionById(sessionId: number): Promise<components["schemas"]["MessageResponse"]> {
    const { data } = await api.delete<components["schemas"]["MessageResponse"]>(
      `/iam/sessions/${sessionId}`,
    );
    return data;
  },

  async getUserSessions(userId: number): Promise<UserSession[]> {
    const { data } = await api.get<components["schemas"]["UserSessionsEnvelope"]>(
      `/iam/users/${userId}/sessions`,
    );
    return data.data;
  },

  async revokeUserSessions(
    userId: number,
  ): Promise<components["schemas"]["RevokeSessionsResponse"]> {
    const { data } = await api.post<components["schemas"]["RevokeSessionsResponse"]>(
      `/iam/users/${userId}/revoke-sessions`,
    );
    return data;
  },

  async getRoles(): Promise<IamRole[]> {
    const { data } = await api.get<components["schemas"]["RolesListResponse"]>("/iam/roles");
    return data.data;
  },

  async createRole(payload: CreateRolePayload): Promise<IamRole> {
    const { data } = await api.post<components["schemas"]["RoleEnvelope"]>("/iam/roles", payload);
    return data.data;
  },

  async updateRole(roleId: number, payload: UpdateRolePayload): Promise<IamRole> {
    const { data } = await api.put<components["schemas"]["RoleEnvelope"]>(
      `/iam/roles/${roleId}`,
      payload,
    );
    return data.data;
  },

  async deleteRole(roleId: number): Promise<void> {
    await api.delete(`/iam/roles/${roleId}`);
  },

  async getAuditLogs(params?: IamAuditLogsParams): Promise<IamAuditLogsResponse> {
    const { data } = await api.get<IamAuditLogsResponse>("/iam/audit-logs", { params });
    return data;
  },
};

export default iamApi;
