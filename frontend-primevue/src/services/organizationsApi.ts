import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface LineOfBusiness {
  id: number;
  name: string;
  commission_rate: number | null;
  raw_lobs: string | null;
  is_active: boolean;
  business_segment: "personal" | "commercial" | null;
  coverage_type: "auto" | "home" | "commercial" | null;
  // Explicit admin-built CoverageTemplate assigned to this LOB — takes priority
  // over coverage_type/name-matching when resolving which coverage page/template to use.
  coverage_template_id: number | null;
  coverage_template_name?: string | null;
  coverage_builder_rewrite_form_id?: number | null;
  coverage_builder_rewrite_form_name?: string | null;
}

export interface Brokerage {
  id: number;
  name: string;
  code: string;
  legal_name: string | null;
  address: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  is_active: boolean;
}

export interface Branch {
  id: number;
  name: string;
  code: string;
  office_code: string;
  brokerage_id: number;
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  phone: string | null;
  email: string | null;
  is_active: boolean;
}

export interface BranchUser {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  is_active: boolean;
}

export interface BrokerageAgreement {
  id: number;
  transaction_type: "NBS" | "RWL";
  brokerage_percentage: number;
  branch_percentage: number;
  effective_date: string;
  end_date: string | null;
  is_active: boolean;
  notes: string | null;
}

export interface UserAgreement {
  id: number;
  user_id: number;
  transaction_type: "NBS" | "RWL";
  user_percentage: number;
  effective_date: string;
  end_date: string | null;
  is_active: boolean;
  notes: string | null;
  user: {
    id: number;
    username: string;
    first_name: string;
    last_name: string;
    email: string;
  };
}

export interface UnassignedUser {
  id: number;
  username: string;
  full_name: string;
  email: string;
}

export interface BranchStats {
  total_users: number;
  active_users: number;
  total_policies: number;
  monthly_premium: number;
}

export interface BranchDetailResponse {
  success: boolean;
  branch: Branch;
  brokerage: Brokerage;
  users: BranchUser[];
  stats: BranchStats;
  brokerage_agreements: BrokerageAgreement[];
  user_agreements: UserAgreement[];
}

// ─── LOB ─────────────────────────────────────────────────────────────────────

export const lobApi = {
  async list(): Promise<LineOfBusiness[]> {
    const res = await api.get("/line-of-business");
    return res.data;
  },

  async create(data: Omit<LineOfBusiness, "id">): Promise<LineOfBusiness> {
    const res = await api.post("/line-of-business", data);
    return res.data;
  },

  async update(id: number, data: Partial<Omit<LineOfBusiness, "id">>): Promise<LineOfBusiness> {
    const res = await api.put(`/line-of-business/${id}`, data);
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
  }): Promise<{ brokerages: Brokerage[]; count: number }> {
    const res = await api.get("/organizations/brokerages", { params });
    return res.data;
  },

  async create(data: Omit<Brokerage, "id">): Promise<{ brokerage: Brokerage; success: boolean }> {
    const res = await api.post("/organizations/brokerages", data);
    return res.data;
  },

  async update(
    id: number,
    data: Partial<Omit<Brokerage, "id">>,
  ): Promise<{ brokerage: Brokerage; success: boolean }> {
    const res = await api.put(`/organizations/brokerages/${id}`, data);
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
  }): Promise<{ branches: Branch[]; count: number }> {
    const res = await api.get("/organizations/branches", { params });
    return res.data;
  },

  async get(id: number): Promise<BranchDetailResponse> {
    const res = await api.get(`/organizations/branches/${id}`);
    return res.data;
  },

  async create(data: Omit<Branch, "id">): Promise<{ branch: Branch; success: boolean }> {
    const res = await api.post("/organizations/branches", data);
    return res.data;
  },

  async update(
    id: number,
    data: Partial<Omit<Branch, "id">>,
  ): Promise<{ branch: Branch; success: boolean; error?: string }> {
    const res = await api.put(`/organizations/branches/${id}`, data);
    return res.data;
  },

  async remove(id: number): Promise<{ success: boolean; error?: string }> {
    const res = await api.delete(`/organizations/branches/${id}`);
    return res.data;
  },

  // Brokerage agreements
  async createBrokerageAgreement(
    branchId: number,
    data: {
      transaction_type: "NBS" | "RWL";
      brokerage_percentage: number;
      effective_date: string;
      end_date?: string | null;
      notes?: string;
    },
  ): Promise<{ success: boolean }> {
    const res = await api.post(`/organizations/branches/${branchId}/agreements/brokerage`, data);
    return res.data;
  },

  async updateBrokerageAgreement(
    branchId: number,
    agrId: number,
    data: Record<string, unknown>,
  ): Promise<{ success: boolean }> {
    const res = await api.put(
      `/organizations/branches/${branchId}/agreements/brokerage/${agrId}`,
      data,
    );
    return res.data;
  },

  async deleteBrokerageAgreement(branchId: number, agrId: number): Promise<{ success: boolean }> {
    const res = await api.delete(
      `/organizations/branches/${branchId}/agreements/brokerage/${agrId}`,
    );
    return res.data;
  },

  // User assignments
  async getUnassignedUsers(): Promise<{ users: UnassignedUser[] }> {
    const res = await api.get("/organizations/users/unassigned");
    return res.data;
  },

  async assignUser(branchId: number, userId: number): Promise<{ success: boolean }> {
    const res = await api.post(`/organizations/branches/${branchId}/users/${userId}/assign`);
    return res.data;
  },

  async removeUser(branchId: number, userId: number): Promise<{ success: boolean }> {
    const res = await api.delete(`/organizations/branches/${branchId}/users/${userId}/remove`);
    return res.data;
  },

  // User commission agreements
  async createUserAgreement(
    branchId: number,
    data: {
      transaction_type: "NBS" | "RWL";
      user_percentage: number;
      user_id: number;
      effective_date: string;
      end_date?: string | null;
      notes?: string;
    },
  ): Promise<{ success: boolean; error?: string }> {
    const res = await api.post(`/organizations/branches/${branchId}/agreements/users`, data);
    return res.data;
  },

  async updateUserAgreement(
    branchId: number,
    agrId: number,
    data: Record<string, unknown>,
  ): Promise<{ success: boolean; error?: string }> {
    const res = await api.put(
      `/organizations/branches/${branchId}/agreements/users/${agrId}`,
      data,
    );
    return res.data;
  },

  async deleteUserAgreement(
    branchId: number,
    agrId: number,
  ): Promise<{ success: boolean; error?: string }> {
    const res = await api.delete(`/organizations/branches/${branchId}/agreements/users/${agrId}`);
    return res.data;
  },
};

// ─── User Commission Agreements (by user) ────────────────────────────────────

export const userAgreementsApi = {
  async getUserCommissionAgreements(
    userId: number,
    allBranches?: boolean,
  ): Promise<{ agreements: UserAgreement[] }> {
    const res = await api.get(`/organizations/users/${userId}/commission-agreements`, {
      params: allBranches ? { all_branches: true } : undefined,
    });
    return res.data;
  },
};
