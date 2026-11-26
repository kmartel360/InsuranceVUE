import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type UserRole = components["schemas"]["IamRoleResponse"];
export type User = components["schemas"]["IamUserResponse"];
export type UsersListResponse = components["schemas"]["UsersListResponse"];
export type AdminCreateUserPayload = components["schemas"]["AdminCreateUserRequest"];
export type AdminUpdateUserPayload = components["schemas"]["AdminUpdateUserRequest"];

export interface UsersListParams {
  page?: number;
  per_page?: number;
  search?: string;
  active?: string | boolean;
  role?: string;
  brokerage_id?: number | string;
  scope?: string;
}

const userManagementApi = {
  async getUsers(params?: UsersListParams): Promise<UsersListResponse> {
    const res = await api.get<UsersListResponse>("/users", { params });
    return res.data;
  },

  async getUser(id: number): Promise<User> {
    const res = await api.get<components["schemas"]["UserDetailEnvelope"]>(`/users/${id}`);
    return res.data.data;
  },

  async createUser(
    data: AdminCreateUserPayload,
  ): Promise<components["schemas"]["UserMutationResponse"]> {
    const res = await api.post<components["schemas"]["UserMutationResponse"]>("/users", data);
    return res.data;
  },

  async updateUser(
    id: number,
    data: AdminUpdateUserPayload,
  ): Promise<components["schemas"]["UserMutationResponse"]> {
    const res = await api.put<components["schemas"]["UserMutationResponse"]>(`/users/${id}`, data);
    return res.data;
  },

  async deleteUser(id: number): Promise<components["schemas"]["DeactivateUserResponse"]> {
    const res = await api.delete<components["schemas"]["DeactivateUserResponse"]>(`/users/${id}`);
    return res.data;
  },

  async resetPassword(
    id: number,
    newPassword: string,
  ): Promise<components["schemas"]["PasswordResetResponse"]> {
    const res = await api.post<components["schemas"]["PasswordResetResponse"]>(
      `/users/${id}/reset-password`,
      { new_password: newPassword },
    );
    return res.data;
  },

  async getRoles(): Promise<components["schemas"]["RolesListResponse"]> {
    const res = await api.get<components["schemas"]["RolesListResponse"]>("/users/roles");
    return res.data;
  },
};

export default userManagementApi;
