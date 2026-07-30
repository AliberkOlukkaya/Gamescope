"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

export function GameSort() {
  const params = useSearchParams(); const pathname = usePathname(); const router = useRouter();
  return <label className="sort-control"><span>Sırala</span><select value={params.get("sort") ?? "name_asc"} onChange={(event) => { const next = new URLSearchParams(params.toString()); next.set("sort", event.target.value); next.set("page", "1"); router.push(`${pathname}?${next}`); }}>
    <option value="name_asc">İsim A–Z</option><option value="name_desc">İsim Z–A</option>
    <option value="released_desc">En yeni</option><option value="released_asc">En eski</option>
    <option value="rating_desc">RAWG puanı</option><option value="metacritic_desc">Metacritic</option>
    <option value="price_asc">Fiyat: düşük</option><option value="price_desc">Fiyat: yüksek</option>
    <option value="discount_desc">İndirim oranı</option><option value="popular">Anlık oyuncu</option>
  </select></label>;
}
