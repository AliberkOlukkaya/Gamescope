"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { FormEvent } from "react";

const tracked = ["genre", "platform", "min_price", "max_price", "free_only", "discounted_only", "min_rating", "released_year", "source"];

export function GameFilters() {
  const params = useSearchParams(); const pathname = usePathname(); const router = useRouter();
  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const data = new FormData(event.currentTarget); const next = new URLSearchParams(params.toString());
    tracked.forEach((key) => { const value = data.get(key)?.toString() ?? ""; if (value) next.set(key, key.includes("price") ? String(Math.round(Number(value) * 100)) : value); else next.delete(key); });
    next.set("page", "1"); router.push(`${pathname}?${next}`);
  }
  const active = tracked.filter((key) => params.has(key));
  return <aside className="filter-panel">
    <div className="filter-heading"><div><span className="eyebrow">Katalog</span><h2>Filtreler</h2></div><button type="button" onClick={() => router.push(pathname)}>Temizle</button></div>
    <form onSubmit={apply} key={params.toString()}>
      <label>Tür<input name="genre" defaultValue={params.get("genre") ?? ""} placeholder="Örn. Action" /></label>
      <label>Platform<input name="platform" defaultValue={params.get("platform") ?? ""} placeholder="Örn. PC" /></label>
      <div className="field-pair"><label>Min. fiyat<input type="number" min="0" step="0.01" name="min_price" defaultValue={params.get("min_price") ? Number(params.get("min_price")) / 100 : ""} /></label><label>Maks. fiyat<input type="number" min="0" step="0.01" name="max_price" defaultValue={params.get("max_price") ? Number(params.get("max_price")) / 100 : ""} /></label></div>
      <label>Minimum RAWG puanı<select name="min_rating" defaultValue={params.get("min_rating") ?? ""}><option value="">Tümü</option><option value="3">3+</option><option value="3.5">3,5+</option><option value="4">4+</option><option value="4.5">4,5+</option></select></label>
      <label>Çıkış yılı<input type="number" min="1950" max="2100" name="released_year" defaultValue={params.get("released_year") ?? ""} placeholder="2024" /></label>
      <label>Kaynak<select name="source" defaultValue={params.get("source") ?? ""}><option value="">Tümü</option><option value="steam">Steam</option></select></label>
      <label className="check-row"><input type="checkbox" name="free_only" value="true" defaultChecked={params.get("free_only") === "true"} />Yalnızca ücretsiz</label>
      <label className="check-row"><input type="checkbox" name="discounted_only" value="true" defaultChecked={params.get("discounted_only") === "true"} />Yalnızca indirimli</label>
      <button className="primary-button" type="submit">Filtreleri uygula</button>
    </form>
    {active.length ? <div className="active-filters" aria-label="Seçili filtreler">{active.map((key) => <button key={key} onClick={() => { const next = new URLSearchParams(params.toString()); next.delete(key); next.set("page", "1"); router.push(`${pathname}?${next}`); }}>{key.replaceAll("_", " ")}: {params.get(key)} ×</button>)}</div> : null}
  </aside>;
}
