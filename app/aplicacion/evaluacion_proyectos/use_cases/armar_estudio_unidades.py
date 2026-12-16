from docxtpl import DocxTemplate, RichText
from pathlib import Path
from datetime import datetime, timezone

from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.dominio.estudio_comercial.estudio_unidades.estudio_unidades_result.estudio_unidades_result import EstudioUnidadesResult
from app.dominio.estudio_comercial.estudio_unidades.grupo_unidades.grupo_unidades import GrupoUnidades
from app.dominio.estudio_comercial.estudio_unidades.prima_company.prima_company import PrimaCompany
from app.dominio.estudio_comercial.estudio_unidades.total_company.total_company import TotalCompany
from app.dominio.estudio_comercial.estudio_unidades.valorizacion_unidades.valorizacion_unidades import ValorizacionUnidades
from app.aplicacion.proceso_comercial.use_cases.calcular_desglose_reconstruccion_unidades import (
    CalcularDesgloseReconstruccionUnidadesUseCase,
)
from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.cotizacion.repositorio_cotizaciones import RepositorioCotizaciones
from app.dominio.cotizacion.servicio_calculo_valor_cuota import ServicioCalculoValorCuota
from app.dominio.estudio_comercial.desglose_unidades.calculadora_desglose_unidades import CalculadoraDesgloseUnidades
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.factor_cuotas_company.factor_cuotas_company import FactorCuotasCompany
from app.dominio.proceso_comercial.repositorio_procesos_comerciales import RepositorioProcesosComerciales
from app.dominio.prospecto.prospecto_condominio.servicio_calculo_reconstruccion import ServicioCalculoReconstruccion
from app.dominio.solicitud_cotizacion.repositorio_solicitudes_cotizacion import RepositorioSolicitudesCotizacion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion import SolicitudCotizacion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.desglose_reconstruccion_unidad import DesgloseReconstruccionUnidad
from app.dominio.unidades.repositorio_unidades_alicuotas import RepositorioUnidadesAlicuotas
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.lib.convertir_numero_a_formato_chileno import convertir_numero_a_formato_chileno

ETIQUETA_COBERTURA_ESTUDIO = {
    'incendio': 'Sólo incendio',
    'incendio_sismo': 'Incendio + Sismo',
    'general': '',
}

ORDEN_COBERTURA_ESTUDIO = {
    'incendio': 0,
    'incendio_sismo': 1,
    'general': 2,
}

MESES = (
    'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
    'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
)


def titulo_grupo_unidades(cantidad_unidades: int, monto_asegurado: float) -> str:
    """Título de un grupo de unidades por monto asegurado, en singular o plural."""

    monto = convertir_numero_a_formato_chileno(monto_asegurado)

    if cantidad_unidades == 1:
        return f'1 unidad por {monto} UF'

    return f'{cantidad_unidades} unidades por {monto} UF cada una'


def formato_porcentaje(valor: float) -> str:
    """Porcentaje en formato chileno (0,0085 -> '0,85 %')."""

    return f'{convertir_numero_a_formato_chileno(valor * 100)} %'


class ArmarEstudioUnidadesUseCase:
    """Arma los datos del estudio comercial del seguro de unidades.

    La fuente es la alícuota importada de la oportunidad: solo las unidades no
    descartadas, agrupadas por su monto asegurado (el personalizado si existe,
    si no el sugerido). Por cada grupo se calculan la prima anual y las cuotas
    de cada compañía y opción de cobertura, en UF y en pesos, además del
    prorrateo por propietario (valor de la unidad). También se calcula la
    valorización del metro cuadrado y los totales por compañía.

    Este caso de uso no genera el documento: entrega el resultado calculado
    para que la capa de presentación lo renderice en su plantilla.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        repositorio_prospectos,
        repositorio_company_seguros: RepositorioCompanySeguros,
        repositorio_cotizaciones: RepositorioCotizaciones,
        repositorio_procesos_comerciales: RepositorioProcesosComerciales,
        repositorio_solicitudes_cotizacion: RepositorioSolicitudesCotizacion,
        repositorio_unidades: RepositorioUnidadesAlicuotas,
        calcular_desglose_reconstruccion: CalcularDesgloseReconstruccionUnidadesUseCase,
    ) -> None:
        self.authorization_service = authorization_service
        self.repositorio_prospectos = repositorio_prospectos
        self.repositorio_company_seguros = repositorio_company_seguros
        self.repositorio_cotizaciones = repositorio_cotizaciones
        self.repositorio_procesos_comerciales = repositorio_procesos_comerciales
        self.repositorio_solicitudes_cotizacion = repositorio_solicitudes_cotizacion
        self.repositorio_unidades = repositorio_unidades
        self.calcular_desglose_reconstruccion = calcular_desglose_reconstruccion
        self.doc = DocxTemplate('app/infraestructura/templates/Plantilla Estudio Unidades.docx')

    def ejecutar(
        self,
        id_proceso_comercial: int,
        ids_cotizacion: list[int],
        cantidad_cuotas: int,
        valor_uf: float,
        usuario: Usuario,
        tipo_seguro: str = 'colectiva',
    ) -> EstudioUnidadesResult:

        if len(ids_cotizacion) == 0:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades sin cotizaciones')

        if cantidad_cuotas <= 0:
            raise ConflictoEnAccionException('La cantidad de cuotas debe ser mayor a cero')

        if valor_uf <= 0:
            raise ConflictoEnAccionException('El valor de la UF debe ser mayor a cero')

        if tipo_seguro not in ('colectiva', 'individual'):
            raise ConflictoEnAccionException('El tipo de seguro debe ser colectiva o individual')

        proceso = self.repositorio_procesos_comerciales.buscar(id_proceso_comercial)

        if not proceso:
            raise RecursoNoEncontradoException('Oportunidad no encontrada')

        if proceso.cerrado:
            raise ConflictoEnAccionException('No se puede armar un estudio de una oportunidad cerrada')

        if proceso.producto.codigo != 'unidades':
            raise ConflictoEnAccionException('El estudio de unidades solo aplica a la línea de unidades')

        prospecto = self.repositorio_prospectos.buscar_prospecto_condominio(proceso.id_prospecto)

        if not prospecto or prospecto.id is None:
            raise RecursoNoEncontradoException('Prospecto no encontrado')

        if not self.authorization_service.usuario_puede_crear_estudio_comercial(usuario.rut, prospecto.id):
            raise UsuarioNoAutorizadoException

        if prospecto.year_construccion is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta el año de construcción del condominio')

        if prospecto.metros_cuadrados is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, faltan los metros cuadrados')

        if prospecto.uf_por_metro_cuadrado is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta el valor de la UF / m²')

        unidades = self.repositorio_unidades.listar_por_oportunidad(id_proceso_comercial)

        if not unidades:
            raise ConflictoEnAccionException('La oportunidad no tiene alícuota importada')

        desglose_reconstruccion, total_asegurado = self.calcular_desglose_reconstruccion.ejecutar(
            proceso.id_prospecto, unidades
        )

        if desglose_reconstruccion is None:
            raise ConflictoEnAccionException(
                'El desglose de reconstrucción de las unidades no se puede calcular, complete los datos de reconstrucción del prospecto'
            )

        if total_asegurado is None or total_asegurado <= 0:
            raise ConflictoEnAccionException(
                'El monto asegurado total de las unidades activas debe ser mayor a cero'
            )

        id_solicitud = self.__id_solicitud_unidades(id_proceso_comercial)
        cotizaciones = self.__buscar_cotizaciones(ids_cotizacion, id_solicitud)

        return self.__armar_resultado(
            prospecto=prospecto,
            desglose_reconstruccion=desglose_reconstruccion,
            total_asegurado=total_asegurado,
            cotizaciones=cotizaciones,
            cantidad_cuotas=cantidad_cuotas,
            valor_uf=valor_uf,
            tipo_seguro=tipo_seguro,
        )

    def __id_solicitud_unidades(self, id_proceso_comercial: int) -> int:
        """La solicitud de la línea de unidades de la oportunidad, para validar
        que cada cotización del estudio le pertenezca."""

        for solicitud in self.repositorio_solicitudes_cotizacion.obtener_solicitudes(id_proceso_comercial):
            if solicitud.tipo == 'unidades' and solicitud.id is not None:
                return solicitud.id

        raise ConflictoEnAccionException('La oportunidad no tiene una solicitud de la línea de unidades')

    def __buscar_cotizaciones(self, ids_cotizacion: list[int], id_solicitud: int) -> list[Cotizacion]:
        """Carga las cotizaciones del body validando que cada una pertenezca a la
        solicitud de unidades (evita filtrar cotizaciones ajenas al estudio)."""

        cotizaciones: list[Cotizacion] = []

        for id_cotizacion in ids_cotizacion:
            cotizacion = self.repositorio_cotizaciones.obtener_por_id(id_cotizacion)

            if cotizacion is None:
                raise RecursoNoEncontradoException(f'Cotización {id_cotizacion} no encontrada')

            if not self.repositorio_cotizaciones.cotizacion_pertenece_a_solicitud(cotizacion, id_solicitud):
                raise ConflictoEnAccionException(
                    f'La cotización {id_cotizacion} no pertenece a la solicitud de unidades de la oportunidad'
                )

            cotizaciones.append(cotizacion)

        return cotizaciones

    def __armar_resultado(
        self,
        prospecto,
        desglose_reconstruccion: list[DesgloseReconstruccionUnidad],
        total_asegurado: float,
        cotizaciones: list[Cotizacion],
        cantidad_cuotas: int,
        valor_uf: float,
        tipo_seguro: str,
    ) -> EstudioUnidadesResult:

        valor_reconstruccion = ServicioCalculoReconstruccion.calcular_valor_reconstruccion(
            prospecto.uf_por_metro_cuadrado, prospecto.metros_cuadrados
        )

        valorizacion = ValorizacionUnidades(
            uf_por_metro_cuadrado=prospecto.uf_por_metro_cuadrado,
            metros_cuadrados=prospecto.metros_cuadrados,
            valor_reconstruccion=valor_reconstruccion,
            monto_asegurado_total_uf=total_asegurado,
            monto_asegurado_total_pesos=total_asegurado * valor_uf,
            monto_asegurado_sugerido_total=CalculadoraDesgloseReconstruccion.total_monto_asegurado_sugerido(
                desglose_reconstruccion
            ),
        )

        resultado = EstudioUnidadesResult(
            id_prospecto=prospecto.id,
            nombre_condominio=prospecto.nombre_riesgo.upper() if prospecto.nombre_riesgo else '',
            direccion=prospecto.direccion,
            comuna=prospecto.comuna,
            year_construccion=prospecto.year_construccion,
            numero_pisos=prospecto.numero_pisos,
            metros_cuadrados=prospecto.metros_cuadrados,
            cantidad_unidades=prospecto.cantidad_departamentos,
            valorizacion=valorizacion,
        )
        resultado.cantidad_subterraneos = prospecto.cantidad_subterraneos

        activos = [item for item in desglose_reconstruccion if not item.descartada]
        resultado.cantidad_unidades_descartadas = len(desglose_reconstruccion) - len(activos)

        resultado.grupos = self.__armar_grupos(
            activos, total_asegurado, cotizaciones, cantidad_cuotas, valor_uf, tipo_seguro
        )
        resultado.totales = self.__armar_totales(resultado.grupos)

        return resultado

    def __armar_grupos(
        self,
        activos: list[DesgloseReconstruccionUnidad],
        total_asegurado: float,
        cotizaciones: list[Cotizacion],
        cantidad_cuotas: int,
        valor_uf: float,
        tipo_seguro: str,
    ) -> list[GrupoUnidades]:
        """Agrupa las unidades activas por monto asegurado (mayor a menor) y
        calcula la prima de cada compañía por grupo."""

        por_monto: dict[float, list[DesgloseReconstruccionUnidad]] = {}

        for item in activos:
            monto = round(item.monto_asegurado, 2)
            por_monto.setdefault(monto, []).append(item)

        factores_por_company = self.__factores_por_company(cotizaciones)
        primas_minimas = self.__primas_minimas(tipo_seguro, cotizaciones)

        grupos: list[GrupoUnidades] = []

        for monto in sorted(por_monto, reverse=True):
            items = por_monto[monto]
            cantidad_unidades = len(items)
            monto_total_uf = round(sum(item.monto_asegurado for item in items), 2)

            grupo = GrupoUnidades(
                monto_asegurado=monto,
                cantidad_unidades=cantidad_unidades,
                monto_total_uf=monto_total_uf,
                monto_total_pesos=monto_total_uf * valor_uf,
                prorrateo_pago=(monto_total_uf / total_asegurado) if total_asegurado > 0 else 0.0,
            )

            for cotizacion in cotizaciones:
                for opcion in cotizacion.opciones:
                    grupo.primas.append(
                        self.__prima_company(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            monto_asegurado=monto_total_uf,
                            cantidad_unidades=cantidad_unidades,
                            cantidad_cuotas=cantidad_cuotas,
                            valor_uf=valor_uf,
                            factores_cuotas=factores_por_company[cotizacion.company.id],
                            prima_neta_minima=primas_minimas.get(cotizacion.company.id),
                        )
                    )

            grupos.append(grupo)

        return grupos

    def __armar_totales(self, grupos: list[GrupoUnidades]) -> list[TotalCompany]:
        """Suma la prima de cada compañía sobre todos los grupos de unidades."""

        acumulado: dict[tuple[int, str], dict[str, object]] = {}

        for grupo in grupos:
            for prima in grupo.primas:
                clave = (prima.id_company, prima.tipo_cobertura)

                if clave not in acumulado:
                    acumulado[clave] = {
                        'id_company': prima.id_company,
                        'nombre_company': prima.nombre_company,
                        'tipo_cobertura': prima.tipo_cobertura,
                        'etiqueta_cobertura': prima.etiqueta_cobertura,
                        'prima_anual_uf': 0.0,
                        'cuota_uf': 0.0,
                        'cuota_pesos': 0.0,
                    }

                total = acumulado[clave]
                total['prima_anual_uf'] += prima.prima_anual_uf
                total['cuota_uf'] += prima.cuota_uf
                total['cuota_pesos'] += prima.cuota_pesos

        totales = [
            TotalCompany(
                id_company=datos['id_company'],
                nombre_company=datos['nombre_company'],
                tipo_cobertura=datos['tipo_cobertura'],
                etiqueta_cobertura=datos['etiqueta_cobertura'],
                prima_anual_uf=round(datos['prima_anual_uf'], 2),
                cuota_uf=round(datos['cuota_uf'], 2),
                cuota_pesos=round(datos['cuota_pesos'], 0),
            )
            for datos in acumulado.values()
        ]

        return sorted(
            totales,
            key=lambda total: (
                ORDEN_COBERTURA_ESTUDIO.get(total.tipo_cobertura, 99),
                total.nombre_company,
            ),
        )

    def __prima_company(
        self,
        cotizacion: Cotizacion,
        opcion: OpcionCobertura,
        monto_asegurado: float,
        cantidad_unidades: int,
        cantidad_cuotas: int,
        valor_uf: float,
        factores_cuotas: list[FactorCuotasCompany],
        prima_neta_minima: float | None = None,
    ) -> PrimaCompany:
        """Prima y cuotas de un grupo de unidades para una opción de cobertura.

        El monto del grupo es el monto asegurado de una unidad por la cantidad
        de unidades; con la prima bruta del grupo se calcula su cuota, y el
        prorrateo por propietario es el mismo valor dividido por la cantidad de
        unidades del grupo.
        """

        totales = CalculadoraDesgloseUnidades.calcular_totales(
            cotizacion, opcion, monto_base=monto_asegurado
        )

        # Prima por unidad. Si el seguro es individual, la prima neta de cada
        # unidad no puede bajar de la minima: el excedente se suma a la prima
        # afecta y se recalculan IVA y prima bruta.
        if prima_neta_minima is None:
            prima_bruta_unidad = totales.prima_bruta / cantidad_unidades
            prima_anual_uf = totales.prima_bruta
        else:
            _, _, _, _, prima_bruta_unidad = CalculadoraDesgloseUnidades.aplicar_prima_neta_minima(
                totales.prima_afecta / cantidad_unidades,
                totales.prima_excenta / cantidad_unidades,
                prima_neta_minima,
            )
            prima_anual_uf = prima_bruta_unidad * cantidad_unidades

        cuota_uf = ServicioCalculoValorCuota.calcular_valor_cuota(
            prima_anual_uf, cantidad_cuotas, factores_cuotas
        )
        cuota_pesos = ServicioCalculoValorCuota.calcular_valor_cuota_pesos(cuota_uf, valor_uf)

        return PrimaCompany(
            id_company=cotizacion.company.id,
            nombre_company=cotizacion.company.nombre.upper(),
            tipo_cobertura=opcion.tipo_cobertura,
            etiqueta_cobertura=ETIQUETA_COBERTURA_ESTUDIO.get(opcion.tipo_cobertura, opcion.etiqueta),
            prima_anual_uf=prima_anual_uf,
            cuota_uf=cuota_uf,
            cuota_pesos=cuota_pesos,
            prima_anual_unidad_uf=prima_bruta_unidad,
            cuota_unidad_uf=cuota_uf / cantidad_unidades,
            cuota_unidad_pesos=cuota_pesos / cantidad_unidades,
        )

    def __factores_por_company(self, cotizaciones: list[Cotizacion]) -> dict[int, list[FactorCuotasCompany]]:
        """Factores de cuotas de cada compañía, consultados una sola vez por
        compañía."""

        factores: dict[int, list[FactorCuotasCompany]] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id

            if id_company not in factores:
                factores[id_company] = self.repositorio_company_seguros.obtener_factores_cuotas(id_company)

        return factores

    def __primas_minimas(
        self,
        tipo_seguro: str,
        cotizaciones: list[Cotizacion],
    ) -> dict[int, float | None]:
        """Prima neta mínima por compañía, solo cuando el seguro es individual.

        Con seguro colectivo no se aplica piso, así que el diccionario queda
        vacío y ninguna prima se ajusta. El mismo mínimo aplica por igual a las
        opciones de cobertura Incendio e Incendio + Sismo.
        """

        if tipo_seguro != 'individual':
            return {}

        minimas: dict[int, float | None] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id

            if id_company not in minimas:
                minimas[id_company] = self.repositorio_company_seguros.obtener_prima_neta_minima_unidades(id_company)

        return minimas

    def generar_documento(
        self,
        resultado: EstudioUnidadesResult,
        valor_uf: float,
    ) -> str:
        """Renderiza la plantilla del estudio de unidades y guarda el .docx."""

        self.doc.render(self.__contexto_plantilla(resultado))

        nombre_estudio = f'estudio_unidades_id_{resultado.id_prospecto}'
        carpeta_estudio = Path(f'documentos/estudios/{nombre_estudio}')
        carpeta_estudio.mkdir(parents=True, exist_ok=True)

        ruta_docx = carpeta_estudio / f'{nombre_estudio}.docx'
        self.doc.save(ruta_docx)

        return str(ruta_docx)

    @staticmethod
    def __contexto_plantilla(resultado: EstudioUnidadesResult) -> dict[str, object]:
        """Contexto de la plantilla con los números en formato chileno."""

        mes_anio = f'{MESES[datetime.now(tz=timezone.utc).month - 1]} de {datetime.now(tz=timezone.utc).year}'
        valorizacion = resultado.valorizacion

        grupos: list[dict[str, object]] = []

        for grupo in resultado.grupos:
            grupos.append({
                'titulo_grupo': titulo_grupo_unidades(grupo.cantidad_unidades, grupo.monto_asegurado),
                'monto_asegurado': convertir_numero_a_formato_chileno(grupo.monto_asegurado),
                'cantidad_unidades': str(grupo.cantidad_unidades),
                'monto_total_uf': convertir_numero_a_formato_chileno(grupo.monto_total_uf),
                'monto_total_pesos': convertir_numero_a_formato_chileno(grupo.monto_total_pesos, decimales=0),
                'prorrateo': formato_porcentaje(grupo.prorrateo_pago),
                'primas': [
                    {
                        'nombre_company': prima.nombre_company,
                        'etiqueta_cobertura': prima.etiqueta_cobertura,
                        'prima_anual_unidad_uf': convertir_numero_a_formato_chileno(prima.prima_anual_unidad_uf),
                        'cuota_unidad_uf': convertir_numero_a_formato_chileno(prima.cuota_unidad_uf),
                        'cuota_unidad_pesos': convertir_numero_a_formato_chileno(prima.cuota_unidad_pesos, decimales=0),
                    }
                    for prima in grupo.primas
                ],
            })

        totales = [
            {
                'nombre_company': total.nombre_company,
                'etiqueta_cobertura': total.etiqueta_cobertura,
                'prima_anual_uf': convertir_numero_a_formato_chileno(total.prima_anual_uf),
                'cuota_uf': convertir_numero_a_formato_chileno(total.cuota_uf),
                'cuota_pesos': convertir_numero_a_formato_chileno(total.cuota_pesos, decimales=0),
            }
            for total in resultado.totales
        ]

        return {
            'mes_anio': mes_anio,
            'nombre_condominio': resultado.nombre_condominio,
            'direccion': resultado.direccion,
            'comuna': resultado.comuna,
            'year_construccion': str(resultado.year_construccion),
            'numero_pisos': str(resultado.numero_pisos),
            'cantidad_unidades': str(resultado.cantidad_unidades),
            'metros_cuadrados': convertir_numero_a_formato_chileno(resultado.metros_cuadrados),
            'cantidad_subterraneos': (
                str(resultado.cantidad_subterraneos)
                if resultado.cantidad_subterraneos is not None
                else '—'
            ),
            'uf_por_metro_cuadrado': convertir_numero_a_formato_chileno(valorizacion.uf_por_metro_cuadrado),
            'valor_reconstruccion': convertir_numero_a_formato_chileno(valorizacion.valor_reconstruccion),
            'monto_asegurado_total_uf': convertir_numero_a_formato_chileno(valorizacion.monto_asegurado_total_uf),
            'monto_asegurado_total_pesos': convertir_numero_a_formato_chileno(
                valorizacion.monto_asegurado_total_pesos, decimales=0
            ),
            'cantidad_unidades_activas': str(sum(grupo.cantidad_unidades for grupo in resultado.grupos)),
            'grupos': grupos,
            'totales': totales,
            'page_break': RichText('\f'),
        }
