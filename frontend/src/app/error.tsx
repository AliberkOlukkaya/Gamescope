"use client";
import { ErrorState } from "@/components/states";
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) { return <main className="page-shell"><div className="container state-page"><ErrorState reset={reset} /></div></main>; }
