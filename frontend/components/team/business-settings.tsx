"use client"

import { useState, type FormEvent } from "react"
import { closeBusiness, renameBusiness } from "@/lib/api/business-service"
import { describeError } from "@/lib/api/errors"
import { getAccessToken } from "@/lib/auth/tokens"
import { useBusinessContext } from "@/lib/context/business-context"

const inputClass =
  "w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-ring focus:ring-2 focus:ring-ring/30"

export function BusinessSettings({ onClosed }: { onClosed: () => void }) {
  const { activeBusiness, refreshBusiness } = useBusinessContext()
  const currentName = activeBusiness?.name ?? ""
  const [name, setName] = useState(currentName)
  const [confirmName, setConfirmName] = useState("")
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  const rename = async (event: FormEvent) => {
    event.preventDefault()
    const token = getAccessToken()
    if (!token) return
    setBusy(true)
    setError("")
    setMessage("")
    try {
      await renameBusiness(name.trim(), token)
      refreshBusiness()
      setMessage("Business renamed.")
    } catch (err) {
      setError(describeError(err))
    } finally {
      setBusy(false)
    }
  }

  const close = async (event: FormEvent) => {
    event.preventDefault()
    const token = getAccessToken()
    if (!token) return
    setBusy(true)
    setError("")
    try {
      await closeBusiness(confirmName, token)
      onClosed()
      refreshBusiness()
    } catch (err) {
      setError(describeError(err))
      setBusy(false)
    }
  }

  return (
    <section className="flex flex-col gap-4 border-t border-border pt-5">
      <h3 className="text-sm font-semibold text-foreground">Business settings</h3>

      <form onSubmit={rename} className="flex gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={30}
          required
          aria-label="Business name"
          className={inputClass}
        />
        <button
          type="submit"
          disabled={busy || name.trim() === currentName || name.trim() === ""}
          className="shrink-0 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
        >
          Rename
        </button>
      </form>

      <form onSubmit={close} className="flex flex-col gap-2 rounded-lg border border-destructive/30 p-3">
        <p className="text-sm font-medium text-destructive">Delete this business</p>
        <p className="text-xs text-muted-foreground">
          This permanently deletes the products, sales, forecasts and team of{" "}
          <span className="font-semibold text-foreground">{currentName}</span>. Type its name to confirm.
        </p>
        <div className="flex gap-2">
          <input
            value={confirmName}
            onChange={(e) => setConfirmName(e.target.value)}
            placeholder={currentName}
            aria-label="Type the business name to confirm"
            className={inputClass}
          />
          <button
            type="submit"
            disabled={busy || confirmName !== currentName}
            className="shrink-0 rounded-lg bg-destructive px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-destructive/90 disabled:opacity-50"
          >
            Delete
          </button>
        </div>
      </form>

      {message && <p className="text-sm text-muted-foreground">{message}</p>}
      {error && (
        <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive">
          {error}
        </p>
      )}
    </section>
  )
}
