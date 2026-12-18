from pydantic import BaseModel

from app.presentacion.api.cotizacion.dto.estado_cotizacion import EstadoCotizacion


class OpcionCoberturaJson(BaseModel):
    tipo_cobertura: str
    tasa_afecta: float
    tasa_excenta: float
    tasa_politica: float
    asistencia_afecta: float
    asistencia_excenta: float
    prima_afecta: float
    prima_excenta: float
    prima_neta: float
    prima_iva: float
    prima_bruta: float


class OpcionCotizacionRequest(BaseModel):
    tipo_cobertura: str
    modo: str
    tasa_afecta: float | None = None
    tasa_excenta: float | None = None
    tasa_politica: float | None = None
    prima_afecta: float | None = None
    prima_excenta: float | None = None
    asistencia_afecta: float = 0.0
    asistencia_excenta: float = 0.0


class CotizacionJson(BaseModel):
    id: int
    id_company: int
    monto_total_asegurado: float
    company: str
    fecha_emision: str
    fecha_vencimiento: str
    estado: EstadoCotizacion
    nombre_archivo: str | None = None
    archivo_base64: str | None = None
    opciones: list[OpcionCoberturaJson]
