import { apiFetch } from "@/lib/api/client"
import type {
  BusinessMe,
  BusinessSummary,
  InvitableRole,
  Invitation,
  InvitationPreview,
  Member,
} from "@/lib/types/business"

export function getMyBusiness(token: string) {
  return apiFetch<BusinessMe>("/api/businesses/me/", { token })
}

export function listBusinesses(token: string) {
  return apiFetch<BusinessSummary[]>("/api/businesses/", { token })
}

export function createBusiness(name: string, token: string) {
  return apiFetch<BusinessSummary>("/api/businesses/", {
    method: "POST",
    body: { name },
    token,
  })
}

export function activateBusiness(businessId: number, token: string) {
  return apiFetch<BusinessSummary>(`/api/businesses/${businessId}/activate/`, {
    method: "POST",
    token,
  })
}

export function renameBusiness(name: string, token: string) {
  return apiFetch<BusinessMe>("/api/businesses/current/", {
    method: "PATCH",
    body: { name },
    token,
  })
}

export function closeBusiness(confirmName: string, token: string) {
  return apiFetch<null>("/api/businesses/current/", {
    method: "DELETE",
    body: { confirm_name: confirmName },
    token,
  })
}

export function listMembers(token: string) {
  return apiFetch<Member[]>("/api/businesses/members/", { token })
}

export function changeMemberRole(memberId: number, role: InvitableRole, token: string) {
  return apiFetch<Member>(`/api/businesses/members/${memberId}/`, {
    method: "PATCH",
    body: { role },
    token,
  })
}

export function suspendMember(memberId: number, token: string) {
  return apiFetch<Member>(`/api/businesses/members/${memberId}/suspend/`, {
    method: "POST",
    token,
  })
}

export function reactivateMember(memberId: number, token: string) {
  return apiFetch<Member>(`/api/businesses/members/${memberId}/reactivate/`, {
    method: "POST",
    token,
  })
}

export function removeMember(memberId: number, token: string) {
  return apiFetch<null>(`/api/businesses/members/${memberId}/`, {
    method: "DELETE",
    token,
  })
}

export function listInvitations(token: string) {
  return apiFetch<Invitation[]>("/api/businesses/invitations/", { token })
}

export function createInvitation(email: string, role: InvitableRole, token: string) {
  return apiFetch<Invitation>("/api/businesses/invitations/", {
    method: "POST",
    body: { email, role },
    token,
  })
}

export function revokeInvitation(invitationId: number, token: string) {
  return apiFetch<null>(`/api/businesses/invitations/${invitationId}/`, {
    method: "DELETE",
    token,
  })
}

export function previewInvitation(inviteToken: string) {
  return apiFetch<InvitationPreview>(
    `/api/businesses/invitations/preview/?token=${encodeURIComponent(inviteToken)}`,
  )
}

export function acceptInvitation(inviteToken: string, token: string) {
  return apiFetch<BusinessSummary>("/api/businesses/invitations/accept/", {
    method: "POST",
    body: { token: inviteToken },
    token,
  })
}
