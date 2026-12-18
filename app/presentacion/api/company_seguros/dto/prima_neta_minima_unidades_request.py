from pydantic import BaseModel


class PrimaNetaMinimaUnidadesRequest(BaseModel):
    """Prima neta minima (UF) del seguro individual de unidades de una compania.

    `None` elimina la configuracion (sin piso de prima neta).
    """

    prima_neta_minima: float | None
