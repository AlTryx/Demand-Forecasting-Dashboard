"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useEffect, useState } from "react"
import { acceptInvitation, previewInvitation } from "@/lib/api/business-service"
import { describeError } from "@/lib/api/errors"
import { useAuth } from "@/lib/auth/auth-context"
import { withNext } from "@/lib/auth/next-path"
import { getAccessToken } from "@/lib/auth/tokens"
import { useBusinessContext } from "@/lib/context/business-context"
import type { InvitationPreview } from "@/lib/types/business"

const buttonClass =
  "inline-flex items-center justify-center rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-60"

export function InvitePanel({ token }: { token: string }) {
  const router = useRouter()
  const { ready, isAuthenticated } = useAuth()
  const { refreshBusiness } = useBusinessContext()
  const [preview, setPreview] = useState<InvitationPreview | null>(null)
  const [loadError, setLoadError] = useState("")
  const [accepting, setAccepting] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    if (!token) return
    let active = true
    previewInvitation(token)
      .then((data) => {
        if (active) setPreview(data)
      })
      .catch((err) => {
        if (active) setLoadError(describeError(err))
      })
    return () => {
      active = false
    }
  }, [token])

  const accept = async () => {
    const access = getAccessToken()
    if (!access) return
    setAccepting(true)
    setError("")
    try {
      await acceptInvitation(token, access)
      refreshBusiness()
      router.replace("/dashboard")
    } catch (err) {
      setError(describeError(err))
      setAccepting(false)
    }
  }

  const next = `/invite?token=${encodeURIComponent(token)}`
  const usable = preview !== null && preview.status === "pending" && !preview.is_expired

  let body
  if (!token || loadError) {
    body = <p className="text-sm text-muted-foreground">{loadError || "This invitation link is not valid."}</p>
  } else if (!preview || !ready) {
    body = <p className="text-sm text-muted-foreground">Loading invitation…</p>
  } else if (!usable) {
    body = (
      <p className="text-sm text-muted-foreground">
        {preview.status === "accepted"
          ? "This invitation was already used."
          : preview.status === "revoked"
            ? "This invitation was cancelled."
            : "This invitation has expired. Ask for a new one."}
      </p>
    )
  } else {
    body = (
      <div className="space-y-4">
        <p className="text-sm text-muted-foreground">
          You were invited to join <span className="font-semibold text-foreground">{preview.business_name}</span> as{" "}
          <span className="font-semibold text-foreground">{preview.role}</span>. The invitation was sent to{" "}
          <span className="font-semibold text-foreground">{preview.email}</span>, so use that email address.
        </p>
        {error && (
          <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive">
            {error}
          </p>
        )}
        {isAuthenticated ? (
          <button type="button" onClick={accept} disabled={accepting} className={buttonClass}>
            {accepting ? "Joining…" : `Join ${preview.business_name}`}
          </button>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Link href={withNext("/signin", next)} className={buttonClass}>
              Sign in to join
            </Link>
            <Link
              href={withNext("/signup", next)}
              className="inline-flex items-center justify-center rounded-lg border border-border px-4 py-2.5 text-sm font-semibold text-foreground transition-colors hover:bg-muted"
            >
              Create an account
            </Link>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="w-full max-w-md rounded-2xl border border-border/60 bg-card p-8 shadow-xl">
      <h1 className="mb-3 text-2xl font-bold tracking-tight text-foreground">Team invitation</h1>
      {body}
    </div>
  )
}
