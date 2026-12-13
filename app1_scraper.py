"""App 1 — Crawler/Scraper de consola (Python + HTML estático).

Capas: presentación (main), lógica de extracción (EpisodeTableParser,
ScrapingService), acceso HTTP (LadybugCrawler) y salida (JsonExporter).

Flujo:
  1. GET a la página principal de la serie en Wikipedia.
  2. Seguir el enlace a "List of ... episodes" (crawling, sin repetir URLs).
  3. Recorrer las tablas por temporada mapeando por ENCABEZADO (no por
     posición fija: T2 y T3 no traen columna de audiencia).
  4. Exportar JSON crudo (sin limpiar) a data/episodes_raw.json.

Uso:  python app1_scraper.py
"""
import json
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from models import Episode

SERIES_URL = "https://en.wikipedia.org/wiki/Miraculous:_Tales_of_Ladybug_%26_Cat_Noir"
HEADERS = {"User-Agent": "DAPAD-school-project/1.0 (educational scraping)"}
OUT = Path(__file__).parent / "data" / "episodes_raw.json"


# ---------- Capa de acceso HTTP ----------

class LadybugCrawler:
    """Solo descarga páginas y sigue enlaces."""

    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.headers.update(HEADERS)
        self._visited: set[str] = set()

    @property
    def visited_count(self) -> int:
        return len(self._visited)

    def get(self, url: str) -> BeautifulSoup:
        if url in self._visited:
            raise ValueError(f"URL repetida, se evita el ciclo: {url}")
        self._visited.add(url)
        resp = self._session.get(url, timeout=30)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")

    def find_episodes_page(self, soup: BeautifulSoup) -> str:
        for a in soup.select("a[href]"):
            text = a.get_text().lower()
            if "list of miraculous" in text and "episode" in text:
                href = a["href"]
                return "https://en.wikipedia.org" + href if href.startswith("/") else href
        raise RuntimeError("No se encontró el enlace a la lista de episodios")


# ---------- Capa de lógica de extracción ----------

class EpisodeTableParser:
    """Convierte las tablas HTML en objetos Episode."""

    # Encabezado (solo sus letras) -> campo. Mapear por encabezado permite
    # que las temporadas sin columna de audiencia funcionen igual.
    HEADER_PATTERNS = {
        "nooverall": "episode_overall",
        "noinseason": "episode_in_season",
        "directedby": "directed_by",
        "writtenby": "written_by",
        "originalairdate": "air_date_fr_raw",
        "usair": "air_date_us_raw",          # "U.S. air date"
        "usrelease": "air_date_us_raw",      # "U.S. release date"
        "usviewers": "us_viewers_raw",
        "prodcode": "production_code",
    }
    # Sin estas columnas la tabla no es de episodios (ej. webisodios).
    REQUIRED = {"production_code", "episode_in_season"}

    def parse(self, soup: BeautifulSoup) -> list[Episode]:
        episodes: list[Episode] = []
        for h3 in soup.find_all("h3"):
            m = re.search(r"[Ss]eason\s+(\d+)", h3.get_text())
            if not m:
                continue
            season = int(m.group(1))
            table = h3.find_next("table", class_="wikitable")
            if table is None:
                continue
            episodes.extend(self._parse_table(table, season))
        return episodes

    def _parse_table(self, table, season: int) -> list[Episode]:
        grid = self._to_grid(table)
        if not grid:
            return []
        headers = [re.sub(r"[^a-z]", "", re.sub(r"\[.*?\]", "", c.get_text().lower()))
                   for c in grid[0]]
        col = {field: i for i, h in enumerate(headers)
               for start, field in self.HEADER_PATTERNS.items() if h.startswith(start)}
        title_idx = next((i for i, h in enumerate(headers) if "title" in h), None)
        if title_idx is None or not self.REQUIRED <= col.keys():
            return []

        rows: list[Episode] = []
        for cells in grid[1:]:
            if len(cells) < len(headers):
                continue  # fila de resumen o separador

            def text(field: str, sep: str = " ") -> str:
                return cells[col[field]].get_text(sep, strip=True) if field in col else ""

            code = text("production_code", "")
            if not code.isdigit():
                continue  # filas TBA/TBD: se descartan

            title_en, title_fr = self._split_titles(cells[title_idx])
            rows.append(Episode(
                production_code=int(code),
                season=season,
                title_en=title_en,
                title_fr=title_fr,
                episode_overall=text("episode_overall", ""),
                episode_in_season=text("episode_in_season", ""),
                directed_by=text("directed_by"),
                written_by=text("written_by", "\n"),
                air_date_fr_raw=text("air_date_fr_raw"),
                air_date_us_raw=text("air_date_us_raw"),
                us_viewers_raw=text("us_viewers_raw", ""),
            ))
        return rows

    @staticmethod
    def _to_grid(table) -> list[list]:
        """Convierte la tabla en filas completas, repitiendo las celdas combinadas."""
        grid: list[list] = []
        pending: dict[int, tuple[int, object]] = {}   # columna -> (filas restantes, celda)
        for tr in table.find_all("tr"):
            cells = tr.find_all(["th", "td"], recursive=False)
            row: list = []
            i = 0
            while i < len(cells) or len(row) in pending:
                pos = len(row)
                if pos in pending:
                    left, cell = pending.pop(pos)
                    row.append(cell)
                    if left > 1:
                        pending[pos] = (left - 1, cell)
                    continue
                cell = cells[i]
                i += 1
                span = int(cell.get("rowspan", 1))
                for _ in range(int(cell.get("colspan", 1))):
                    if span > 1:
                        pending[len(row)] = (span - 1, cell)
                    row.append(cell)
            grid.append(row)
        return grid

    @staticmethod
    def _split_titles(cell) -> tuple[str, str | None]:
        # La celda trae el título EN entre comillas y el FR en otra línea.
        lines = [ln.strip() for ln in cell.get_text("\n").splitlines() if ln.strip()]
        en = re.sub(r"\[[0-9]+\]", "", lines[0]).strip().strip('"').strip() if lines else ""
        fr = None
        if len(lines) > 1:
            fr = re.sub(r"\[[0-9]+\]", "", lines[1]).strip().strip("*").strip() or None
        return en, fr


class ScrapingService:
    """Coordina el proceso: descargar -> seguir enlace -> extraer."""

    def __init__(self, crawler: LadybugCrawler, parser: EpisodeTableParser) -> None:
        self._crawler = crawler      # composición
        self._parser = parser

    def run(self, start_url: str) -> list[Episode]:
        episodes_url = self._crawler.find_episodes_page(self._crawler.get(start_url))
        print(f"Página de episodios: {episodes_url}")
        return self._parser.parse(self._crawler.get(episodes_url))


# ---------- Capa de salida de datos ----------

class JsonExporter:
    """Guarda los episodios crudos en un archivo JSON."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def export(self, episodes: list[Episode]) -> None:
        self._path.parent.mkdir(exist_ok=True)
        self._path.write_text(
            json.dumps([e.to_dict() for e in episodes], ensure_ascii=False, indent=2),
            encoding="utf-8")


# ---------- Capa de presentación (consola) ----------

def main() -> None:
    crawler = LadybugCrawler()
    episodes = ScrapingService(crawler, EpisodeTableParser()).run(SERIES_URL)
    if not episodes:
        raise SystemExit("No se extrajo ningún episodio; no se modificó el JSON.")
    JsonExporter(OUT).export(episodes)
    print(f"OK: {len(episodes)} episodios -> {OUT}")
    print(f"URLs visitadas (sin repetir): {crawler.visited_count}")


if __name__ == "__main__":
    main()
