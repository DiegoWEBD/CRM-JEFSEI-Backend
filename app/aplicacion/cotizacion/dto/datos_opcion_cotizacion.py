from dataclasses import dataclass


@dataclass
class DatosOpcionCotizacion:
    """Entrada cruda de una opción de cobertura, antes de calcular primas.

    `modo` indica si se cotiza por tasa o por prima, igual que hoy.
    """

    tipo_cobertura: str
    modo: str
    tasa_afecta: float = 0.0
    tasa_excenta: float = 0.0
    tasa_politica: float = 0.0
    prima_afecta: float = 0.0
    prima_excenta: float = 0.0
    asistencia_afecta: float = 0.0
    asistencia_excenta: float = 0.0
