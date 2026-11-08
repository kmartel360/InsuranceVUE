import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import RadioButton from "primevue/radiobutton";
import RewriteIssueDialog from "./RewriteIssueDialog.vue";
import type {
  PolicyRewriteLineQuote,
  PolicyRewriteRevisionDetail,
  RewriteContractSnapshot,
} from "@/services/policyRewriteApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), issue: vi.fn(), review: vi.fn() }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    getRevisions: mocks.get,
    issueQuote: mocks.issue,
    reviewQuote: mocks.review,
  },
}));
const quote: PolicyRewriteLineQuote = {
  id: 9,
  version: 4,
  client_customer_code: "123456",
  status: "quote",
  policy_number: "RW-AUTO-9",
  insurance_company_id: 1,
  insurance_company_name: "Saved Insurer",
  line_of_business_id: 2,
  line_of_business_name: "Personal Auto",
  commission_agreement_id: 1,
  brokerage_branch_agreement_id: 3,
  user_commission_agreement_id: 6,
  brokerage_id: 4,
  branch_id: 5,
  writing_user_id: 7,
  start_date: "2026-12-01",
  expiry_date: "2027-12-01",
  premium: 6611,
  statement_month: "2026-12",
  named_insureds: [],
  coverage_type: "auto",
  contract_data: { vehicles: [], drivers: [] },
  commission_basis: {
    company: { id: 1, name: "Saved Insurer", rate: "0.1250", label: "Saved agreement" },
    line_of_business: { id: 2, name: "Personal Auto" },
    brokerage: { agreement_id: 3, id: 4, percentage: "10" },
    branch: { id: 5, percentage: "25" },
    agent: { agreement_id: 6, id: 7, percentage: "65", allow_chargeback: false },
    transaction_type: "NBS",
    effective_date: "2026-12-01",
  },
  notes: null,
  issued_at: null,
  created_at: null,
  updated_at: null,
  transaction: null,
};
function detail(): PolicyRewriteRevisionDetail<PolicyRewriteLineQuote["contract_data"]> {
  const snapshot: RewriteContractSnapshot<PolicyRewriteLineQuote["contract_data"]> = {
    quote_id: 9,
    policy_number: quote.policy_number,
    insurance_company_id: 1,
    line_of_business_id: 2,
    start_date: quote.start_date,
    expiry_date: quote.expiry_date,
    premium: "6611.00",
    statement_month: quote.statement_month,
    named_insureds: [],
    contract_data: quote.contract_data,
    policy_information: {},
    commission_basis: quote.commission_basis,
  };
  return structuredClone({
    quote_id: 9,
    version: 4,
    status: "quote",
    issued_at: null,
    transaction: null,
    revisions: [
      {
        id: 12,
        quote_version: 4,
        revision_type: "review",
        created_at: "2026-11-06T15:00:00",
        created_by_user_id: 1,
        contract_snapshot: snapshot,
      },
    ],
  });
}
let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.get.mockResolvedValue(detail());
  mocks.review.mockResolvedValue(undefined);
  mocks.issue.mockResolvedValue({ ...quote, status: "issued", version: 5 });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});
async function open() {
  wrapper = mount(RewriteIssueDialog, {
    props: { modelValue: true, quote, customerCode: "123456" },
    global: { plugins: [PrimeVue], stubs: { teleport: true } },
  });
  await flushPromises();
}
async function choose(value: "pending" | "finalize") {
  await wrapper
    .findAllComponents(RadioButton)
    .find((radio) => radio.props("value") === value)!
    .find("input")
    .setValue(true);
}
async function submit() {
  await wrapper.find("form").trigger("submit");
  await flushPromises();
}
describe("rewrite issue confirmation", () => {
  it("prepares a saved unreviewed quote automatically without a user review action", async () => {
    mocks.get.mockResolvedValueOnce({ ...detail(), revisions: [] }).mockResolvedValueOnce(detail());
    await open();
    expect(mocks.review).toHaveBeenCalledExactlyOnceWith("123456", 9, 4);
    expect(wrapper.text()).toContain("RW-AUTO-9");
    await choose("pending");
    await submit();
    expect(mocks.issue).toHaveBeenCalledExactlyOnceWith("123456", 9, 4, null);
  });
  it("loads the current reviewed snapshot and requires an explicit financial choice without issuing", async () => {
    await open();
    expect(mocks.get).toHaveBeenCalledWith("123456", 9);
    expect(wrapper.text()).toContain("RW-AUTO-9");
    expect(wrapper.text()).toContain("$6,611.00");
    expect(wrapper.text()).toContain("Saved Insurer");
    expect(
      wrapper
        .findAll<HTMLInputElement>("input[type=radio]")
        .every((input) => !input.element.checked),
    ).toBe(true);
    expect(
      wrapper
        .findAllComponents(Button)
        .find((button) => button.props("label") === "Issue policy")!
        .attributes("disabled"),
    ).toBeDefined();
    expect(mocks.issue).not.toHaveBeenCalled();
    await submit();
    expect(wrapper.text()).toContain("Choose whether to finalize");
    expect(mocks.issue).not.toHaveBeenCalled();
  });
  it("explicitly issues pending even when the quote already contains a statement month", async () => {
    await open();
    await choose("pending");
    expect(wrapper.text()).toContain("no statement month or commission amounts");
    await submit();
    expect(mocks.issue).toHaveBeenCalledExactlyOnceWith("123456", 9, 4, null);
    expect(wrapper.emitted("issued")).toHaveLength(1);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
    expect(quote.statement_month).toBe("2026-12");
  });
  it("uses only the selected month and saved premium/agreements in a single issue request", async () => {
    const saved = detail();
    mocks.get.mockResolvedValue(saved);
    await open();
    await choose("finalize");
    expect(wrapper.find<HTMLInputElement>("input[type=month]").element.value).toBe("2026-12");
    expect(wrapper.text()).toContain("12.5%");
    expect(wrapper.text()).toContain("Finalized financials are read-only");
    await wrapper.find("input[type=month]").setValue("2027-01");
    await submit();
    expect(mocks.issue).toHaveBeenCalledExactlyOnceWith("123456", 9, 4, {
      statement_month: "2027-01",
    });
    expect(mocks.get).toHaveBeenCalledTimes(1);
    expect(saved).toEqual(detail());
  });
  it("requires a valid month for finalization but not for pending", async () => {
    await open();
    await choose("finalize");
    await wrapper.find("input[type=month]").setValue("");
    await submit();
    expect(wrapper.text()).toContain("Enter a statement month in YYYY-MM format.");
    expect(mocks.issue).not.toHaveBeenCalled();
    await choose("pending");
    await submit();
    expect(mocks.issue).toHaveBeenCalledWith("123456", 9, 4, null);
  });
  it("cancels without issuing", async () => {
    await open();
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Cancel")!
      .trigger("click");
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
    expect(mocks.issue).not.toHaveBeenCalled();
  });
  it("retains financial inputs after failure and requires explicit retry", async () => {
    mocks.issue.mockRejectedValue({
      response: { status: 422, data: { message: "Financial validation failed." } },
    });
    await open();
    await choose("finalize");
    await wrapper.find("input[type=month]").setValue("2026-11");
    await submit();
    await vi.waitFor(() => expect(wrapper.text()).toContain("Financial validation failed."));
    expect(wrapper.find<HTMLInputElement>("input[type=month]").element.value).toBe("2026-11");
    expect(wrapper.emitted("issued")).toBeUndefined();
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect(mocks.issue).toHaveBeenCalledTimes(1);
    await submit();
    expect(mocks.issue).toHaveBeenCalledTimes(2);
  });
  it("blocks stale/conflicting retries and offers explicit reload without adopting a new version", async () => {
    mocks.issue.mockRejectedValue({
      response: { status: 409, data: { message: "Version conflict." } },
    });
    await open();
    await choose("finalize");
    await submit();
    await vi.waitFor(() => expect(wrapper.text()).toContain("Version conflict."));
    await submit();
    expect(mocks.issue).toHaveBeenCalledTimes(1);
    expect(mocks.get).toHaveBeenCalledTimes(1);
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Reload quotes")!
      .trigger("click");
    expect(wrapper.emitted("reload")).toHaveLength(1);
    expect(wrapper.emitted("issued")).toBeUndefined();
  });
  it.each(["stale", "issued", "unreviewed", "unknown-premium"] as const)(
    "blocks %s records before submitting",
    async (fault) => {
      const saved = detail();
      if (fault === "stale") saved.version = 5;
      if (fault === "issued") saved.status = "issued";
      if (fault === "unreviewed") saved.revisions = [];
      if (fault === "unknown-premium") saved.revisions[0].contract_snapshot.premium = null;
      mocks.get.mockResolvedValue(saved);
      await open();
      expect(
        wrapper
          .findAllComponents(Button)
          .some((button) => button.props("label") === "Reload quotes"),
      ).toBe(true);
      await submit();
      expect(mocks.issue).not.toHaveBeenCalled();
    },
  );
  it("accepts a known zero premium", async () => {
    const saved = detail();
    saved.revisions[0].contract_snapshot.premium = "0.00";
    mocks.get.mockResolvedValue(saved);
    await open();
    expect(wrapper.text()).toContain("$0.00");
    await choose("finalize");
    await submit();
    expect(mocks.issue).toHaveBeenCalledTimes(1);
  });
  it("prevents duplicate submissions and closing while issue is in progress", async () => {
    mocks.issue.mockReturnValue(new Promise(() => {}));
    await open();
    await choose("pending");
    await submit();
    await submit();
    wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Cancel")!
      .vm.$emit("click");
    expect(mocks.issue).toHaveBeenCalledTimes(1);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect(wrapper.find("fieldset").attributes("disabled")).toBeDefined();
  });
  it("reports loading failures and never issues without a reviewed summary", async () => {
    mocks.get.mockRejectedValue(new Error("offline"));
    await open();
    expect(wrapper.text()).toContain("Could not load the reviewed contract");
    await submit();
    expect(mocks.issue).not.toHaveBeenCalled();
  });
  it("resets the choice and month after cancel/reopen", async () => {
    await open();
    await choose("finalize");
    await wrapper.find("input[type=month]").setValue("2027-01");
    await wrapper.setProps({ modelValue: false });
    await wrapper.setProps({ modelValue: true });
    await flushPromises();
    expect(
      wrapper
        .findAll<HTMLInputElement>("input[type=radio]")
        .every((input) => !input.element.checked),
    ).toBe(true);
    await choose("finalize");
    expect(wrapper.find<HTMLInputElement>("input[type=month]").element.value).toBe("2026-12");
  });
});
