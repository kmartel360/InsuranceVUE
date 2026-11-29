import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import LoginPage from "./LoginPage.vue";

const routerReplace = vi.fn();
const authLogin = vi.fn();

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn(), replace: routerReplace }),
  useRoute: () => ({ query: {} }),
  RouterLink: { props: ["to"], template: "<a :href='to'><slot /></a>" },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));
vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({ login: (...args: unknown[]) => authLogin(...args) }),
}));
vi.mock("@/services/googleAuthApi", () => ({
  googleAuthApi: { getLoginUrl: vi.fn() },
}));
vi.mock("@/composables/useCapacitor", () => ({
  isNative: false,
  isBiometricsAvailable: vi.fn().mockResolvedValue(false),
  authenticateWithBiometrics: vi.fn(),
  isBiometricUnlockEnabled: vi.fn().mockReturnValue(false),
  enableBiometricUnlock: vi.fn(),
  disableBiometricUnlock: vi.fn(),
  hapticSuccess: vi.fn(),
  hapticError: vi.fn(),
}));

const stubs = {
  Card: { template: "<div><slot name='content' /></div>" },
  InputText: {
    name: "InputText",
    inheritAttrs: true,
    props: ["modelValue", "invalid"],
    emits: ["update:modelValue"],
    template:
      "<input :value='modelValue' @input=\"$emit('update:modelValue', $event.target.value)\" />",
  },
  Password: {
    name: "Password",
    props: ["modelValue", "inputId", "inputProps", "feedback", "toggleMask", "invalid"],
    emits: ["update:modelValue"],
    template:
      "<div class='p-password'><input :id='inputId' :name='inputProps?.name' :autocomplete='inputProps?.autocomplete' type='password' :value='modelValue' @input=\"$emit('update:modelValue', $event.target.value)\" /></div>",
  },
  Checkbox: {
    name: "Checkbox",
    props: ["modelValue", "inputId", "binary"],
    emits: ["update:modelValue"],
    template:
      "<input type='checkbox' :id='inputId' :checked='modelValue' @change=\"$emit('update:modelValue', $event.target.checked)\" />",
  },
  Button: {
    props: ["label", "type", "loading"],
    template: "<button :type='type'>{{ label }}</button>",
  },
  Message: { template: "<div><slot /></div>" },
  Divider: { template: "<div><slot /></div>" },
};

describe("LoginPage", () => {
  beforeEach(() => {
    localStorage.clear();
    routerReplace.mockReset();
    authLogin.mockReset().mockResolvedValue(undefined);
  });

  it("uses Chromium-compatible username/current-password autofill attributes and binds label ids to real inputs", () => {
    const wrapper = mount(LoginPage, { global: { stubs } });
    try {
      const form = wrapper.find("form");
      expect(form.attributes("method")).toBe("post");
      expect(form.attributes("autocomplete")).toBe("on");

      const emailInput = wrapper.find("input#email");
      expect(emailInput.exists()).toBe(true);
      expect(emailInput.attributes("type")).toBe("email");
      expect(emailInput.attributes("name")).toBe("username");
      expect(emailInput.attributes("autocomplete")).toBe("username");

      const passwordInput = wrapper.find("input#password");
      expect(passwordInput.exists()).toBe(true);
      expect(passwordInput.attributes("name")).toBe("password");
      expect(passwordInput.attributes("autocomplete")).toBe("current-password");
    } finally {
      wrapper.unmount();
    }
  });

  it("persists rememberMe and email when checked, and clears saved email when unchecked", async () => {
    const wrapper = mount(LoginPage, { global: { stubs } });
    try {
      await wrapper.find("input#email").setValue("broker@example.com");
      await wrapper.find("input#password").setValue("SuperSecret123!");
      await wrapper.find("form").trigger("submit");
      await flushPromises();

      expect(authLogin).toHaveBeenCalledWith("broker@example.com", "SuperSecret123!", true);
      expect(localStorage.getItem("icm_remember_me")).toBe("true");
      expect(localStorage.getItem("icm_remembered_email")).toBe("broker@example.com");
      expect(routerReplace).toHaveBeenCalledWith("/dashboard");
    } finally {
      wrapper.unmount();
    }

    // Re-mounting restores saved email and checked state
    const remounted = mount(LoginPage, { global: { stubs } });
    try {
      expect((remounted.find("input#email").element as HTMLInputElement).value).toBe(
        "broker@example.com",
      );
      expect((remounted.find("input#rememberMe").element as HTMLInputElement).checked).toBe(true);

      // Uncheck remember me and submit — clears remembered email
      await remounted.find("input#rememberMe").setValue(false);
      await remounted.find("input#password").setValue("SuperSecret123!");
      await remounted.find("form").trigger("submit");
      await flushPromises();

      expect(authLogin).toHaveBeenLastCalledWith("broker@example.com", "SuperSecret123!", false);
      expect(localStorage.getItem("icm_remember_me")).toBe("false");
      expect(localStorage.getItem("icm_remembered_email")).toBeNull();
    } finally {
      remounted.unmount();
    }
  });
});
