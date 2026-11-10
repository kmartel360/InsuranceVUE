import type { FieldGroupStyle, FormField } from "@/services/commercialWizardApi";

export function orderedCompactGroups(groups: FieldGroupStyle[], fields: FormField[]) {
  const firstSeen = [...new Set(fields.map((field) => field.group).filter(Boolean))];
  return groups
    .map((group, index) => {
      const fieldIndex = firstSeen.indexOf(group.key);
      return {
        group,
        rank: group.order ?? (fieldIndex < 0 ? firstSeen.length + index : fieldIndex),
      };
    })
    .sort((a, b) => a.rank - b.rank)
    .map(({ group }) => group);
}
