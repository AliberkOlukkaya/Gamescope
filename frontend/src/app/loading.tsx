import { SiteHeader } from "@/components/site-header";
import { LoadingState } from "@/components/states";
export default function Loading() { return <main className="page-shell"><div className="container"><SiteHeader /><section className="hero-intro"><div><span className="eyebrow">Katalog yükleniyor</span><h1>Oyunlar hazırlanıyor.</h1></div></section><LoadingState /></div></main>; }
