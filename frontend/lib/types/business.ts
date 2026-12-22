export type UserRole = "owner" | "manager" | "employee"

export type BusinessMe = {
  id: number
  name: string
  created_at: string
  current_user_role: UserRole
  owner_name: string | null
}

export type BusinessSummary = {
  id: number
  name: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export type InvitableRole = "manager" | "employee"

export type MemberStatus = "active" | "suspended"

export type Member = {
  id: number
  user_id: number
  name: string
  email: string
  role: UserRole
  status: MemberStatus
  is_you: boolean
}

export type Invitation = {
  id: number
  email: string
  role: InvitableRole
  token: string
  status: "pending" | "accepted" | "revoked"
  expires_at: string
  is_expired: boolean
  invited_by_name: string | null
  created_at: string
}

export type InvitationPreview = {
  business_name: string
  role: UserRole
  email: string
  status: Invitation["status"]
  is_expired: boolean
}
