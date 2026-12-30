import re

CARACTERES_INVALIDOS = re.compile(r'[\\/:*?"<>|]+')


def sanear_nombre_archivo(nombre: str, fallback: str = 'archivo') -> str:
    """Devuelve un nombre de archivo seguro (sin caracteres inválidos de Windows)."""
    limpio = CARACTERES_INVALIDOS.sub(' ', nombre or '')
    limpio = re.sub(r'\s+', ' ', limpio).strip().strip('.')
    return limpio or fallback


def etiqueta_tipo_seguro(tipo_seguro: str | None) -> str:
    if tipo_seguro == 'individual':
        return 'Individual'
    return 'Colectivo'
