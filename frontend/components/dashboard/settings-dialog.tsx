"use client"

import { useEffect, useState } from "react"
import { Settings as SettingsIcon } from "lucide-react"
import { cn } from "@/lib/utils"
import { Modal } from "./modal"
import type { UpdateProfilePayload, UserProfile } from "@/lib/auth/auth-service"
import { useMoney } from "@/lib/hooks/use-money"

export type DashboardSettings = {
  currency: "EUR" | "USD"
  horizonDays: 7
  stockoutAlerts: boolean
  weeklyDigest: boolean
  liveStream: boolean
}

export const DEFAULT_SETTINGS: DashboardSettings = {
  currency: "EUR",
  horizonDays: 7,
  stockoutAlerts: true,
  weeklyDigest: false,
  liveStream: true,
}

function SegmentedControl<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: { value: T; label: string }[]
  onChange: (value: T) => void
}) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm font-medium text-foreground">{label}</span>
      <div className="flex rounded-lg border border-border bg-muted/50 p-1">
        {options.map((opt) => (
          <button
            key={String(opt.value)}
            type="button"
            onClick={() => onChange(opt.value)}
            className={cn(
              "flex-1 rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
              value === opt.value
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  )
}

function Toggle({
  label,
  description,
  checked,
  onChange,
}: {
  label: string
  description: string
  checked: boolean
  onChange: (checked: boolean) => void
}) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4">
      <span className="flex flex-col">
        <span className="text-sm font-medium text-foreground">{label}</span>
        <span className="text-xs text-muted-foreground">{description}</span>
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative h-6 w-11 shrink-0 rounded-full transition-colors",
          checked ? "bg-primary" : "bg-border",
        )}
      >
        <span
          className={cn(
            "absolute top-0.5 size-5 rounded-full bg-card shadow transition-all",
            checked ? "left-[1.375rem]" : "left-0.5",
          )}
        />
      </button>
    </label>
  )
}

type SettingsDialogProps = {
  open: boolean
  onClose: () => void
  settings: DashboardSettings
  onSave: (settings: DashboardSettings) => void | Promise<void>
  profile: UserProfile | null
  profileLoading: boolean
  onSaveProfile: (payload: UpdateProfilePayload) => void | Promise<unknown>
}

export function SettingsDialog({
  open,
  onClose,
  settings,
  onSave,
  profile,
  profileLoading,
  onSaveProfile,
}: SettingsDialogProps) {
  const [draft, setDraft] = useState<DashboardSettings>(settings)
  const [profileDraft, setProfileDraft] = useState<UpdateProfilePayload>({
    first_name: "",
    last_name: "",
    email: "",
  })
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const { rate, rateDate, unavailable } = useMoney()
  const rateNote = unavailable
    ? "Exchange rate unavailable, so amounts are shown in EUR."
    : rateDate
      ? `1 € = ${rate} $ · European Central Bank, ${rateDate}`
      : null

  // Reset the working copies whenever the dialog is (re)opened.
  useEffect(() => {
    if (open) {
      setSaveError(null)
      setDraft(settings)
      setProfileDraft({
        first_name: profile?.first_name ?? "",
        last_name: profile?.last_name ?? "",
        email: profile?.email ?? "",
      })
    }
  }, [open, settings, profile])

  const set = <K extends keyof DashboardSettings>(
    key: K,
    value: DashboardSettings[K],
  ) => setDraft((prev) => ({ ...prev, [key]: value }))

  const setProfile = <K extends keyof UpdateProfilePayload>(
    key: K,
    value: UpdateProfilePayload[K],
  ) => setProfileDraft((prev) => ({ ...prev, [key]: value }))

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Settings"
      description="Tune how forecasts are displayed and delivered."
      icon={<SettingsIcon className="size-4" />}
      footer={
        <>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-border px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={saving}
            onClick={async () => {
              setSaving(true)
              setSaveError(null)
              try {
                await onSaveProfile({
                  ...profileDraft,
                  currency: draft.currency,
                  horizon_days: 7,
                  stockout_alerts: draft.stockoutAlerts,
                  weekly_digest: draft.weeklyDigest,
                  live_stream: draft.liveStream,
                })
                await onSave(draft)
                onClose()
              } catch (error) {
                setSaveError(error instanceof Error ? error.message : "Could not save settings")
              } finally {
                setSaving(false)
              }
            }}
            className="rounded-lg bg-primary px-4 py-1.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? "Saving…" : "Save changes"}
          </button>
        </>
      }
    >
      <div className="flex flex-col gap-6">
        {saveError && (
          <p role="alert" className="rounded-lg border border-destructive/40 bg-destructive/5 px-3 py-2 text-sm text-destructive">
            {saveError}
          </p>
        )}
        <div className="flex flex-col gap-4">
          <div>
            <h3 className="text-sm font-semibold text-foreground">Profile</h3>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {profileLoading
                ? "Loading your profile…"
                : "Update how your name appears in the dashboard."}
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-2 text-sm font-medium text-foreground">
              First name
              <input
                type="text"
                value={profileDraft.first_name}
                onChange={(event) => setProfile("first_name", event.target.value)}
                className="h-10 rounded-lg border border-border bg-background px-3 text-sm font-normal outline-none transition-colors focus:border-primary"
                disabled={profileLoading}
              />
            </label>
            <label className="flex flex-col gap-2 text-sm font-medium text-foreground">
              Last name
              <input
                type="text"
                value={profileDraft.last_name}
                onChange={(event) => setProfile("last_name", event.target.value)}
                className="h-10 rounded-lg border border-border bg-background px-3 text-sm font-normal outline-none transition-colors focus:border-primary"
                disabled={profileLoading}
              />
            </label>
          </div>
          <label className="flex flex-col gap-2 text-sm font-medium text-foreground">
            Email
            <input
              type="email"
              value={profileDraft.email}
              onChange={(event) => setProfile("email", event.target.value)}
              className="h-10 rounded-lg border border-border bg-background px-3 text-sm font-normal outline-none transition-colors focus:border-primary"
              disabled={profileLoading}
            />
          </label>
        </div>

        <SegmentedControl
          label="Display currency"
          value={draft.currency}
          onChange={(v) => set("currency", v)}
          options={[
            { value: "EUR", label: "EUR (€)" },
            { value: "USD", label: "USD ($)" },
          ]}
        />
        {rateNote && <p className="-mt-3 text-xs text-muted-foreground">{rateNote}</p>}
        <div className="flex flex-col gap-2">
          <span className="text-sm font-medium text-foreground">Forecast horizon</span>
          <div className="rounded-lg border border-border bg-muted/50 px-3 py-2 text-sm font-medium text-foreground">
            7 days
          </div>
        </div>

        <div className="flex flex-col gap-4 border-t border-border pt-5">
          <Toggle
            label="Stockout risk alerts"
            description="Email me when a SKU drops below safety stock."
            checked={draft.stockoutAlerts}
            onChange={(v) => set("stockoutAlerts", v)}
          />
          <Toggle
            label="Weekly forecast digest"
            description="A Monday summary of the week's predictions."
            checked={draft.weeklyDigest}
            onChange={(v) => set("weeklyDigest", v)}
          />
          <Toggle
            label="Live prediction stream"
            description="Stream new forecast-log entries in real time."
            checked={draft.liveStream}
            onChange={(v) => set("liveStream", v)}
          />
        </div>
      </div>
    </Modal>
  )
}
