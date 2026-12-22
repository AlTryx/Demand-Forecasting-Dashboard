"use client"

import { useState } from "react"
import Link from "next/link"
import { ArrowLeft, Minus, Plus, Search, ShoppingCart, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { checkout } from "@/lib/api/sales-service"
import { describeError } from "@/lib/api/errors"
import { getAccessToken } from "@/lib/auth/tokens"
import { formatNumber } from "@/lib/format"
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value"
import { useMoney } from "@/lib/hooks/use-money"
import { useProducts } from "@/lib/hooks/use-products"
import type { Product } from "@/lib/types/product"
import type { PaymentMethod } from "@/lib/types/sales"

type CartLine = { product: Product; quantity: number }
type Notice = { kind: "success" | "error"; text: string } | null

const PAYMENT_METHODS: { value: PaymentMethod; label: string }[] = [
  { value: "CASH", label: "Cash" },
  { value: "CARD", label: "Card" },
  { value: "TRANSFER", label: "Bank transfer" },
]

export function SaleRegister() {
  const { price } = useMoney()
  const [searchInput, setSearchInput] = useState("")
  const query = useDebouncedValue(searchInput, 300)
  const { data, loading, error, refetch } = useProducts(1, query)
  const [cart, setCart] = useState<CartLine[]>([])
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>("CASH")
  const [submitting, setSubmitting] = useState(false)
  const [notice, setNotice] = useState<Notice>(null)

  const quantityInCart = (productId: number) => cart.find((line) => line.product.id === productId)?.quantity ?? 0

  const add = (product: Product) => {
    setNotice(null)
    setCart((lines) => {
      const existing = lines.find((line) => line.product.id === product.id)
      if (!existing) return [...lines, { product, quantity: 1 }]
      return lines.map((line) =>
        line.product.id === product.id
          ? { ...line, quantity: Math.min(line.quantity + 1, product.current_stock) }
          : line,
      )
    })
  }

  const setQuantity = (productId: number, quantity: number) =>
    setCart((lines) =>
      lines.map((line) =>
        line.product.id === productId
          ? { ...line, quantity: Math.max(1, Math.min(quantity, line.product.current_stock)) }
          : line,
      ),
    )

  const remove = (productId: number) => setCart((lines) => lines.filter((line) => line.product.id !== productId))

  const total = cart.reduce((sum, line) => sum + Number(line.product.price) * line.quantity, 0)
  const unitCount = cart.reduce((sum, line) => sum + line.quantity, 0)

  const submit = async () => {
    const token = getAccessToken()
    if (!token || cart.length === 0) return
    setSubmitting(true)
    setNotice(null)
    try {
      const result = await checkout(
        cart.map((line) => ({ product_id: line.product.id, quantity: line.quantity })),
        paymentMethod,
        token,
      )
      setNotice({
        kind: "success",
        text: `Sale #${result.order_id} recorded: ${formatNumber(unitCount)} items, ${price(total)}.`,
      })
      setCart([])
      refetch()
    } catch (err) {
      setNotice({ kind: "error", text: describeError(err) })
      refetch()
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="mx-auto max-w-6xl space-y-6 p-4 sm:p-6">
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to dashboard
      </Link>

      <header>
        <p className="text-sm uppercase tracking-[0.2em] text-muted-foreground">Sales</p>
        <h1 className="text-3xl font-bold">Record a sale</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Sales recorded here lower the stock and count towards the next forecast.
        </p>
      </header>

      {notice && (
        <div
          role={notice.kind === "error" ? "alert" : "status"}
          className={
            notice.kind === "error"
              ? "rounded-xl border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive"
              : "rounded-xl border border-primary/30 bg-primary/5 p-3 text-sm text-primary"
          }
        >
          {notice.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
        <section className="space-y-3">
          <div className="relative max-w-sm">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by name or SKU"
              aria-label="Search products"
              className="pl-8"
            />
          </div>

          {error && !data ? (
            <p role="alert" className="text-sm text-destructive">
              Could not load products: {describeError(error)}
            </p>
          ) : loading && !data ? (
            <ul className="space-y-2">
              {Array.from({ length: 5 }, (_, i) => (
                <li key={i} className="h-14 animate-pulse rounded-xl bg-muted" />
              ))}
            </ul>
          ) : data && data.results.length === 0 ? (
            <p className="rounded-xl border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
              {query ? `No products match "${query}".` : "No products yet. Add some on the Products page first."}
            </p>
          ) : (
            <ul className="space-y-2">
              {data?.results.map((product) => {
                const inCart = quantityInCart(product.id)
                const soldOut = product.current_stock <= 0
                const maxed = inCart >= product.current_stock
                return (
                  <li
                    key={product.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">{product.name}</p>
                      <p className="truncate text-xs text-muted-foreground">
                        {product.stock_keeping_unit ? `${product.stock_keeping_unit} · ` : ""}
                        {price(Number(product.price))} ·{" "}
                        {soldOut ? (
                          <span className="font-medium text-destructive">Out of stock</span>
                        ) : (
                          `${formatNumber(product.current_stock)} in stock`
                        )}
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={soldOut || maxed}
                      onClick={() => add(product)}
                    >
                      <Plus aria-hidden="true" />
                      {inCart > 0 ? `Add another (${inCart})` : "Add"}
                    </Button>
                  </li>
                )
              })}
            </ul>
          )}
        </section>

        <aside className="h-fit space-y-4 rounded-2xl border border-border bg-card p-5">
          <h2 className="flex items-center gap-2 text-base font-semibold text-foreground">
            <ShoppingCart className="size-4" aria-hidden="true" />
            Current sale
          </h2>

          {cart.length === 0 ? (
            <p className="text-sm text-muted-foreground">Add products from the list to start a sale.</p>
          ) : (
            <ul className="space-y-3">
              {cart.map((line) => (
                <li key={line.product.id} className="space-y-1.5">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium text-foreground">{line.product.name}</p>
                    <button
                      type="button"
                      onClick={() => remove(line.product.id)}
                      aria-label={`Remove ${line.product.name}`}
                      className="rounded-md p-1 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
                    >
                      <Trash2 className="size-4" />
                    </button>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1">
                      <Button
                        type="button"
                        variant="outline"
                        size="icon-sm"
                        aria-label={`Fewer ${line.product.name}`}
                        disabled={line.quantity <= 1}
                        onClick={() => setQuantity(line.product.id, line.quantity - 1)}
                      >
                        <Minus />
                      </Button>
                      <Input
                        type="number"
                        min={1}
                        max={line.product.current_stock}
                        value={line.quantity}
                        onChange={(e) => {
                          const next = Number.parseInt(e.target.value, 10)
                          if (Number.isInteger(next)) setQuantity(line.product.id, next)
                        }}
                        aria-label={`Quantity of ${line.product.name}`}
                        className="w-16 text-center"
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="icon-sm"
                        aria-label={`More ${line.product.name}`}
                        disabled={line.quantity >= line.product.current_stock}
                        onClick={() => setQuantity(line.product.id, line.quantity + 1)}
                      >
                        <Plus />
                      </Button>
                    </div>
                    <span className="text-sm tabular-nums text-foreground">
                      {price(Number(line.product.price) * line.quantity)}
                    </span>
                  </div>
                  {line.quantity >= line.product.current_stock && (
                    <p className="text-xs text-muted-foreground">
                      Only {formatNumber(line.product.current_stock)} in stock.
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}

          <div className="space-y-1.5 border-t border-border pt-4">
            <label htmlFor="payment-method" className="text-xs font-medium text-muted-foreground">
              Payment method
            </label>
            <select
              id="payment-method"
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value as PaymentMethod)}
              className="h-8 w-full rounded-lg border border-input bg-background px-2.5 text-sm text-foreground outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {PAYMENT_METHODS.map((method) => (
                <option key={method.value} value={method.value}>
                  {method.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-baseline justify-between border-t border-border pt-4">
            <span className="text-sm text-muted-foreground">Total ({formatNumber(unitCount)} items)</span>
            <span className="text-xl font-bold tabular-nums text-foreground">{price(total)}</span>
          </div>

          <Button type="button" className="h-9 w-full" disabled={cart.length === 0 || submitting} onClick={submit}>
            {submitting ? "Recording…" : "Record sale"}
          </Button>
        </aside>
      </div>
    </main>
  )
}
