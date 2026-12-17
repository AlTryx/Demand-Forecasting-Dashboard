import { RegisterForm } from "@/components/auth/register-form"
import { RedirectIfAuthenticated } from "@/components/auth/route-guard"
import { safeNextPath } from "@/lib/auth/next-path"

export default async function SignUpPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>
}) {
  const next = safeNextPath((await searchParams).next)
  return (
    <RedirectIfAuthenticated to={next ?? "/dashboard"}>
      <div className="flex flex-1 items-center justify-center px-4 py-16">
        <RegisterForm next={next} />
      </div>
    </RedirectIfAuthenticated>
  )
}
