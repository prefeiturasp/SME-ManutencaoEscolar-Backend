"""Constantes do app Material."""

from django.db import models

MESES = {
    "JAN": 1,
    "FEV": 2,
    "MAR": 3,
    "ABR": 4,
    "MAI": 5,
    "JUN": 6,
    "JUL": 7,
    "AGO": 8,
    "SET": 9,
    "OUT": 10,
    "NOV": 11,
    "DEZ": 12,
}


class Semestre(models.IntegerChoices):
    """Opções de semestre para os preços dos materiais."""

    PRIMEIRO_SEMESTRE = 1, "1º semestre"
    SEGUNDO_SEMESTRE = 2, "2º semestre"
