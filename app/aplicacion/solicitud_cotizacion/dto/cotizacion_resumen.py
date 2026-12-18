from dataclasses import dataclass


@dataclass
class OpcionCotizacionResumen:
    tipo_cobertura: str
    prima_neta: float
    prima_bruta: float


@dataclass
class CotizacionResumen:
    id: int
    company: str
    opciones: list[OpcionCotizacionResumen]
    # ISO 8601; proviene del json_agg del servicio de consulta.
    fecha_vencimiento: str
    estado: str
