import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import AccountEmailsTab from "./AccountEmailsTab.vue";
import { emailTemplatesApi } from "@/services/emailTemplatesApi";

let wrapper: VueWrapper | null = null;

afterEach(() => {
  wrapper?.unmount();
  wrapper = null;
  vi.restoreAllMocks();
});

describe("AccountEmailsTab", () => {
  it("loads account email history, expands message body, and emits reuse payload", async () => {
    const historySpy = vi.spyOn(emailTemplatesApi, "getHistory").mockResolvedValue({
      data: {
        total: 1,
        data: [
          {
            id: 42,
            user_id: 1,
            customer_code: "100001",
            policy_id: 9,
            activity_id: 77,
            template_key: "renewal",
            delivery_method: "outlook_eml",
            status: "exported",
            to_email: "jane@example.com",
            cc_emails: ["spouse@example.com"],
            bcc_emails: [],
            subject: "Your Auto Renewal",
            body_text: "Hi Jane,\n\nYour renewal is ready.",
            attachments: [{ filename: "Auto_Declarations.pdf", size_bytes: 1234 }],
            error_message: null,
            created_at: "2026-11-28T15:00:00Z",
          },
        ],
      },
    } as never);

    wrapper = mount(AccountEmailsTab, {
      props: { customerCode: "100001", canWrite: true },
      global: { plugins: [PrimeVue] },
    });
    await flushPromises();

    expect(historySpy).toHaveBeenCalledWith({ customer_code: "100001", limit: 100 });
    expect(wrapper.text()).toContain("Your Auto Renewal");
    expect(wrapper.text()).toContain("Outlook Draft (.eml)");
    expect(wrapper.text()).toContain("Auto_Declarations.pdf");

    // Click row to expand body & reveal Reuse button
    const rowBtn = wrapper.findAll("button").find((b) => b.text().includes("Your Auto Renewal"))!;
    await rowBtn.trigger("click");
    expect(wrapper.text()).toContain("Your renewal is ready.");

    const reuseBtn = wrapper.findAll("button").find((b) => b.text().includes("Reuse in Composer"))!;
    await reuseBtn.trigger("click");
    expect(wrapper.emitted("reuse")).toEqual([
      [
        {
          to: "jane@example.com",
          subject: "Your Auto Renewal",
          body: "Hi Jane,\n\nYour renewal is ready.",
          policyId: 9,
        },
      ],
    ]);
  });
});
