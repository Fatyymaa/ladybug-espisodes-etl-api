"""Modelo compartido: un episodio crudo tal como sale de la tabla.

Capa de dominio: no sabe nada de HTML ni de MongoDB. Eso permite
explicar en la demo que el modelo es independiente de la fuente.
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class Episode:
    production_code: int          # ej. 101, 226, 602 (clave única)
    season: int                   # 1..7, sale de la sección H3 de la tabla
    episode_overall: str = ""     # tal como viene en la tabla (texto)
    episode_in_season: str = ""
    title_en: str = ""
    title_fr: str | None = None   # algunas filas no traen título en francés
    directed_by: str = ""
    written_by: str = ""          # crudo: un nombre por línea; App 2 lo pasa a lista
    air_date_fr_raw: str = ""     # texto crudo; App 2 lo convierte a fecha ISO
    air_date_us_raw: str = ""
    us_viewers_raw: str = ""      # puede ser "N/A" o "TBD"; App 2 lo pasa a null

    def to_dict(self) -> dict:
        return dict(self.__dict__)
