import { api } from "@/services/api";

export interface UserRole {
  id: number;
  name: string;
  description: string | null;
}

export interface User {
  id: number;
  email: string;
  username: string | null;
  active: boolean;
  is_admin: boolean;
  roles: UserRole[];
  brokerage_id: number | null;
  branch_id: number | null;
  user_level: string | null;
  department: string | null;
  employment_type: string | null;
  employee_number: string | null;
  hire_date: string | null;
  license_number: string | null;
  license_expiry: string | null;
  license_province: string | null;
  // personal info may come flat or nested
  first_name?: string;
  middle_name?: string;
  last_name?: string;
  personal_info?: {
    first_name?: string;
    middle_name?: string;
    last_name?: string;
  };
}

export interface UsersListParams {
  page?: number;
  per_page?: number;
  search?: string;
  active?: string | boolean;
  role?: string;
  brokerage_id?: number | string;
}

export interface UsersListResponse {
  data: User[];
  total: number;
  page: number;
  total_pages?: number;
  totalPages?: number;
}

const userManagementApi = {
  async getUsers(params?: UsersListParams): Promise<UsersListResponse> {
    const res = await api.get("/users", { params });
    return res.data;
  },

  async getUser(id: number): Promise<User> {
    const res = await api.get(`/users/${id}`);
    // Backend returns { data: user }
    return res.data?.data ?? res.data;
  },

  async createUser(
    data: Partial<User> & { password?: string; confirmed?: boolean },
  ): Promise<{ success: boolean; user: User }> {
    const res = await api.post("/users", data);
    return res.data;
  },

  async updateUser(id: number, data: Partial<User>): Promise<{ success: boolean; user: User }> {
    const res = await api.put(`/users/${id}`, data);
    return res.data;
  },

  async deleteUser(id: number): Promise<{ success: boolean }> {
    const res = await api.delete(`/users/${id}`);
    return res.data;
  },

  async resetPassword(id: number, newPassword: string): Promise<{ success: boolean }> {
    const res = await api.post(`/users/${id}/reset-password`, { new_password: newPassword });
    return res.data;
  },

  async getRoles(): Promise<{ data: UserRole[] }> {
    const res = await api.get("/users/roles");
    return res.data;
  },
};

export default userManagementApi;
