"""App 2 — Procesador: limpia el JSON crudo y lo guarda en MongoDB Atlas.

Capas: presentación (main), procesamiento (EpisodeCleaner, ProcessingService)
y persistencia (RawEpisodeReader, CleanEpisodeWriter, MongoEpisodeRepository).

Limpieza (lo que se explica en la demo):
  - Quita referencias tipo [24], comillas y asteriscos.
  - "N/A", "TBD" o vacío -> None (null en Mongo).
  - Fechas: extrae la parte ISO entre paréntesis, ej. (2015-10-19).
  - Viewers a float; códigos y números de episodio a int.
  - Deduplica por production_code y valida título/código presentes.

Uso:  python app2_processor.py   (requiere MONGO_URI en .env, ver .env.example)
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient, UpdateOne

RAW = Path(__file__).parent / "data" / "episodes_raw.json"
CLEAN = Path(__file__).parent / "data" / "episodes_clean.json"


# ---------- Capa de procesamiento ----------

class EpisodeCleaner:
    """Reglas de limpieza y validación de un registro."""

    def clean(self, raw: dict) -> dict | None:
        code = self._to_int(raw.get("production_code", ""))
        title = self._clean_text(raw.get("title_en", ""))
        if code is None or not title:
            return None  # registro inválido: se descarta
        return {
            "production_code": code,
            "season": int(raw["season"]),
            "episode_overall": self._to_int(raw.get("episode_overall", "")),
            "episode_in_season": self._to_int(raw.get("episode_in_season", "")),
            "title_en": title,
            "title_fr": self._clean_text(raw.get("title_fr")) or None,
            "directed_by": self._clean_text(raw.get("directed_by", "")),
            "written_by": self._to_list(raw.get("written_by", "")),
            "air_date_fr": self._iso_date(raw.get("air_date_fr_raw", "")),
            "air_date_us": self._iso_date(raw.get("air_date_us_raw", "")),
            "us_viewers": self._to_float(raw.get("us_viewers_raw", "")),
        }

    # Métodos internos (encapsulamiento): solo los usa esta clase.
    @staticmethod
    def _clean_text(s: str | None) -> str:
        if not s:
            return ""
        s = re.sub(r"\[[0-9]+\]", "", s)
        return re.sub(r"\s+", " ", s.replace("*", "")).strip().strip('"').strip()

    def _to_float(self, s: str) -> float | None:
        s = self._clean_text(s)
        return float(s) if re.fullmatch(r"[0-9]+(\.[0-9]+)?", s) else None

    def _to_int(self, s) -> int | None:
        s = self._clean_text(str(s))
        return int(s) if s.isdigit() else None

    def _to_list(self, s: str) -> list[str]:
        # La App 1 separa a los escritores con saltos de línea.
        names = (self._clean_text(n) for n in (s or "").split("\n"))
        return [n for n in names if n and n != "&"]

    @staticmethod
    def _iso_date(s: str) -> str | None:
        s = re.sub(r"\[[0-9]+\]", "", s or "")
        m = re.search(r"\d{4}-\d{2}-\d{2}", s)
        if m:
            return m.group(0)
        # Sin fecha ISO: convierte textos como "20 December 2015".
        m = re.search(r"\d{1,2} [A-Za-z]+ \d{4}|[A-Za-z]+ \d{1,2}, \d{4}", s)
        if not m:
            return None
        for fmt in ("%d %B %Y", "%B %d, %Y"):
            try:
                return datetime.strptime(m.group(0), fmt).date().isoformat()
            except ValueError:
                pass
        return None


# ---------- Capa de persistencia ----------

class RawEpisodeReader:
    """Lee el JSON crudo que generó la App 1."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[dict]:
        return json.loads(self._path.read_text(encoding="utf-8"))


class CleanEpisodeWriter:
    """Guarda una copia de los datos limpios en JSON."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def write(self, docs: list[dict]) -> None:
        self._path.write_text(json.dumps(docs, ensure_ascii=False, indent=2),
                              encoding="utf-8")


class MongoEpisodeRepository:
    """Única clase que habla con MongoDB."""

    def __init__(self, uri: str) -> None:
        self._collection = MongoClient(uri)["dapad_ladybug"]["episodes"]

    def upsert_many(self, docs: list[dict]) -> None:
        ops = [UpdateOne({"production_code": d["production_code"]}, {"$set": d}, upsert=True)
               for d in docs]
        if ops:
            self._collection.bulk_write(ops)


class ProcessingService:
    """Coordina el proceso: leer -> limpiar -> deduplicar -> guardar."""

    def __init__(self, reader: RawEpisodeReader, cleaner: EpisodeCleaner,
                 writer: CleanEpisodeWriter,
                 repository: MongoEpisodeRepository) -> None:
        self._reader = reader            # composición
        self._cleaner = cleaner
        self._writer = writer
        self._repository = repository

    def run(self) -> tuple[int, int, int]:
        raw = self._reader.read()
        cleaned = [d for d in (self._cleaner.clean(r) for r in raw) if d]
        unique = {d["production_code"]: d for d in cleaned}  # deduplicación
        self._writer.write(list(unique.values()))
        self._repository.upsert_many(list(unique.values()))
        return len(raw), len(cleaned), len(unique)


# ---------- Capa de presentación (consola) ----------

def main() -> None:
    load_dotenv(Path(__file__).parent / ".env")
    uri = os.environ.get("MONGO_URI")
    if not uri:
        raise SystemExit("Falta MONGO_URI en .env (ver .env.example). "
                         "No pongas la cadena en el código ni en el video.")

    service = ProcessingService(RawEpisodeReader(RAW), EpisodeCleaner(),
                                CleanEpisodeWriter(CLEAN),
                                MongoEpisodeRepository(uri))
    total, valid, unique = service.run()
    print(f"OK: {total} crudos -> {valid} válidos -> "
          f"{unique} únicos guardados en MongoDB Atlas")


if __name__ == "__main__":
    main()
