export interface CommercialMemberFormData {
  companyName: string;
  phones: Array<{ type: string; number: string }>;
  emails: Array<{ type: string; email: string }>;
  address1: string;
  address2: string;
  city: string;
  province: string;
  postal_code: string;
  isPrimary: boolean;
  notes: string | null;
}

export function buildCommercialMemberPayload(data: CommercialMemberFormData) {
  const addressEntry = data.address1.trim()
    ? [
        {
          type: "mailing" as const,
          is_primary: data.isPrimary,
          address1: data.address1.trim(),
          address2: data.address2.trim() || null,
          city: data.city.trim(),
          province: data.province,
          postal_code: data.postal_code.trim(),
        },
      ]
    : [];

  return {
    member_type: "entity" as const,
    company_name: data.companyName.trim() || null,
    relationship: null,
    first_name: null,
    last_name: null,
    dob: null,
    phones: data.phones,
    emails: data.emails,
    addresses: addressEntry,
    is_primary: data.isPrimary,
    notes: data.notes?.trim() || null,
  };
}
