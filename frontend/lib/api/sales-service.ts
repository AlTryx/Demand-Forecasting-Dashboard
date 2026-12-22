import { apiFetch } from "@/lib/api/client"
import type { CheckoutItem, CheckoutResult, PaymentMethod } from "@/lib/types/sales"

export function checkout(items: CheckoutItem[], paymentMethod: PaymentMethod, token: string) {
  return apiFetch<CheckoutResult>("/api/sales/checkout/", {
    method: "POST",
    body: { payment_method: paymentMethod, items },
    token,
  })
}
