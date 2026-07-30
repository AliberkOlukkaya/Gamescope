import Link from "next/link";
import { ApiStatus } from "@/components/api-status";

export function SiteHeader() {
  return (
    <header className="site-header">
      <Link href="/" className="brand" aria-label="GameScope ana sayfa">
        <span className="logo-mark">G</span>
        <span><strong>GameScope</strong><small>Oyun keşif platformu</small></span>
      </Link>
      <ApiStatus />
    </header>
  );
}
