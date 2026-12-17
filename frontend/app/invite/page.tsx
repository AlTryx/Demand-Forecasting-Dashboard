import { InvitePanel } from "@/components/team/invite-panel"

export const metadata = { title: "Join a business — Forecasting.AI" }

export default async function InvitePage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string | string[] }>
}) {
  const raw = (await searchParams).token
  const token = Array.isArray(raw) ? raw[0] : raw
  return (
    <main className="flex min-h-screen items-start justify-center bg-background px-4 pt-24 pb-12">
      <InvitePanel token={token ?? ""} />
    </main>
  )
}
