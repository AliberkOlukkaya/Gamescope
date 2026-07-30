import { DiscoverySections } from "@/components/discovery-sections";
import { GameFilters } from "@/components/game-filters";
import { GameGrid } from "@/components/game-grid";
import { GamePagination } from "@/components/game-pagination";
import { GameSearch } from "@/components/game-search";
import { GameSort } from "@/components/game-sort";
import { SiteHeader } from "@/components/site-header";
import { EmptyState } from "@/components/states";
import { getGames } from "@/lib/api";
import type { GameQuery } from "@/types/game";

export default async function Home({ searchParams }: { searchParams: Promise<GameQuery> }) {
  const query = await searchParams;
  const result = await getGames({ page: query.page ?? "1", page_size: query.page_size ?? "24", ...query });
  return <main className="page-shell"><div className="container"><SiteHeader />
    <section className="hero-intro"><div><span className="eyebrow">176 bin+ oyun, tek katalog</span><h1>Sonraki oyunun burada.</h1><p>Steam kataloğunu gerçek fiyat, oyuncu ve RAWG verileriyle keşfet.</p></div><div className="catalog-stat"><strong>{result.total.toLocaleString("tr-TR")}</strong><span>eşleşen oyun</span></div></section>
    <DiscoverySections />
    <section className="catalog" id="catalog"><GameFilters /><div className="catalog-content"><div className="catalog-toolbar"><GameSearch key={String(query.search ?? "")} initialSearch={String(query.search ?? "")} /><GameSort /></div><div className="result-line"><strong>Oyun kataloğu</strong><span>{result.total.toLocaleString("tr-TR")} sonuç</span></div>{result.items.length ? <GameGrid games={result.items} /> : <EmptyState />}<GamePagination page={result.page} pageSize={result.page_size} total={result.total} /></div></section>
    <footer>GameScope · Gerçek oyun verileriyle keşif</footer>
  </div></main>;
}
