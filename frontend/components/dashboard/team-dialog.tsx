"use client"

import { useCallback, useEffect, useState, type FormEvent } from "react"
import { Check, Copy, Mail, Trash2, UserPlus, Users } from "lucide-react"
import {
  changeMemberRole,
  createInvitation,
  listInvitations,
  listMembers,
  reactivateMember,
  removeMember,
  revokeInvitation,
  suspendMember,
} from "@/lib/api/business-service"
import { describeError } from "@/lib/api/errors"
import { getAccessToken } from "@/lib/auth/tokens"
import { useBusinessContext } from "@/lib/context/business-context"
import type { InvitableRole, Invitation, Member } from "@/lib/types/business"
import { BusinessSettings } from "@/components/team/business-settings"
import { Modal } from "./modal"

const inputClass =
  "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-ring focus:ring-2 focus:ring-ring/30"

function inviteLink(invitation: Invitation) {
  return `${window.location.origin}/invite?token=${encodeURIComponent(invitation.token)}`
}

function CopyLinkButton({ invitation }: { invitation: Invitation }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(inviteLink(invitation))
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }
  return (
    <button
      type="button"
      onClick={copy}
      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-primary transition-colors hover:bg-primary/10"
    >
      {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
      {copied ? "Copied" : "Copy link"}
    </button>
  )
}

type TeamDialogProps = {
  open: boolean
  onClose: () => void
}

export function TeamDialog({ open, onClose }: TeamDialogProps) {
  const { activeBusiness } = useBusinessContext()
  const role = activeBusiness?.current_user_role
  const isOwner = role === "owner"
  const canManage = role === "owner" || role === "manager"

  const [members, setMembers] = useState<Member[]>([])
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [email, setEmail] = useState("")
  const [inviteRole, setInviteRole] = useState<InvitableRole>("employee")
  const [latest, setLatest] = useState<Invitation | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    const token = getAccessToken()
    if (!token) return
    try {
      const [memberRows, invitationRows] = await Promise.all([listMembers(token), listInvitations(token)])
      setMembers(memberRows)
      setInvitations(invitationRows)
    } catch (err) {
      setError(describeError(err))
    }
  }, [])

  useEffect(() => {
    if (open && canManage) void load()
  }, [open, canManage, load])

  const run = async (action: (token: string) => Promise<unknown>) => {
    const token = getAccessToken()
    if (!token) return
    setBusy(true)
    setError("")
    try {
      await action(token)
      await load()
    } catch (err) {
      setError(describeError(err))
    } finally {
      setBusy(false)
    }
  }

  const invite = async (event: FormEvent) => {
    event.preventDefault()
    setLatest(null)
    await run(async (token) => {
      const created = await createInvitation(email.trim(), isOwner ? inviteRole : "employee", token)
      setLatest(created)
      setEmail("")
    })
  }

  const remove = (member: Member) => {
    if (window.confirm(`Remove ${member.name} from ${activeBusiness?.name}?`)) {
      void run((token) => removeMember(member.id, token))
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Team"
      description={canManage ? "Invite people and manage what they can do." : undefined}
      icon={<Users className="size-4" />}
    >
      {!canManage ? (
        <p className="text-sm text-muted-foreground">
          Only the owner and managers can see and manage the team. Ask them if you need to invite someone.
        </p>
      ) : (
        <div className="flex flex-col gap-5">
          <form onSubmit={invite} className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Mail className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="teammate@company.com"
                aria-label="Email to invite"
                className={`${inputClass} w-full pl-9`}
              />
            </div>
            {isOwner && (
              <select
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value as InvitableRole)}
                className={inputClass}
                aria-label="Role"
              >
                <option value="employee">Employee</option>
                <option value="manager">Manager</option>
              </select>
            )}
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-60"
            >
              <UserPlus className="size-4" />
              Invite
            </button>
          </form>

          {latest && (
            <div className="rounded-lg border border-primary/30 bg-primary/5 p-3 text-sm">
              <p className="text-foreground">
                Invitation created for <span className="font-semibold">{latest.email}</span>. No email is sent, so
                share this link with them. It works once and expires in 7 days.
              </p>
              <p className="mt-2 break-all rounded bg-background px-2 py-1 font-mono text-xs text-muted-foreground">
                {inviteLink(latest)}
              </p>
              <div className="mt-1">
                <CopyLinkButton invitation={latest} />
              </div>
            </div>
          )}

          {error && (
            <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive">
              {error}
            </p>
          )}

          <ul className="flex flex-col gap-2">
            {members.map((member) => {
              const locked = member.role === "owner" || member.is_you
              return (
                <li
                  key={member.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-background px-3 py-2.5"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm font-semibold uppercase text-primary">
                      {member.name.charAt(0)}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">
                        {member.name}
                        {member.is_you && <span className="ml-1 text-xs text-muted-foreground">(you)</span>}
                        {member.status === "suspended" && (
                          <span className="ml-2 rounded-full bg-destructive/10 px-1.5 py-0.5 text-[10px] font-medium text-destructive">
                            Suspended
                          </span>
                        )}
                      </p>
                      <p className="truncate text-xs text-muted-foreground">{member.email}</p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {isOwner && !locked ? (
                      <>
                        <select
                          value={member.role}
                          disabled={busy}
                          onChange={(e) =>
                            void run((token) => changeMemberRole(member.id, e.target.value as InvitableRole, token))
                          }
                          aria-label={`Role of ${member.name}`}
                          className={`${inputClass} py-1 text-xs`}
                        >
                          <option value="manager">Manager</option>
                          <option value="employee">Employee</option>
                        </select>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void run((token) =>
                              member.status === "active"
                                ? suspendMember(member.id, token)
                                : reactivateMember(member.id, token),
                            )
                          }
                          className="rounded-md px-2 py-1 text-xs font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                        >
                          {member.status === "active" ? "Suspend" : "Reactivate"}
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => remove(member)}
                          aria-label={`Remove ${member.name}`}
                          className="rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
                        >
                          <Trash2 className="size-4" />
                        </button>
                      </>
                    ) : (
                      <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium capitalize text-muted-foreground">
                        {member.role}
                      </span>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>

          {invitations.length > 0 && (
            <div className="flex flex-col gap-2">
              <h3 className="text-sm font-semibold text-foreground">Pending invitations</h3>
              <ul className="flex flex-col gap-2">
                {invitations.map((invitation) => (
                  <li
                    key={invitation.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed border-border px-3 py-2"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm text-foreground">{invitation.email}</p>
                      <p className="text-xs capitalize text-muted-foreground">
                        {invitation.role}
                        {invitation.is_expired && " · expired"}
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      {!invitation.is_expired && <CopyLinkButton invitation={invitation} />}
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void run((token) => revokeInvitation(invitation.id, token))}
                        className="rounded-md px-2 py-1 text-xs font-medium text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
                      >
                        Cancel
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {isOwner && <BusinessSettings onClosed={onClose} />}
        </div>
      )}
    </Modal>
  )
}
