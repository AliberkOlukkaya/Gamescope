"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useTransition } from "react";

export function GameSearch({ initialSearch = "" }: { initialSearch?: string }) {
  const params = useSearchParams();
  const pathname = usePathname();
  const router = useRouter();
  const [value, setValue] = useState(initialSearch);
  const [, startTransition] = useTransition();
  const currentSearch = params.get("search") ?? "";

  useEffect(() => {
    if (value.trim() === currentSearch) return;
    const timer = window.setTimeout(() => {
      const next = new URLSearchParams(params.toString());
      if (value.trim()) next.set("search", value.trim()); else next.delete("search");
      next.set("page", "1");
      startTransition(() => router.replace(`${pathname}?${next.toString()}`, { scroll: false }));
    }, 400);
    return () => window.clearTimeout(timer);
  }, [value, currentSearch, pathname, router, params]);

  return <label className="search-box"><span className="sr-only">Oyun ara</span><span aria-hidden="true">⌕</span><input value={value} onChange={(event) => setValue(event.target.value)} placeholder="Oyun adı ara…" /></label>;
}
