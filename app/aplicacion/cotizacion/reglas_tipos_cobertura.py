from app.dominio.cotizacion.opcion_cobertura import GENERAL, INCENDIO, INCENDIO_SISMO
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException

# Solo estas dos líneas de negocio distinguen incendio de incendio + sismo.
# El resto de solicitudes cotizan una única opción `general`.
TIPOS_SOLICITUD_CON_INCENDIO = ('unidades', 'espacios_comunes')


def validar_tipos_opciones(tipo_solicitud: str, tipos_opciones: list[str]) -> None:
    """Valida qué opciones de cobertura corresponden al tipo de solicitud.

    - `unidades` y `espacios_comunes`: 1 o 2 opciones, `incendio` y/o
      `incendio_sismo`, sin repetir.
    - Cualquier otro tipo de solicitud: exactamente una opción `general`.
    """
    if len(set(tipos_opciones)) != len(tipos_opciones):
        raise DatoInvalidoException('No se puede repetir una opción de cobertura')

    if tipo_solicitud in TIPOS_SOLICITUD_CON_INCENDIO:
        if not tipos_opciones:
            raise DatoInvalidoException(
                'Debe cotizar al menos una opción: incendio o incendio + sismo'
            )

        permitidos = {INCENDIO, INCENDIO_SISMO}
        if not set(tipos_opciones).issubset(permitidos):
            raise DatoInvalidoException(
                'Para esta solicitud solo se permiten las opciones incendio e incendio + sismo'
            )
        return

    if tipos_opciones != [GENERAL]:
        raise DatoInvalidoException(
            'Para esta solicitud la única opción de cobertura permitida es general'
        )
