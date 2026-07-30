import Image from "next/image";
import { formatPrice, names } from "@/lib/format";
import type { Game } from "@/types/game";

function DataList({ title, values }: { title: string; values: string[] }) { return <div className="detail-list"><small>{title}</small><p>{values.length ? values.join(" · ") : "Veri yok"}</p></div>; }
export function GameDetails({ game }: { game: Game }) {
  const rawg = game.rawg; const image = rawg?.background_image;
  return <article className="game-detail">
    <div className="detail-hero">{image ? <Image src={image} alt={`${game.name} arka plan görseli`} fill priority sizes="100vw" /> : <div className="cover-placeholder"><span>GS</span><small>Görsel yok</small></div>}<div className="hero-shade" /><div className="hero-content"><span className="eyebrow">{game.source} kataloğu</span><h1>{game.name}</h1><div className="hero-metrics"><span><small>RAWG</small>{rawg?.rating?.toFixed(1) ?? "—"}</span><span><small>Metacritic</small>{rawg?.metacritic ?? "—"}</span><span><small>Anlık oyuncu</small>{game.latest_player_count?.toLocaleString("tr-TR") ?? "Veri yok"}</span><strong>{formatPrice(game.price)}</strong></div></div></div>
    <div className="detail-layout"><section><h2>Oyun hakkında</h2><p className="description">{rawg?.description?.replace(/<[^>]*>/g, "") || "Bu oyun için açıklama verisi henüz bulunmuyor."}</p><DataList title="Etiketler" values={names(rawg?.tags ?? [], 12)} /></section><aside><DataList title="Türler" values={names(rawg?.genres ?? [], 8)} /><DataList title="Platformlar" values={names(rawg?.platforms ?? [], 8)} /><DataList title="Geliştirici" values={names(rawg?.developers ?? [], 8)} /><DataList title="Yayıncı" values={names(rawg?.publishers ?? [], 8)} /><DataList title="Çıkış tarihi" values={rawg?.released ? [new Intl.DateTimeFormat("tr-TR", { dateStyle: "long" }).format(new Date(rawg.released))] : []} />{game.price?.discount_percent ? <DataList title="İndirim" values={[`%${game.price.discount_percent}`]} /> : null}</aside></div>
  </article>;
}
