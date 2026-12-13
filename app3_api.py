"""App 3 — API REST con FastAPI, separada en capas.

  1. Acceso a datos: EpisodeRepository / MongoEpisodeRepository
  2. Servicios (lógica): EpisodeService
  3. Presentación: los endpoints

Uso:  uvicorn app3_api:app --reload   ->  http://127.0.0.1:8000/docs
Requiere MONGO_URI en .env (la misma base que llena la App 2).
"""
import os
from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pymongo import MongoClient

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")


# ---------- Capa de acceso a datos ----------

class EpisodeRepository(ABC):
    """Abstracción: QUÉ se puede pedir, sin decir de qué base sale."""

    @abstractmethod
    def find(self, query: dict, skip: int, limit: int) -> list[dict]: ...

    @abstractmethod
    def count(self, query: dict) -> int: ...

    @abstractmethod
    def find_one(self, production_code: int) -> dict | None: ...

    @abstractmethod
    def stats_by_season(self) -> list[dict]: ...


class MongoEpisodeRepository(EpisodeRepository):
    """Herencia: implementación con MongoDB. Única clase que habla con la base."""

    def __init__(self, uri: str) -> None:
        self._collection = MongoClient(uri)["dapad_ladybug"]["episodes"]

    def find(self, query: dict, skip: int, limit: int) -> list[dict]:
        cursor = (self._collection.find(query, {"_id": 0})
                  .sort("production_code").skip(skip).limit(limit))
        return list(cursor)

    def count(self, query: dict) -> int:
        return self._collection.count_documents(query)

    def find_one(self, production_code: int) -> dict | None:
        return self._collection.find_one({"production_code": production_code}, {"_id": 0})

    def stats_by_season(self) -> list[dict]:
        pipeline = [{"$group": {"_id": "$season",
                                "episode_count": {"$sum": 1},
                                "avg_us_viewers": {"$avg": "$us_viewers"}}},
                    {"$sort": {"_id": 1}}]
        return list(self._collection.aggregate(pipeline))


# ---------- Capa de servicios (lógica) ----------

class EpisodeService:
    """Decide qué filtros y qué página pedir. No sabe de HTTP."""

    def __init__(self, repository: EpisodeRepository) -> None:
        self._repository = repository   # composición

    def list_episodes(self, season: int | None, year: int | None,
                      writer: str | None, search: str | None,
                      page: int, limit: int) -> dict:
        query = self._build_query(season, year, writer, search)
        skip = (page - 1) * limit
        return {"page": page, "limit": limit,
                "total": self._repository.count(query),
                "items": self._repository.find(query, skip, limit)}

    def get_episode(self, production_code: int) -> dict | None:
        return self._repository.find_one(production_code)

    def season_stats(self) -> list[dict]:
        return [{"season": r["_id"], "episode_count": r["episode_count"],
                 "avg_us_viewers": r["avg_us_viewers"]}
                for r in self._repository.stats_by_season()]

    @staticmethod
    def _build_query(season, year, writer, search) -> dict:
        query: dict = {}
        if season is not None:
            query["season"] = season
        if writer:
            query["written_by"] = {"$regex": writer, "$options": "i"}
        if search:
            query["$or"] = [{"title_en": {"$regex": search, "$options": "i"}},
                            {"title_fr": {"$regex": search, "$options": "i"}}]
        if year is not None:
            query["$and"] = [{"$or": [{"air_date_fr": {"$regex": f"^{year}"}},
                                      {"air_date_us": {"$regex": f"^{year}"}}]}]
        return query


# ---------- Capa de presentación (endpoints) ----------

# /docs muestra nuestra página; la documentación automática queda en /swagger.
app = FastAPI(title="Ladybug Episodes API", version="1.0",
              docs_url="/swagger", redoc_url=None)


@lru_cache
def get_service() -> EpisodeService:
    """Arma las capas una sola vez."""
    return EpisodeService(MongoEpisodeRepository(os.environ["MONGO_URI"]))


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
@app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
def docs_page():
    """Página de instrucciones para usar la API."""
    return (BASE_DIR / "pagina_docs.html").read_text(encoding="utf-8")


@app.get("/episodes")
def list_episodes(season: int | None = None, year: int | None = None,
                  writer: str | None = None, search: str | None = None,
                  page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
                  service: EpisodeService = Depends(get_service)):
    """Consulta con filtros opcionales + paginación."""
    return service.list_episodes(season, year, writer, search, page, limit)


@app.get("/episodes/{production_code}")
def get_episode(production_code: int, service: EpisodeService = Depends(get_service)):
    """Consulta individual por código de producción (404 si no existe)."""
    episode = service.get_episode(production_code)
    if episode is None:
        raise HTTPException(status_code=404, detail="Episodio no encontrado")
    return episode


@app.get("/stats/seasons")
def season_stats(service: EpisodeService = Depends(get_service)):
    """Conteo y audiencia promedio por temporada."""
    return service.season_stats()
