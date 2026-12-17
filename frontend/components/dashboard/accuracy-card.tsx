"use client"

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import type { AccuracyResponse } from "@/lib/types/analytics"
import { formatCompact, formatNumber, formatWeekLabel } from "@/lib/format"

const MAX_PRODUCT_ROWS = 5

type AccuracyCardProps = {
  accuracy: AccuracyResponse | null
  showProducts: boolean
}

function percent(value: number | null) {
  return value === null ? "—" : `${Math.round(value * 100)}%`
}

function biasText(bias: number) {
  if (bias === 0) return "No bias"
  const units = `${formatNumber(Math.abs(bias))} ${Math.abs(bias) === 1 ? "unit" : "units"}`
  return bias > 0 ? `Over-forecast by ${units}` : `Under-forecast by ${units}`
}

export function AccuracyCard({ accuracy, showProducts }: AccuracyCardProps) {
  const overall = accuracy?.overall
  const data = (accuracy?.weeks ?? []).map((week) => ({
    label: formatWeekLabel(week.week_start),
    predicted: week.predicted,
    actual: week.actual,
  }))
  const products = (accuracy?.products ?? []).slice(0, MAX_PRODUCT_ROWS)

  return (
    <section className="rounded-xl border border-border bg-card">
      <header className="flex flex-col gap-1 border-b border-border px-6 py-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-foreground">Forecast accuracy</h2>
          <p className="mt-0.5 text-sm text-muted-foreground">
            How close finished weekly forecasts were to what was actually sold.
          </p>
        </div>
        <div className="flex items-center gap-4 text-xs">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="h-0.5 w-3 rounded-full bg-[var(--chart-5)]" />
            Actual
          </span>
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="h-0.5 w-3 rounded-full bg-[var(--chart-1)]" />
            Forecast
          </span>
        </div>
      </header>

      {!accuracy ? (
        <div className="m-6 h-48 animate-pulse rounded-lg bg-secondary/50" />
      ) : overall && overall.evaluated === 0 ? (
        <div className="px-6 py-10 text-center">
          <h3 className="text-sm font-semibold">No finished forecasts yet</h3>
          <p className="mx-auto mt-1 max-w-md text-sm text-muted-foreground">
            A forecast is scored once its week is over and the sales for that week are in. Import
            the new sales, then run the forecast again.
          </p>
        </div>
      ) : (
        <div className="grid gap-6 px-6 py-6 lg:grid-cols-[220px_1fr]">
          <div className="flex flex-col gap-4">
            <div>
              <p className="font-mono text-4xl font-semibold tabular-nums text-foreground">
                {percent(overall?.accuracy ?? null)}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Accuracy over all scored weeks</p>
            </div>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-muted-foreground">Forecasts scored</dt>
                <dd className="font-mono tabular-nums">{formatNumber(overall?.evaluated ?? 0)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted-foreground">On target</dt>
                <dd className="font-mono tabular-nums">{percent(overall?.accurate_share ?? null)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted-foreground">Bias</dt>
                <dd className="text-right">{biasText(overall?.bias ?? 0)}</dd>
              </div>
            </dl>
          </div>

          <div className="min-w-0">
            <div className="h-56 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" className="focus:outline-none">
                <LineChart data={data} margin={{ top: 8, right: 16, left: 4, bottom: 0 }} tabIndex={-1}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                  <XAxis
                    dataKey="label"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                  />
                  <YAxis
                    axisLine={false}
                    tickLine={false}
                    width={48}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                    tickFormatter={(v: number) => formatCompact(v)}
                  />
                  <Tooltip
                    formatter={(value) => formatNumber(Number(value))}
                    contentStyle={{ borderRadius: 8, border: "1px solid var(--border)", background: "var(--card)" }}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="actual"
                    name="Actual"
                    stroke="var(--chart-5)"
                    strokeWidth={2.5}
                    dot={{ r: 3, fill: "var(--chart-5)", strokeWidth: 0 }}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="predicted"
                    name="Forecast"
                    stroke="var(--chart-1)"
                    strokeWidth={2.5}
                    strokeDasharray="5 4"
                    dot={{ r: 3, fill: "var(--chart-1)", strokeWidth: 0 }}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>

            {showProducts && products.length > 0 && (
              <div className="mt-4 border-t border-border pt-4">
                <h3 className="text-sm font-medium text-foreground">Least accurate products</h3>
                <ul className="mt-2 divide-y divide-border text-sm">
                  {products.map((product) => (
                    <li key={product.id} className="flex items-center justify-between gap-3 py-1.5">
                      <span className="truncate">{product.name}</span>
                      <span className="font-mono tabular-nums text-muted-foreground">
                        {percent(product.accuracy)} · {product.evaluated} scored
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
