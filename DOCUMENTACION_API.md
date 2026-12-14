# Documentación de la API REST — Episodios de Miraculous Ladybug

API de **solo lectura** hecha con FastAPI. Consulta los 166 episodios guardados en
MongoDB Atlas (base `dapad_ladybug`, colección `episodes`).

- **URL base:** `http://127.0.0.1:8000`
- **Método:** todas las operaciones son `GET`
- **Formato de respuesta:** JSON
- **Autenticación:** no requiere
- **Ejecutar:** `uvicorn app3_api:app --reload`
- **Documentación interactiva:** `/docs` (guía de uso) y `/swagger` (OpenAPI)

## Endpoints

| Ruta | Qué devuelve |
|---|---|
| `/episodes` | Lista de episodios, con filtros y paginación |
| `/episodes/{production_code}` | Un episodio |
| `/stats/seasons` | Estadísticas por temporada |

## 1. Lista de episodios — `GET /episodes`

Todos los parámetros son opcionales y se pueden combinar. Los resultados salen
ordenados por código de producción.

| Parámetro | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `season` | entero | Temporada | `?season=1` |
| `year` | entero | Año de estreno en Francia o en EE. UU. | `?year=2015` |
| `writer` | texto | Nombre o parte del nombre de un escritor | `?writer=Thibaudeau` |
| `search` | texto | Parte del título en inglés o francés | `?search=bubbler` |
| `page` | entero (mínimo 1) | Página. Por defecto: 1 | `?page=2` |
| `limit` | entero (1 a 100) | Resultados por página. Por defecto: 20 | `?limit=5` |

`writer` y `search` no distinguen mayúsculas de minúsculas.

**Ejemplo:** `GET /episodes?season=1&limit=1`

```json
{
  "page": 1,
  "limit": 1,
  "total": 26,
  "items": [
    {
      "production_code": 101,
      "season": 1,
      "episode_overall": 1,
      "episode_in_season": 1,
      "title_en": "Stormy Weather",
      "title_fr": "Climatika",
      "directed_by": "Thomas Astruc",
      "written_by": [
        "Fred Lenoir"
      ],
      "air_date_fr": "2015-10-19",
      "air_date_us": "2015-12-20",
      "us_viewers": 1.47
    }
  ]
}
```

`total` es la cantidad de episodios que cumplen los filtros, no solo los de la página.
Si no hay coincidencias, `items` es una lista vacía.

## 2. Un episodio — `GET /episodes/{production_code}`

**Ejemplo:** `GET /episodes/101`

```json
{
  "production_code": 101,
  "season": 1,
  "episode_overall": 1,
  "episode_in_season": 1,
  "title_en": "Stormy Weather",
  "title_fr": "Climatika",
  "directed_by": "Thomas Astruc",
  "written_by": [
    "Fred Lenoir"
  ],
  "air_date_fr": "2015-10-19",
  "air_date_us": "2015-12-20",
  "us_viewers": 1.47
}
```

**Si no existe** (`GET /episodes/999`), responde con estado `404`:

```json
{"detail": "Episodio no encontrado"}
```

## 3. Estadísticas — `GET /stats/seasons`

Cuenta los episodios de cada temporada y calcula su audiencia promedio en
EE. UU. (en millones). Si una temporada no tiene datos de audiencia, el promedio es `null`.

```json
[
  {
    "season": 1,
    "episode_count": 26,
    "avg_us_viewers": 1.1184615384615384
  },
  {
    "season": 2,
    "episode_count": 26,
    "avg_us_viewers": null
  },
  {
    "season": 3,
    "episode_count": 26,
    "avg_us_viewers": null
  },
  {
    "season": 4,
    "episode_count": 26,
    "avg_us_viewers": 0.3565384615384615
  },
  {
    "season": 5,
    "episode_count": 27,
    "avg_us_viewers": 0.18925925925925927
  },
  {
    "season": 6,
    "episode_count": 26,
    "avg_us_viewers": 0.17538461538461542
  },
  {
    "season": 7,
    "episode_count": 9,
    "avg_us_viewers": null
  }
]
```

## Campos de un episodio

| Campo | Tipo | Descripción |
|---|---|---|
| `production_code` | entero | Código de producción (identificador único) |
| `season` | entero | Temporada |
| `episode_overall` | entero | Número de episodio en la serie |
| `episode_in_season` | entero | Número dentro de la temporada |
| `title_en` | texto | Título en inglés |
| `title_fr` | texto o `null` | Título en francés |
| `directed_by` | texto | Dirección |
| `written_by` | lista de textos | Escritores |
| `air_date_fr` | texto o `null` | Estreno en Francia (`AAAA-MM-DD`) |
| `air_date_us` | texto o `null` | Estreno en EE. UU. (`AAAA-MM-DD`) |
| `us_viewers` | número o `null` | Audiencia en EE. UU., en millones |

## Códigos de estado

| Código | Significado |
|---|---|
| `200` | Consulta correcta |
| `404` | El episodio no existe |
| `422` | Parámetro inválido (ej. `limit=500` o `season=abc`) |
