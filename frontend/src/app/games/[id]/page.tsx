import Link from "next/link";
import { GameDetails } from "@/components/game-details";
import { SiteHeader } from "@/components/site-header";
import { getGame } from "@/lib/api";
export default async function GameDetailPage({ params }: { params: Promise<{ id: string }> }) { const { id } = await params; const game = await getGame(id); return <main className="page-shell"><div className="container"><SiteHeader /><Link className="back-link" href="/">← Kataloğa dön</Link><GameDetails game={game} /><footer>GameScope · {game.name}</footer></div></main>; }
