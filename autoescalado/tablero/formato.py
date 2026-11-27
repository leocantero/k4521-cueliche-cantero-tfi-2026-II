"""Formato de números para el tablero (estilo argentino: 12.345,6)."""


def fmt(v, decimales):
    """Número con formato argentino: 12.345,6."""
    texto = f"{v:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def corto(v):
    """Número sin ceros decimales sobrantes: 1 -> "1", 0,5 -> "0,5"."""
    return f"{v:.3f}".rstrip("0").rstrip(".").replace(".", ",")
