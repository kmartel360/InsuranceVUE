import { describe, expect, it } from "vitest";
import {
  formatWorkQueueTiming,
  resolveWorkQueueTargetRoute,
  type WorkQueueItem,
} from "@/services/workQueueApi";

const baseItem = {
  customer_code: "100234",
  client_name: "Jane Doe",
  policy_number: "AUTO-100",
  subtitle: "AUTO-100 · Auto · Aviva",
};

describe("workQueueApi helpers", () => {
  it("resolves pending financial change items straight to the change route", () => {
    const item: WorkQueueItem = {
      ...baseItem,
      id: "pending_financial:primary:10",
      kind: "pending_financial",
      urgency: "overdue",
      due_date: "2026-10-01",
      days_delta: -40,
      title: "Policy Change (PCH) — Financials Pending",
      quote_id: 55,
      coverage_type: "home",
      contract_type: "home",
      meta: {
        ledger: "primary",
        transaction_id: 10,
        transaction_type: "PCH",
        effective_date: "2026-10-01",
        premium: null,
        change_id: 91,
        cancellation_id: null,
        days_pending: 40,
      },
    };

    expect(resolveWorkQueueTargetRoute(item)).toEqual({
      name: "policy-rewrite-home-changes",
      params: { customerCode: "100234", quoteId: 55 },
      query: { change: "91" },
    });
    expect(formatWorkQueueTiming(item)).toBe("40d pending");
  });

  it("resolves opening pending financials and renewals to the right rewrite detail route", () => {
    const commercialFin: WorkQueueItem = {
      ...baseItem,
      id: "pending_financial:primary:11",
      kind: "pending_financial",
      urgency: "due_soon",
      due_date: "2026-11-25",
      days_delta: 0,
      title: "New Business (NBS) — Financials Pending",
      quote_id: 77,
      coverage_type: "commercial",
      contract_type: "commercial",
      meta: {
        ledger: "primary",
        transaction_id: 11,
        transaction_type: "NBS",
        effective_date: "2026-11-25",
        premium: 2500,
        change_id: null,
        cancellation_id: null,
        days_pending: 0,
      },
    };

    const renewal: WorkQueueItem = {
      ...baseItem,
      id: "renewal:88",
      kind: "renewal",
      urgency: "due_soon",
      due_date: "2026-12-05",
      days_delta: 10,
      title: "Renewal — AUTO-100",
      quote_id: 88,
      coverage_type: "auto",
      contract_type: "auto",
      meta: {
        quote_id: 88,
        version: 2,
        renewal_status: "pending",
        expiry_date: "2026-12-05",
        line_of_business: "Auto",
        insurance_company: "Aviva",
        premium: 1500,
        at_risk_commission: 120,
      },
    };

    expect(resolveWorkQueueTargetRoute(commercialFin)).toBe("/accounts/100234?tab=policies");
    expect(formatWorkQueueTiming(commercialFin)).toBe("Effective today");

    const autoOpeningFin: WorkQueueItem = {
      ...commercialFin,
      id: "pending_financial:primary:12",
      quote_id: 78,
      coverage_type: "auto",
      contract_type: "auto",
    };
    expect(resolveWorkQueueTargetRoute(autoOpeningFin)).toEqual({
      name: "policy-rewrite-auto-detail",
      params: { customerCode: "100234", quoteId: 78 },
    });

    const lifecycleFin: WorkQueueItem = {
      ...commercialFin,
      id: "pending_financial:lifecycle:13",
      coverage_type: "auto",
      contract_type: "auto",
      meta: {
        ...commercialFin.meta,
        ledger: "lifecycle",
        transaction_type: "XLC",
        cancellation_id: 3,
      },
    };
    expect(resolveWorkQueueTargetRoute(lifecycleFin)).toBe("/accounts/100234?tab=policies");

    expect(resolveWorkQueueTargetRoute(renewal)).toEqual({
      name: "policy-rewrite-auto-detail",
      params: { customerCode: "100234", quoteId: 88 },
    });
    expect(formatWorkQueueTiming(renewal)).toBe("Expires in 10d");
  });

  it("resolves x-dates and activities to account tabs with clear timing labels", () => {
    const xDate: WorkQueueItem = {
      ...baseItem,
      id: "x_date:12",
      kind: "x_date",
      urgency: "overdue",
      due_date: "2026-11-22",
      days_delta: -3,
      title: "X-Date — Personal Auto",
      quote_id: 12,
      coverage_type: "auto",
      contract_type: "auto",
      meta: {
        quote_id: 12,
        version: 1,
        start_date: "2026-11-22",
        days_remaining: -3,
        line_of_business: "Personal Auto",
        insurance_company: "Aviva",
        premium: 1400,
        prospect_status: "prospect",
        do_not_solicit: false,
      },
    };

    const activity: WorkQueueItem = {
      ...baseItem,
      id: "activity:3",
      kind: "activity",
      urgency: "open",
      due_date: null,
      days_delta: null,
      title: "Follow up on proof of insurance",
      quote_id: null,
      coverage_type: null,
      contract_type: null,
      meta: {
        activity_id: 3,
        activity_type: "manual",
        priority: "medium",
        status: "open",
        follow_up_date: null,
        description: null,
        unscheduled: true,
      },
    };

    expect(resolveWorkQueueTargetRoute(xDate)).toBe("/accounts/100234?tab=quotes");
    expect(formatWorkQueueTiming(xDate)).toBe("3d overdue");
    expect(resolveWorkQueueTargetRoute(activity)).toBe("/accounts/100234?tab=activities");
    expect(formatWorkQueueTiming(activity)).toBe("Unscheduled");

    const standalone: WorkQueueItem = {
      ...activity,
      id: "activity:4",
      customer_code: null,
      client_name: null,
    };
    expect(resolveWorkQueueTargetRoute(standalone)).toBe("/activities?view=list");
  });
});
