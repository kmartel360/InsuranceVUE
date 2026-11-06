import { ref } from "vue";
import { useToast } from "primevue/usetoast";
import { autoApi, newDriver, type AutoDriver } from "@/services/autoPolicyApi";
import type { MemberSearchResult } from "@/services/accountsApi";

/** Shared "Add Driver" flow for the Assets/Change/New-Business pages: always
 * resolves to an existing AccountMember via MemberFinderDialog (never a blank
 * driver), then pre-fills from that member's most recent driving history if
 * there is an unambiguous one. Returns the dialog visibility ref plus
 * handlers to wire to a <MemberFinderDialog> instance. */
export function useAddDriverViaMemberFinder(push: (d: AutoDriver) => void) {
  const toast = useToast();
  const showFinder = ref(false);

  function openFinder() {
    showFinder.value = true;
  }

  async function onMemberSelected(member: MemberSearchResult) {
    showFinder.value = false;
    const driver: AutoDriver = {
      ...newDriver(),
      member_id: member.id,
      first_name: member.first_name || "",
      last_name: member.last_name || "",
      date_of_birth: member.dob ?? null,
    };

    try {
      const { data: latest, candidates } = await autoApi.getLatestDriverForMember(member.id);
      if (latest) {
        const {
          id: _id,
          auto_policy_id: _policyId,
          added_date: _addedDate,
          removed_date: _removedDate,
          first_name: _firstName,
          last_name: _lastName,
          date_of_birth: _dateOfBirth,
          member_id: _memberId,
          vehicle_assignments: _otherAssignments,
          principal_vehicle_id: _otherPrincipal,
          role: _otherRole,
          ...history
        } = latest;
        Object.assign(driver, history);
        toast.add({
          severity: "success",
          summary: "Driver added",
          detail: "Pre-filled from their most recent policy.",
          life: 4000,
        });
      } else if (candidates && candidates.length) {
        toast.add({
          severity: "info",
          summary: "Driver added",
          detail:
            'This person has conflicting driving histories on file — use the card\'s "Link existing driver" button to choose one.',
          life: 6000,
        });
      } else {
        toast.add({
          severity: "success",
          summary: "Driver added",
          detail: "No prior driving history found for this person yet.",
          life: 4000,
        });
      }
    } catch {
      toast.add({
        severity: "warn",
        summary: "Driver added, but history lookup failed",
        life: 4000,
      });
    }

    push(driver);
  }

  return { showFinder, openFinder, onMemberSelected };
}
