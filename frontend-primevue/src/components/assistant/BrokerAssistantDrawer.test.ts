import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { reactive } from "vue";
import PrimeVue from "primevue/config";
import Tooltip from "primevue/tooltip";
import BrokerAssistantDrawer from "./BrokerAssistantDrawer.vue";
import { parseAssistantMarkdown } from "@/utils/assistantMarkdown";
import * as assistantApi from "@/services/brokerAssistantApi";

const mockRoute = reactive<{
  name: string;
  path: string;
  params: Record<string, string>;
}>({
  name: "policy-rewrite-auto-detail",
  path: "/accounts/894487/policy-rewrite/auto-quotes/42",
  params: { customerCode: "894487", quoteId: "42" },
});

const mockPush = vi.fn();

vi.mock("vue-router", () => ({
  useRoute: () => mockRoute,
  useRouter: () => ({ push: mockPush }),
}));

vi.mock("@/services/brokerAssistantApi", () => ({
  getBrokerAssistantStatus: vi.fn(),
  sendBrokerAssistantChat: vi.fn(),
}));

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  vi.clearAllMocks();
  mockRoute.name = "policy-rewrite-auto-detail";
  mockRoute.path = "/accounts/894487/policy-rewrite/auto-quotes/42";
  mockRoute.params = { customerCode: "894487", quoteId: "42" };

  if (typeof globalThis.ResizeObserver === "undefined") {
    globalThis.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }

  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

function mountDrawer(visible = true) {
  return mount(BrokerAssistantDrawer, {
    props: { visible },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: Tooltip },
      stubs: {
        // Render Drawer content inline in JSDOM instead of teleporting to body
        Drawer: {
          props: ["visible"],
          template:
            '<div v-if="visible" data-testid="broker-assistant-drawer"><slot name="header" /><slot /></div>',
        },
        MultiSelect: {
          props: ["modelValue", "options", "placeholder"],
          template: '<div data-testid="assistant-carrier-select">{{ placeholder }}</div>',
        },
      },
    },
  });
}

describe("parseAssistantMarkdown", () => {
  it("parses headings, lists, bold, citations, and keeps HTML safely as plain text", () => {
    const blocks = parseAssistantMarkdown(
      "### Summary\n- **Winter tires**: Eligible [Intact, p. 42]\n<script>alert(1)</script>",
    );
    expect(blocks[0]?.kind).toBe("heading");
    expect(blocks[1]?.kind).toBe("list");
    if (blocks[1]?.kind === "list") {
      const segs = blocks[1].items[0] ?? [];
      expect(segs.some((s) => s.kind === "strong" && s.text === "Winter tires")).toBe(true);
      expect(segs.some((s) => s.kind === "citation" && s.text === "Intact, p. 42")).toBe(true);
    }
    expect(blocks[2]?.kind).toBe("paragraph");
  });
});

describe("BrokerAssistantDrawer", () => {
  it("detects active account/policy context and sends chat with citations", async () => {
    vi.mocked(assistantApi.getBrokerAssistantStatus).mockResolvedValue({
      configured: true,
      key_source: "user",
      model: "gemini-3.8-flash",
      manuals: [
        { carrier: "Intact", filename: "Intact ON Personal Insurance Auto Manual.pdf", page_count: 203 },
        { carrier: "Aviva", filename: "aviva_auto_uw.pdf", page_count: 319 },
      ],
    });
    vi.mocked(assistantApi.sendBrokerAssistantChat).mockResolvedValue({
      reply: "**Eligibility:** Looks clean [Intact, p. 42].",
      model: "gemini-3.8-flash",
      key_source: "user",
      citations: [
        {
          carrier: "Intact",
          filename: "Intact ON Personal Insurance Auto Manual.pdf",
          page: 42,
          excerpt: "Winter tires must be installed from November to April.",
          score: 7.5,
        },
      ],
      page_context_used: {
        customer_code: "894487",
        customer_type: "personal",
        quote_id: 42,
        active_policy_label: "Intact Auto",
        active_insurer: "Intact",
        pii_redacted: true,
      },
      manuals_searched: true,
      usage: { prompt_tokens: 400, output_tokens: 40, total_tokens: 440 },
    });

    wrapper = mountDrawer(true);
    await flushPromises();

    expect(wrapper.get('[data-testid="assistant-page-context-toggle"]').text()).toContain(
      "Account 894487 · Policy #42",
    );

    const quickPrompts = wrapper.findAll('[data-testid="assistant-quick-prompt"]');
    expect(quickPrompts.length).toBeGreaterThanOrEqual(3);

    await quickPrompts[0]!.trigger("click");
    await flushPromises();

    expect(assistantApi.sendBrokerAssistantChat).toHaveBeenCalledWith(
      expect.objectContaining({
        include_page_context: true,
        page_context: expect.objectContaining({
          customer_code: "894487",
          quote_id: 42,
        }),
      }),
    );

    const messagesText = wrapper.get('[data-testid="assistant-messages"]').text();
    expect(messagesText).toContain("Looks clean");
    expect(messagesText).toContain("Intact, p. 42");
    expect(messagesText).toContain("Show underwriting manual excerpts (1)");

    // Expand citations and confirm verbatim excerpt appears
    await wrapper.get('[data-testid="assistant-citations"] button').trigger("click");
    expect(wrapper.get('[data-testid="assistant-citations"]').text()).toContain(
      "Winter tires must be installed from November to April.",
    );
  });

  it("shows configuration banner when Gemini API key is not connected", async () => {
    vi.mocked(assistantApi.getBrokerAssistantStatus).mockResolvedValue({
      configured: false,
      key_source: "none",
      model: "gemini-3.8-flash",
      manuals: [],
    });

    wrapper = mountDrawer(true);
    await flushPromises();

    expect(wrapper.find('[data-testid="assistant-unconfigured-banner"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Connect your Google Gemini API key");
  });
});
