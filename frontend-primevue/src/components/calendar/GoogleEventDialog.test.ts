import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import GoogleEventDialog from "@/components/calendar/GoogleEventDialog.vue";
import { googleCalendarApi } from "@/services/googleCalendarApi";

function mountDialog(props: Record<string, unknown>) {
  return mount(GoogleEventDialog, {
    props: {
      visible: false,
      ...props,
    },
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: {
        Dialog: {
          props: ["visible", "header"],
          emits: ["update:visible", "hide"],
          template:
            '<div v-if="visible" data-testid="gcal-dialog"><h3>{{ header }}</h3><slot /><slot name="footer" /></div>',
        },
        ToggleSwitch: {
          props: ["modelValue", "inputId"],
          emits: ["update:modelValue"],
          template:
            '<input type="checkbox" :id="inputId" :checked="modelValue" @change="$emit(\'update:modelValue\', $event.target.checked)" />',
        },
      },
    },
  });
}

describe("GoogleEventDialog", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("creates an all-day Google Calendar event with exclusive end date", async () => {
    const createSpy = vi.spyOn(googleCalendarApi, "createEvent").mockResolvedValue({
      data: { data: { gcal_id: "gcal-1", html_link: "https://calendar.google.com/1" } },
    });

    const wrapper = mountDialog({ initialDate: "2026-12-10" });
    await wrapper.setProps({ visible: true });
    await flushPromises();

    const inputs = wrapper.findAll("input");
    await inputs[0]!.setValue("Office closed");

    const addBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Add to Google Calendar"));
    expect(addBtn).toBeDefined();
    await addBtn!.trigger("click");
    await flushPromises();

    expect(createSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Office closed",
        allDay: true,
        start: "2026-12-10",
        end: "2026-12-11",
      }),
    );
    expect(wrapper.emitted("saved")).toBeTruthy();
  });

  it("edits and deletes an existing Google Calendar event", async () => {
    const updateSpy = vi.spyOn(googleCalendarApi, "updateEvent").mockResolvedValue({
      data: { data: { gcal_id: "gcal-2", html_link: "https://calendar.google.com/2" } },
    });
    const deleteSpy = vi
      .spyOn(googleCalendarApi, "deleteEvent")
      .mockResolvedValue({ data: { success: true } });

    const wrapper = mountDialog({
      event: {
        gcalId: "gcal-2",
        title: "Lunch meeting",
        start: "2026-12-12",
        end: "2026-12-13",
        allDay: true,
        description: "With rep",
        location: "Cafe",
        htmlLink: "https://calendar.google.com/2",
      },
    });
    await wrapper.setProps({ visible: true });
    await flushPromises();

    const updateBtn = wrapper.findAll("button").find((b) => b.text().includes("Update Event"));
    await updateBtn!.trigger("click");
    await flushPromises();
    expect(updateSpy).toHaveBeenCalledWith(
      "gcal-2",
      expect.objectContaining({ title: "Lunch meeting", start: "2026-12-12", end: "2026-12-13" }),
    );

    await wrapper.setProps({ visible: true });
    await flushPromises();
    const deleteBtn = wrapper.findAll("button").find((b) => b.text().includes("Delete"));
    await deleteBtn!.trigger("click");
    await flushPromises();
    expect(deleteSpy).toHaveBeenCalledWith("gcal-2");
    expect(wrapper.emitted("deleted")).toBeTruthy();
  });
});
