from datetime import datetime


class SolicitudCotizacion:
    def __init__(
        self, 
        id: int | None,
        fecha: datetime, 
        nombre_riesgo: str,
        informacion_completa: bool,
        rut_ejecutivo_comercial: str,
        nombre_ejecutivo_comercial: str,
        prioridad: str, 
        observaciones: str | None,
        tipo: str,
        producto: str,
        recotizacion: bool,
        motivo_recotizacion: str | None,
        monto_asegurado: float | None = None,
        cantidad_cotizaciones: int = 0,
        estudio_disponible: bool = False
    ):
        self.id = id
        self.fecha = fecha
        self.prioridad = prioridad
        self.observaciones = observaciones
        self.tipo = tipo
        self.recotizacion = recotizacion
        self.motivo_recotizacion = motivo_recotizacion
        self.monto_asegurado = monto_asegurado
        self.nombre_riesgo = nombre_riesgo
        self.informacion_completa = informacion_completa
        self.rut_ejecutivo_comercial = rut_ejecutivo_comercial
        self.nombre_ejecutivo_comercial = nombre_ejecutivo_comercial
        self.producto = producto
        self.cantidad_cotizaciones = cantidad_cotizaciones
        self.estudio_disponible = estudio_disponible