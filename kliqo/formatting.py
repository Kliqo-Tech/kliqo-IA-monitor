"""Formatação de números no padrão brasileiro, sem dependência de interface."""

from math import floor, log10


def number(value):
    """Inteiro com separador de milhar: 1234567 -> '1.234.567'."""
    return f"{value:,}".replace(",", ".")


def short(value):
    """Valor abreviado: 1500 -> '1,5 mil', 2_300_000 -> '2,3 mi'."""
    for scale, unit in ((10**9, "bi"), (10**6, "mi"), (1000, "mil")):
        if value >= scale:
            return f"{value / scale:.1f} {unit}".replace(".", ",")
    return str(round(value))


def nice_ceiling(value):
    """Menor valor 'redondo' (1, 2, 2,5 ou 5 × 10ⁿ) maior ou igual ao valor."""
    if value <= 0:
        return 1
    magnitude = 10 ** floor(log10(value))
    return next(step * magnitude for step in (1, 2, 2.5, 5, 10) if step * magnitude >= value)


def percent(value):
    """Percentual com vírgula decimal e sem zeros desnecessários: 12.5 -> '12,5%'."""
    return f"{value:g}".replace(".", ",") + "%"
