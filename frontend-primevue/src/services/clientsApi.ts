/**
 * @deprecated
 * This file is a backward-compatibility shim.
 * Import from accountsApi, membersApi, or policiesApi directly.
 */
export * from "./accountsApi";
export * from "./membersApi";
export * from "./policiesApi";

import { accountsApi } from "./accountsApi";
import { membersApi } from "./membersApi";

export const clientsApi = {
  // ─── Account methods ───────────────────────────────────────────
  list:               accountsApi.list.bind(accountsApi),
  get:                accountsApi.get.bind(accountsApi),
  update:             accountsApi.update.bind(accountsApi),
  create:             accountsApi.create.bind(accountsApi),
  getFinancials:      accountsApi.getFinancials.bind(accountsApi),
  generateCode:       accountsApi.generateCode.bind(accountsApi),
  importQuotePreview: accountsApi.importQuotePreview.bind(accountsApi),
  createImportedQuote:accountsApi.createImportedQuote.bind(accountsApi),

  // ─── Member methods (old names for backward compat) ────────────
  searchMembers:       membersApi.search.bind(membersApi),
  auditMembers:        membersApi.audit.bind(membersApi),
  listMembers:         membersApi.listForAccount.bind(membersApi),
  getMemberDetail:     membersApi.get.bind(membersApi),
  updateMemberGlobal:  membersApi.update.bind(membersApi),
  mergePreview:        membersApi.mergePreview.bind(membersApi),
  mergeMembers:        membersApi.merge.bind(membersApi),
  deleteMemberGlobal:  membersApi.delete.bind(membersApi),
  createMember:        membersApi.linkToAccount.bind(membersApi),
  updateMember:        membersApi.updateOnAccount.bind(membersApi),
  deleteMember:        membersApi.unlinkFromAccount.bind(membersApi),
  listRelationshipTypes: membersApi.listRelationshipTypes.bind(membersApi),
};
