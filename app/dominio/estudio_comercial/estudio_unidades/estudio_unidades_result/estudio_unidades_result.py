from app.dominio.estudio_comercial.estudio_unidades.grupo_unidades.grupo_unidades import GrupoUnidades
from app.dominio.estudio_comercial.estudio_unidades.total_company.total_company import TotalCompany
from app.dominio.estudio_comercial.estudio_unidades.valorizacion_unidades.valorizacion_unidades import ValorizacionUnidades
from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCobertura, ConceptoCoberturaProductoCompany


class EstudioUnidadesResult:
    """Datos del estudio comercial del seguro de unidades.

    La información se calcula desde la alícuota importada (unidades no
    descartadas) agrupadas por monto asegurado, para el documento de unidades.
    """

    def __init__(
        self,
        nombre_condominio: str,
        direccion: str,
        comuna: str,
        year_construccion: int,
        numero_pisos: int,
        metros_cuadrados: float,
        cantidad_unidades: int,
        valorizacion: ValorizacionUnidades,
        id_prospecto: int,
        numero_torres: int,
        materialidad: str,
        tipo_unidades: str,
        detalle_locales_comerciales: str
    ) -> None:
        self.id_prospecto = id_prospecto
        self.nombre_condominio = nombre_condominio
        self.direccion = direccion
        self.comuna = comuna
        self.year_construccion = year_construccion
        self.numero_pisos = numero_pisos
        self.numero_torres = numero_torres
        self.materialidad = materialidad
        self.metros_cuadrados = metros_cuadrados
        self.cantidad_unidades = cantidad_unidades
        self.valorizacion = valorizacion
        self.tipo_unidades = tipo_unidades
        self.detalle_locales_comerciales = detalle_locales_comerciales
        self.cantidad_subterraneos: int | None = None
        self.grupos: list[GrupoUnidades] = []
        self.totales: list[TotalCompany] = []
        self.cantidad_unidades_descartadas = 0
        self.tipo_seguro: str = 'colectiva'
        # Matriz de coberturas/deducibles por compañía para la plantilla.
        self.conceptos_cobertura: list[ConceptoCobertura] = []
        # {id_company: {id_concepto: ConceptoCoberturaProductoCompany}}
        self.valores_cobertura_por_company: dict[int, dict[int, ConceptoCoberturaProductoCompany]] = {}
