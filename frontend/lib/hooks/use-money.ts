"use client"

import { useEffect, useState } from "react"
import { apiFetch } from "@/lib/api/client"
import { useAuth } from "@/lib/auth/auth-context"
import { getAccessToken } from "@/lib/auth/tokens"
import { formatCurrency, formatPrice, type DisplayCurrency } from "@/lib/format"

type ExchangeRate = { rate: number; date: string }

let request: Promise<ExchangeRate> | null = null

function loadRate() {
  request ??= apiFetch<ExchangeRate>("/api/exchange-rate/", { token: getAccessToken() }).catch((error) => {
    request = null
    throw error
  })
  return request
}

export function useMoney() {
  const { profile } = useAuth()
  const wanted: DisplayCurrency = profile?.currency ?? "EUR"
  const [exchange, setExchange] = useState<ExchangeRate | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (wanted !== "USD") return
    let active = true
    setFailed(false)
    loadRate()
      .then((result) => active && setExchange(result))
      .catch(() => active && setFailed(true))
    return () => {
      active = false
    }
  }, [wanted])

  const currency: DisplayCurrency = wanted === "USD" && exchange ? "USD" : "EUR"
  const rate = currency === "USD" && exchange ? exchange.rate : 1
  const convert = (eur: number) => eur * rate

  return {
    currency,
    rate,
    rateDate: currency === "USD" ? exchange?.date : undefined,
    loading: wanted === "USD" && !exchange && !failed,
    unavailable: wanted === "USD" && failed,
    convert,
    toEur: (shown: number) => shown / rate,
    money: (eur: number) => formatCurrency(convert(eur), currency),
    price: (eur: number) => formatPrice(convert(eur), currency),
  }
}
