import type { LatestPrice } from "@/types/game";

export function formatPrice(price: LatestPrice | null) {
  if (!price) return "Fiyat verisi yok";
  if (price.is_free) return "Ücretsiz";
  if (price.current_price === null || !price.currency) return "Fiyat verisi yok";
  try {
    return new Intl.NumberFormat("tr-TR", {
      style: "currency",
      currency: price.currency,
    }).format(price.current_price / 100);
  } catch {
    return `${(price.current_price / 100).toFixed(2)} ${price.currency}`;
  }
}

export function names(items: Array<{ name?: string }>, limit = 3) {
  return items.map((item) => item.name).filter(Boolean).slice(0, limit) as string[];
}
