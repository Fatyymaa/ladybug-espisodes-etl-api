# Proyecto final DAPAD — Episodios de Miraculous Ladybug

Sistema de extracción, procesamiento y consulta de los episodios de
*Miraculous: Tales of Ladybug & Cat Noir* desde Wikipedia, en 3 aplicaciones
Python con programación orientada a objetos y arquitectura en capas.

**Flujo:** Sitio web → JSON crudo → limpieza y validación → MongoDB Atlas → API REST

## Arquitectura en capas

| Aplicación | Presentación | Lógica | Acceso a datos |
|---|---|---|---|
| App 1 (scraper) | `main()` (consola) | `EpisodeTableParser`, `ScrapingService` | `LadybugCrawler` (HTTP), `JsonExporter` (archivo) |
| App 2 (procesador) | `main()` (consola) | `EpisodeCleaner`, `ProcessingService` | `RawEpisodeReader`, `CleanEpisodeWriter`, `MongoEpisodeRepository` |
| App 3 (API REST) | endpoints y `pagina_docs.html` | `EpisodeService` | `EpisodeRepository`, `MongoEpisodeRepository` |

El modelo de dominio `models.Episode` (usado por la App 1) no sabe nada de HTML ni de MongoDB.

## Programación orientada a objetos

- **Clases y objetos:** cada responsabilidad tiene su clase.
- **Encapsulamiento:** atributos y métodos internos con `_` (ej. `_visited`, `_collection`).
- **Abstracción:** `EpisodeRepository` define qué se puede consultar sin decir de qué base.
- **Herencia:** `MongoEpisodeRepository` (App 3) hereda de `EpisodeRepository`.
- **Composición:** los servicios se arman con otros objetos (ej. `ProcessingService`).
- **Polimorfismo:** no se forzó; hoy solo existe una implementación del repositorio.

## Aplicaciones

### App 1 — Scraper/Crawler (`app1_scraper.py`)
- Parte de la página principal de la serie en Wikipedia y sigue el enlace a la
  lista de episodios (sin repetir URLs visitadas).
- Recorre las tablas por temporada mapeando columnas **por encabezado**.
- Exporta `data/episodes_raw.json` con los datos **crudos**.

### App 2 — Procesador (`app2_processor.py`)
- Lee el JSON, quita referencias `[n]`, comillas y asteriscos.
- Convierte fechas a ISO, audiencia a número (`N/A`/`TBD` → `null`), códigos a enteros.
- Valida título y código, y deduplica por código de producción.
- Exporta una copia limpia a `data/episodes_clean.json`.
- Guarda en MongoDB Atlas (base `dapad_ladybug`, colección `episodes`).

### App 3 — API REST (`app3_api.py`, FastAPI)
- `GET /episodes` — filtros `season`, `year`, `writer`, `search` + paginación `page`/`limit`.
- `GET /episodes/{production_code}` — un episodio (404 si no existe).
- `GET /stats/seasons` — conteo y audiencia promedio por temporada.
- Página de instrucciones en `/docs`; documentación OpenAPI/Swagger en `/swagger`.

## Instalación y ejecución

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # y poner tu MONGO_URI de Atlas (no compartirla)
```

> En MongoDB Atlas: agregar tu IP en *Network Access*. La cadena `MONGO_URI`
> va solo en tu `.env` local; **no** va en el ZIP entregado ni en el video.

```bash
python app1_scraper.py    # genera data/episodes_raw.json
python app2_processor.py  # limpia y guarda en MongoDB
uvicorn app3_api:app --reload   # API en http://127.0.0.1:8000/docs
```

## Datos
- Temporadas 1–6 completas; temporada 7 parcial (solo filas con código numérico).
- Campos: `production_code`, `season`, `episode_overall`, `episode_in_season`,
  `title_en`, `title_fr`, `directed_by`, `written_by`, `air_date_fr`,
  `air_date_us`, `us_viewers`.
