import { GameCard } from "@/components/game-card";
import { getSectionGames } from "@/lib/api";

export async function DiscoverySections() {
  const [popular, rated, free, discounted] = await Promise.all([
    getSectionGames({ sort: "popular" }), getSectionGames({ sort: "rating_desc" }),
    getSectionGames({ free_only: "true", sort: "name_asc" }), getSectionGames({ discounted_only: "true", sort: "discount_desc" }),
  ]);
  const sections = [["Şu an popüler", popular], ["En yüksek puanlı", rated], ["Ücretsiz oyunlar", free], ["İndirim fırsatları", discounted]] as const;
  return <div className="discovery-sections">{sections.map(([title, games]) => <section key={title}><div className="section-heading"><h2>{title}</h2><span>{games.length ? `${games.length} seçki` : "Veri bekleniyor"}</span></div>{games.length ? <div className="rail">{games.map((game) => <GameCard game={game} key={game.id} />)}</div> : <div className="section-empty">Bu bölüm için kayıtlı veri henüz bulunmuyor.</div>}</section>)}</div>;
}
