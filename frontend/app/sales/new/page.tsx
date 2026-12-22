import { RequireAuth, RequireBusiness } from "@/components/auth/route-guard"
import { SaleRegister } from "@/components/sales/sale-register"

export const metadata = { title: "Record a sale — Forecasting.AI" }

export default function NewSalePage() {
  return (
    <RequireAuth>
      <RequireBusiness>
        <SaleRegister />
      </RequireBusiness>
    </RequireAuth>
  )
}
