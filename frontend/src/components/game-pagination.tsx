"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

export function GamePagination({ page, pageSize, total }: { page: number; pageSize: number; total: number }) {
  const params = useSearchParams(); const router = useRouter(); const pathname = usePathname(); const pages = Math.max(1, Math.ceil(total / pageSize));
  function go(value: number) { const next = new URLSearchParams(params.toString()); next.set("page", String(value)); router.push(`${pathname}?${next}`); }
  const visible = Array.from({ length: Math.min(5, pages) }, (_, index) => Math.min(Math.max(1, page - 2), Math.max(1, pages - 4)) + index);
  return <nav className="pagination" aria-label="Oyun sayfaları"><button disabled={page <= 1} onClick={() => go(page - 1)}>← Önceki</button><div>{visible.map((value) => <button key={value} aria-current={page === value ? "page" : undefined} onClick={() => go(value)}>{value}</button>)}</div><button disabled={page >= pages} onClick={() => go(page + 1)}>Sonraki →</button></nav>;
}
