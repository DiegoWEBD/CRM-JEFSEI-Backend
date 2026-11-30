from datetime import datetime

from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException

UNIDAD_DIAS = 'DIAS'
UNIDAD_MESES = 'MESES'
UNIDADES_VIGENCIA = (UNIDAD_DIAS, UNIDAD_MESES)

# La conversión de meses a días usa 30 días por mes (la vigencia se expresa
# en días enteros en toda la aplicación).
DIAS_POR_MES = 30

MINIMO_VALOR = 1
MAXIMO_VIGENCIA_DIAS = 3650
MAXIMO_VIGENCIA_MESES = 120


class ConfiguracionSeguridad:
    """Política de contraseñas del sistema (fila única en BD).

    Con ``vigencia_password_valor`` y ``vigencia_password_unidad`` en NULL la
    vigencia máxima está desactivada: las contraseñas no vencen.
    """

    def __init__(
        self,
        vigencia_password_valor: int | None = None,
        vigencia_password_unidad: str | None = None,
        actualizado_por: str | None = None,
        actualizado_en: datetime | None = None,
    ):
        self.vigencia_password_valor = vigencia_password_valor
        self.vigencia_password_unidad = vigencia_password_unidad
        self.actualizado_por = actualizado_por
        self.actualizado_en = actualizado_en

    @property
    def vigencia_habilitada(self) -> bool:
        return (
            self.vigencia_password_valor is not None
            and self.vigencia_password_unidad is not None
        )

    @property
    def vigencia_en_dias(self) -> int | None:
        if not self.vigencia_habilitada:
            return None

        if self.vigencia_password_unidad == UNIDAD_MESES:
            return self.vigencia_password_valor * DIAS_POR_MES

        return self.vigencia_password_valor

    def validar(self) -> None:
        """Valida la consistencia de la política.

        Levanta :class:`DatoInvalidoException` si la política es inválida.
        Desactivada (todo NULL) es un estado válido.
        """
        valor = self.vigencia_password_valor
        unidad = self.vigencia_password_unidad

        if valor is None and unidad is None:
            return

        if valor is None or unidad is None:
            raise DatoInvalidoException(
                'Debe indicar tanto el valor como la unidad de la vigencia'
            )

        if unidad not in UNIDADES_VIGENCIA:
            raise DatoInvalidoException(
                f'La unidad debe ser {UNIDAD_DIAS} o {UNIDAD_MESES}'
            )

        if valor < MINIMO_VALOR:
            raise DatoInvalidoException('La vigencia debe ser mayor a cero')

        if unidad == UNIDAD_DIAS and valor > MAXIMO_VIGENCIA_DIAS:
            raise DatoInvalidoException(
                f'La vigencia máxima en días es {MAXIMO_VIGENCIA_DIAS}'
            )

        if unidad == UNIDAD_MESES and valor > MAXIMO_VIGENCIA_MESES:
            raise DatoInvalidoException(
                f'La vigencia máxima en meses es {MAXIMO_VIGENCIA_MESES}'
            )
