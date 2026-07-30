export type NamedValue = { id?: number; name?: string; slug?: string };

export type RawgMetadata = {
  rawg_id: number;
  slug: string;
  name: string;
  description: string | null;
  background_image: string | null;
  released: string | null;
  genres: NamedValue[];
  tags: NamedValue[];
  platforms: NamedValue[];
  developers: NamedValue[];
  publishers: NamedValue[];
  rating: number | null;
  metacritic: number | null;
};

export type LatestPrice = {
  current_price: number | null;
  original_price: number | null;
  discount_percent: number;
  currency: string | null;
  is_free: boolean;
  collected_at: string;
};

export type Game = {
  id: string;
  source: string;
  external_id: string;
  name: string;
  latest_player_count: number | null;
  player_count_updated_at: string | null;
  enrichment_status: string | null;
  confidence: number | null;
  rawg: RawgMetadata | null;
  price: LatestPrice | null;
};

export type GameListResponse = {
  items: Game[];
  page: number;
  page_size: number;
  total: number;
};

export type GameQuery = Record<string, string | string[] | undefined>;
