import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Tooltip from "primevue/tooltip";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import { newDriver, newVehicle, type AutoDriver } from "@/services/autoPolicyApi";
import DriverCard from "./DriverCard.vue";

vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));

let wrapper: VueWrapper;
beforeEach(() => {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

function open(
  compact = true,
  driver: AutoDriver = {
    ...newDriver(),
    first_name: "Jane",
    last_name: "Doe",
    member_id: 17,
  },
) {
  wrapper = mount(DriverCard, {
    props: {
      modelValue: driver,
      index: 0,
      compact,
      vehicles: [
        { ...newVehicle(), vehicle_uuid: "vehicle-one", year: 2027, make: "Honda", model: "Civic" },
      ],
    },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: Tooltip },
      stubs: { MemberFinderDialog: true },
    },
  });
  return wrapper;
}
function emitted() {
  return wrapper.emitted("update:modelValue")!.at(-1)![0] as AutoDriver;
}

describe("compact standard Auto driver card", () => {
  it("opens populated compact drivers and groups all history on the right without emitting", async () => {
    open();
    const details = wrapper.find(".driver-details-pane");
    const history = wrapper.find(".driver-history-pane");
    expect(wrapper.find(".driver-edit-columns").isVisible()).toBe(true);
    expect(details.text()).toContain("First Name");
    expect(details.text()).toContain("Vehicle assignments");
    const fields = details.find(".driver-details-fields");
    expect(fields.text()).toContain("First Name");
    expect(fields.text()).toContain("Vehicle assignments");
    expect(fields.text()).toContain("With Current Company Since");
    expect(details.find("h4").element.nextElementSibling).toBe(fields.element);
    expect(details.text()).not.toContain("Convictions");
    expect(
      history
        .findAll("p, h4")
        .map((heading) => heading.text())
        .filter((text) => text !== "None" && !text.startsWith("No ")),
    ).toEqual(["Convictions", "Claims", "Licence suspensions", "Coverage Lapses"]);
    expect(history.find("input").exists()).toBe(false);
    expect(wrapper.find(".p-card-title").text()).toContain("Jane Doe");
    expect(wrapper.find(".p-card-title").text()).toContain("linked");
    await wrapper.find(".p-card-title > div").trigger("click");
    expect(details.isVisible()).toBe(false);
    expect(history.isVisible()).toBe(false);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  });

  it("leaves noncompact named drivers collapsed by default", () => {
    open(false);
    expect(wrapper.find(".driver-card-compact").exists()).toBe(false);
    expect(wrapper.find(".driver-edit-columns").exists()).toBe(false);
    expect(wrapper.find(".driver-details-pane").isVisible()).toBe(false);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  });

  it("preserves source history and linked identity when details or assignments change", async () => {
    const driver: AutoDriver = {
      ...newDriver(),
      first_name: "Jane",
      last_name: "Doe",
      member_id: 17,
      convictions: [{ conviction_type: "Speeding", speed_kmh: 20, severity: null }],
      claims: [
        { description: "Recorded claim", at_fault: null, payments: { collision: 0, injury: null } },
      ],
      suspensions: [{ description: "Recorded suspension", duration_months: 0 }],
      lapses: [{ description: "Recorded lapse", duration_months: null }],
    };
    open(true, driver);
    wrapper.findComponent(InputText).vm.$emit("update:modelValue", "Janet");
    await flushPromises();
    expect(emitted()).toEqual({ ...driver, first_name: "Janet" });
    await wrapper.setProps({ modelValue: emitted() });
    const role = wrapper
      .findAllComponents(Select)
      .find((select) =>
        select.props("options")?.some((option: { value?: string }) => option.value === "principal"),
      )!;
    role.vm.$emit("update:modelValue", "principal");
    await flushPromises();
    expect(emitted()).toEqual(
      expect.objectContaining({
        first_name: "Janet",
        member_id: 17,
        convictions: driver.convictions,
        claims: driver.claims,
        suspensions: driver.suspensions,
        lapses: driver.lapses,
        vehicle_assignments: [{ vehicle_key: "vehicle-one", role: "principal" }],
      }),
    );
    expect(driver.first_name).toBe("Jane");
    expect(driver.vehicle_assignments).toEqual([]);
  });

  it.each(["convictions", "claims", "suspensions", "lapses"] as const)(
    "keeps %s add, edit and remove controls working in the history pane",
    async (field) => {
      open();
      const position = ["convictions", "claims", "suspensions", "lapses"].indexOf(field);
      const section = wrapper.findAll(".driver-history-pane > div, .driver-history-pane > section")[
        position
      ]!;
      await section.find("button").trigger("click");
      expect(emitted()[field]).toHaveLength(1);
      await wrapper.setProps({ modelValue: emitted() });
      section.findComponent(InputText).vm.$emit("update:modelValue", "Recorded history");
      await flushPromises();
      expect(Object.values(emitted()[field]![0]!)).toContain("Recorded history");
      await wrapper.setProps({ modelValue: emitted() });
      await section.find("button:has(.pi-times)").trigger("click");
      expect(emitted()[field]).toEqual([]);
      expect(emitted().first_name).toBe("Jane");
      expect(emitted().member_id).toBe(17);
    },
  );
});
