export type PaymentMethod = "CASH" | "CARD" | "TRANSFER"

export type CheckoutItem = {
  product_id: number
  quantity: number
}

export type CheckoutResult = {
  status: string
  order_id: number
}
