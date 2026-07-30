import Image from "next/image";
import Link from "next/link";
import { formatPrice, names } from "@/lib/format";
import type { Game } from "@/types/game";

export function GameCard({ game, priority = false }: { game: Game; priority?: boolean }) {
  const image = game.rawg?.background_image;
  const genres = names(game.rawg?.genres ?? [], 2);
  const platforms = names(game.rawg?.platforms ?? [], 2);
  return (
    <Link href={`/games/${game.id}`} className="game-card" aria-label={`${game.name} detaylarını aç`}>
      <div className="game-cover">
        {image ? (
          <Image src={image} alt={`${game.name} kapak görseli`} fill sizes="(max-width: 640px) 100vw, (max-width: 1100px) 50vw, 25vw" priority={priority} />
        ) : (
          <div className="cover-placeholder" role="img" aria-label={`${game.name} için kapak görseli yok`}><span>GS</span><small>Görsel yok</small></div>
        )}
        {game.price?.discount_percent ? <span className="discount-badge">−%{game.price.discount_percent}</span> : null}
      </div>
      <div className="game-card-body">
        <div className="card-kicker"><span>{game.source.toUpperCase()}</span><span>{game.rawg?.released?.slice(0, 4) ?? "Tarih yok"}</span></div>
        <h3>{game.name}</h3>
        <div className="tag-row">{genres.length ? genres.map((genre) => <span key={genre}>{genre}</span>) : <span>Tür verisi yok</span>}</div>
        <p className="platform-line">{platforms.length ? platforms.join(" · ") : "Platform verisi yok"}</p>
        <div className="card-stats">
          <span><small>RAWG</small>{game.rawg?.rating?.toFixed(1) ?? "—"}</span>
          <span><small>Metacritic</small>{game.rawg?.metacritic ?? "—"}</span>
          <strong>{formatPrice(game.price)}</strong>
        </div>
      </div>
    </Link>
  );
}
