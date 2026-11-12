import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";

export function rewritePolicyRoute(
  policy: Pick<PolicyRewriteQuote<unknown>, "contract_type" | "coverage_type">,
  view: "quote-edit" | "detail" | "changes",
) {
  const type =
    policy.contract_type === "commercial"
      ? "commercial"
      : policy.contract_type === "form"
        ? "form"
        : policy.coverage_type === "home"
          ? "home"
          : "auto";
  return `policy-rewrite-${type}-${view}`;
}
