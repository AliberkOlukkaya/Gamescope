import { GameCard } from "@/components/game-card";
import type { Game } from "@/types/game";

export function GameGrid({ games }: { games: Game[] }) {
  return <div className="game-grid">{games.map((game, index) => <GameCard key={game.id} game={game} priority={index < 4} />)}</div>;
}
