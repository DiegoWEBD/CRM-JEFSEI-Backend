from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException

INCENDIO = 'incendio'
INCENDIO_SISMO = 'incendio_sismo'
GENERAL = 'general'

TIPOS_COBERTURA = (INCENDIO, INCENDIO_SISMO, GENERAL)

ETIQUETAS_COBERTURA = {
    INCENDIO: 'Incendio',
    INCENDIO_SISMO: 'Incendio + Sismo',
    GENERAL: '',
}


class OpcionCobertura:
    """Una opción de cobertura de una cotización.

    Guarda los valores ya calculados. No recalcula primas: eso lo hace
    CotizacionFactory con ServicioCalculoPrimas.

    Regla de negocio: en la opción `incendio` la parte excenta (tasa,
    asistencia y prima) es siempre 0, porque la cobertura de incendio
    está obligatoriamente afecta a IVA por ley. Cualquier valor excento
    distinto de 0 en esa opción se rechaza.
    """

    def __init__(
        self,
        id: int | None,
        tipo_cobertura: str,
        tasa_afecta: float,
        tasa_excenta: float,
        tasa_politica: float,
        asistencia_afecta: float,
        asistencia_excenta: float,
        prima_afecta: float,
        prima_excenta: float,
        prima_neta: float,
        prima_iva: float,
        prima_bruta: float,
    ):
        if tipo_cobertura not in TIPOS_COBERTURA:
            raise DatoInvalidoException(f'Tipo de cobertura inválido: {tipo_cobertura}')

        if tipo_cobertura == INCENDIO and (
            tasa_excenta != 0 or asistencia_excenta != 0 or prima_excenta != 0
        ):
            raise DatoInvalidoException(
                'En la opción incendio la parte excenta (tasa, asistencia y prima) debe ser 0'
            )

        self.id = id
        self.tipo_cobertura = tipo_cobertura
        self.tasa_afecta = tasa_afecta
        self.tasa_excenta = tasa_excenta
        self.tasa_politica = tasa_politica
        self.asistencia_afecta = asistencia_afecta
        self.asistencia_excenta = asistencia_excenta
        self.prima_afecta = prima_afecta
        self.prima_excenta = prima_excenta
        self.prima_neta = prima_neta
        self.prima_iva = prima_iva
        self.prima_bruta = prima_bruta

    @property
    def etiqueta(self) -> str:
        """Etiqueta corta para mostrar en el estudio y el Excel."""
        return ETIQUETAS_COBERTURA[self.tipo_cobertura]
