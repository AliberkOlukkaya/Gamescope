import logging
import re
import unicodedata
from difflib import SequenceMatcher

from app.core.exceptions import ApplicationError
from app.integrations.rawg import RawgClient, RawgGameCandidate, RawgRateLimitError
from app.repositories.game import GameRepository
from app.schemas.rawg import EnrichmentGame, RawgEnrichmentResult, RawgMatchDecision

logger = logging.getLogger(__name__)


class RawgEnrichmentService:
    MATCH_THRESHOLD = 0.90
    REVIEW_THRESHOLD = 0.72
    MIN_MARGIN = 0.08

    def __init__(self, client: RawgClient, repository: GameRepository) -> None:
        self._client = client
        self._repository = repository

    async def enrich(self, batch_size: int) -> RawgEnrichmentResult:
        self._client.ensure_configured()
        games = await self._repository.get_unenriched_steam_games(batch_size)
        counts = {
            "processed": 0,
            "matched": 0,
            "unmatched": 0,
            "review_needed": 0,
            "updated": 0,
            "failed": 0,
        }
        for game in games:
            counts["processed"] += 1
            try:
                candidates = await self._client.search_games(game.name)
                decision = self.choose_match(game, candidates)
                detail = None
                if decision.status == "matched" and decision.candidate_rawg_id is not None:
                    detail = await self._client.get_game(decision.candidate_rawg_id)
                updated = await self._repository.save_rawg_decision(game.id, decision, detail)
                if decision.status == "matched" and not updated:
                    counts["review_needed"] += 1
                else:
                    counts[decision.status] += 1
                counts["updated"] += int(updated)
            except RawgRateLimitError:
                counts["failed"] += 1
                await self._repository.save_rawg_failure(game.id, "RAWG rate limit")
                break
            except ApplicationError as exc:
                counts["failed"] += 1
                logger.error("RAWG enrichment failed for game_id=%s: %s", game.id, exc.message)
                await self._repository.save_rawg_failure(game.id, exc.message)
            except Exception as exc:
                counts["failed"] += 1
                logger.exception("Unexpected RAWG enrichment failure for game_id=%s", game.id)
                await self._repository.save_rawg_failure(game.id, type(exc).__name__)
        return RawgEnrichmentResult(**counts)

    @classmethod
    def choose_match(
        cls, game: EnrichmentGame, candidates: list[RawgGameCandidate]
    ) -> RawgMatchDecision:
        if not candidates:
            return RawgMatchDecision(status="unmatched")

        ranked = sorted(
            ((cls.confidence(game, candidate), candidate) for candidate in candidates),
            key=lambda item: item[0],
            reverse=True,
        )
        best_score, best = ranked[0]
        runner_up = ranked[1][0] if len(ranked) > 1 else 0.0
        if best_score >= cls.MATCH_THRESHOLD and best_score - runner_up >= cls.MIN_MARGIN:
            status = "matched"
        elif best_score >= cls.REVIEW_THRESHOLD:
            status = "review_needed"
        else:
            status = "unmatched"
        return RawgMatchDecision(
            status=status,
            confidence=round(best_score, 4),
            candidate_rawg_id=best.id,
        )

    @classmethod
    def confidence(cls, game: EnrichmentGame, candidate: RawgGameCandidate) -> float:
        expected_name = cls._normalize_name(game.name)
        candidate_name = cls._normalize_name(candidate.name)
        name_similarity = SequenceMatcher(None, expected_name, candidate_name).ratio()
        score = name_similarity * 0.78

        candidate_platforms = {
            entry.platform.name.casefold() for entry in candidate.platforms
        }
        expected_platforms = {platform.casefold() for platform in game.platforms}
        score += 0.12 if candidate_platforms & expected_platforms else -0.12

        if game.released and candidate.released:
            year_delta = abs(game.released.year - candidate.released.year)
            score += 0.10 if year_delta == 0 else 0.04 if year_delta == 1 else -0.10
        elif expected_name == candidate_name:
            score += 0.10

        return max(0.0, min(1.0, score))

    @staticmethod
    def _normalize_name(value: str) -> str:
        ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
        return " ".join(re.sub(r"[^a-z0-9]+", " ", ascii_value.casefold()).split())
