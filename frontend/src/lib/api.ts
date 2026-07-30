import type { Game, GameListResponse, GameQuery } from "@/types/game";

const browserApiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const apiUrl = process.env.API_INTERNAL_URL ?? browserApiUrl;

function queryString(query: GameQuery) {
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    const item = Array.isArray(value) ? value[0] : value;
    if (item !== undefined && item !== "") params.set(key, item);
  });
  return params.toString();
}

async function request<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${apiUrl}/api/v1${path}`, { cache: "no-store" });
  } catch {
    throw new Error("GameScope API bağlantısı kurulamadı. Backend servisinin çalıştığını kontrol edin.");
  }
  if (!response.ok) {
    throw new Error(response.status === 404 ? "Oyun bulunamadı." : `API isteği başarısız oldu (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export function getGames(query: GameQuery) {
  return request<GameListResponse>(`/games?${queryString(query)}`);
}

export function getGame(id: string) {
  return request<Game>(`/games/${encodeURIComponent(id)}`);
}

export async function getSectionGames(query: GameQuery) {
  try {
    return (await getGames({ page: "1", page_size: "4", include_total: "false", ...query })).items;
  } catch {
    return [];
  }
}
