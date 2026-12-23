from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.aplicacion.proceso_comercial.use_cases.calcular_desglose_reconstruccion_unidades import CalcularDesgloseReconstruccionUnidadesUseCase
from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.repositorio_cotizaciones import RepositorioCotizaciones
from app.dominio.cotizacion.servicio_calculo_valor_cuota import ServicioCalculoValorCuota
from app.dominio.estudio_comercial.desglose_unidades.calculadora_desglose_unidades import CalculadoraDesgloseUnidades
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.factor_cuotas_company.factor_cuotas_company import FactorCuotasCompany
from app.dominio.proceso_comercial.proceso_comercial import ProcesoComercial
from app.dominio.proceso_comercial.repositorio_procesos_comerciales import RepositorioProcesosComerciales
from app.dominio.solicitud_cotizacion.repositorio_solicitudes_cotizacion import RepositorioSolicitudesCotizacion
from app.dominio.unidades.repositorio_unidades_alicuotas import RepositorioUnidadesAlicuotas
from app.dominio.solicitud_cotizacion.solicitud_cotizacion import SolicitudCotizacion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.desglose_reconstruccion_unidad import DesgloseReconstruccionUnidad
from app.infraestructura.estudio_comercial_condominio.generador_excel_desglose_unidades import (
    DetalleDesglose,
    EscenarioMonto,
    GeneradorExcelDesgloseUnidades,
)
from app.infraestructura.lib.convertir_numero_a_formato_chileno import convertir_numero_a_formato_chileno

ETIQUETA_MONTO_SUGERIDO = 'Monto sugerido'
ETIQUETA_MONTO_PERSONALIZADO = 'Monto personalizado'


class GenerarDesgloseUnidadesUseCase:
    """Genera el Excel con el desglose por unidad de las cotizaciones de una solicitud de tipo 'unidades'.

    El cálculo de primas se hace una única vez por cotización y por monto
    configurado, sobre el monto asegurado total de ese escenario; cada prima se
    reparte luego por el `prorrateo_pago` de cada unidad. Para el monto sugerido
    y los montos de ejemplo el reparto sigue el prorrateo del monto sugerido; para
    el monto personalizado usa el monto efectivo por unidad (personalizado o, si no
    existe, sugerido). El Excel lista las unidades no descartadas, con una hoja por
    monto configurado.

    Si el seguro es `individual`, la prima neta de cada unidad no puede bajar de
    la prima neta mínima configurada para su compañía: al aplicarse, el
    excedente se suma a la prima afecta y se recalculan IVA y prima bruta.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        repositorio_solicitudes: RepositorioSolicitudesCotizacion,
        repositorio_unidades: RepositorioUnidadesAlicuotas,
        repositorio_cotizaciones: RepositorioCotizaciones,
        repositorio_procesos_comerciales: RepositorioProcesosComerciales,
        calcular_desglose_reconstruccion: CalcularDesgloseReconstruccionUnidadesUseCase,
        repositorio_company_seguros: RepositorioCompanySeguros,
        generador_excel: GeneradorExcelDesgloseUnidades | None = None,
    ) -> None:
        self.authorization_service = authorization_service
        self.repositorio_solicitudes = repositorio_solicitudes
        self.repositorio_unidades = repositorio_unidades
        self.repositorio_cotizaciones = repositorio_cotizaciones
        self.repositorio_procesos_comerciales = repositorio_procesos_comerciales
        self.calcular_desglose_reconstruccion = calcular_desglose_reconstruccion
        self.repositorio_company_seguros = repositorio_company_seguros
        self.generador_excel = generador_excel or GeneradorExcelDesgloseUnidades()

    def ejecutar(
        self,
        id_solicitud: int,
        ids_cotizacion: list[int],
        cantidad_cuotas: int,
        valor_uf: float,
        tipo_seguro: str = 'colectiva',
        usar_monto_sugerido: bool = True,
        usar_monto_personalizado: bool = False,
        montos_ejemplo: list[float] | None = None,
        rut_usuario: str | None = None,
    ) -> str:
        montos_ejemplo = montos_ejemplo or []

        if not ids_cotizacion:
            raise ConflictoEnAccionException('No se puede generar el desglose por unidad sin cotizaciones')

        if cantidad_cuotas <= 0:
            raise ConflictoEnAccionException('La cantidad de cuotas debe ser mayor a cero')

        if valor_uf <= 0:
            raise ConflictoEnAccionException('El valor de la UF debe ser mayor a cero')

        if tipo_seguro not in ('colectiva', 'individual'):
            raise ConflictoEnAccionException('El tipo de seguro debe ser colectiva o individual')

        solicitud = self.repositorio_solicitudes.buscar(id_solicitud)

        if not solicitud or not solicitud.id:
            raise RecursoNoEncontradoException('Solicitud no encontrada')

        if rut_usuario is not None and not self.authorization_service.usuario_puede_ver_solicitud_cotizacion(
            rut_usuario, solicitud.id
        ):
            raise UsuarioNoAutorizadoException

        if solicitud.tipo != 'unidades':
            raise ConflictoEnAccionException('El desglose por unidad solo aplica a solicitudes de la línea unidades')

        if solicitud.monto_asegurado is None:
            raise ConflictoEnAccionException('La solicitud no tiene monto asegurado registrado')

        proceso = self.repositorio_procesos_comerciales.buscar_por_solicitud_cotizacion(id_solicitud)

        if proceso is None or proceso.id is None:
            raise RecursoNoEncontradoException('Oportunidad de la solicitud no encontrada')

        unidades = sorted(
            self.repositorio_unidades.listar_por_oportunidad(proceso.id),
            key=lambda u: u.fila_origen,
        )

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

        total_sugerido = CalculadoraDesgloseReconstruccion.total_monto_asegurado_sugerido(desglose_reconstruccion)

        if total_sugerido <= 0:
            raise ConflictoEnAccionException(
                'El monto asegurado sugerido total de las unidades activas debe ser mayor a cero'
            )

        montos_ejemplo_validos = self.__montos_ejemplo_validos(montos_ejemplo)

        if not usar_monto_sugerido and not usar_monto_personalizado and not montos_ejemplo_validos:
            raise ConflictoEnAccionException(
                'Debe configurar al menos un monto (sugerido, personalizado o de ejemplo) para generar el desglose'
            )

        cotizaciones = self.__buscar_cotizaciones(ids_cotizacion, id_solicitud)

        primas_minimas = self.__primas_minimas(tipo_seguro, cotizaciones)

        escenarios = self.__escenarios(
            desglose_reconstruccion=desglose_reconstruccion,
            total_sugerido=total_sugerido,
            usar_monto_sugerido=usar_monto_sugerido,
            usar_monto_personalizado=usar_monto_personalizado,
            total_personalizado=total_asegurado,
            montos_ejemplo=montos_ejemplo_validos,
            cotizaciones=cotizaciones,
            cantidad_cuotas=cantidad_cuotas,
            valor_uf=valor_uf,
            primas_minimas=primas_minimas,
        )

        encabezado = self.__encabezado(solicitud, proceso, desglose_reconstruccion, total_asegurado, cantidad_cuotas, valor_uf)

        return self.generador_excel.generar(id_solicitud, desglose_reconstruccion, escenarios, encabezado)

    def __montos_ejemplo_validos(self, montos_ejemplo: list[float]) -> list[float]:
        """Montos de ejemplo válidos (> 0), conservando el orden recibido."""

        return [float(monto) for monto in montos_ejemplo if monto is not None and monto > 0]

    def __primas_minimas(
        self,
        tipo_seguro: str,
        cotizaciones: list[Cotizacion],
    ) -> dict[int, float | None]:
        """Prima neta mínima por compañía, solo cuando el seguro es individual.

        Con seguro colectivo no se aplica piso, así que el diccionario queda
        vacío y la calculadora no ajusta ninguna prima.
        """

        if tipo_seguro != 'individual':
            return {}

        minimas: dict[int, float | None] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id

            if id_company not in minimas:
                minimas[id_company] = self.repositorio_company_seguros.obtener_prima_neta_minima_unidades(id_company)

        return minimas

    def __escenarios(
        self,
        desglose_reconstruccion: list[DesgloseReconstruccionUnidad],
        total_sugerido: float,
        usar_monto_sugerido: bool,
        usar_monto_personalizado: bool,
        total_personalizado: float,
        montos_ejemplo: list[float],
        cotizaciones: list[Cotizacion],
        cantidad_cuotas: int,
        valor_uf: float,
        primas_minimas: dict[int, float | None],
    ) -> list[EscenarioMonto]:
        factores_por_company = self.__factores_por_company(cotizaciones)

        escenarios: list[EscenarioMonto] = []

        def agregar_escenario(etiqueta: str, total_monto: float, unidades_escenario: list[DesgloseReconstruccionUnidad]) -> None:
            detalles: list[DetalleDesglose] = []

            for cotizacion in cotizaciones:
                factores_cuotas = factores_por_company[cotizacion.company.id]
                prima_neta_minima = primas_minimas.get(cotizacion.company.id)

                for opcion in cotizacion.opciones:
                    detalles.append(
                        self.__detalle(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            unidades_escenario=unidades_escenario,
                            cantidad_cuotas=cantidad_cuotas,
                            valor_uf=valor_uf,
                            factores_cuotas=factores_cuotas,
                            prima_neta_minima=prima_neta_minima,
                        )
                    )

            escenarios.append(
                EscenarioMonto(etiqueta=etiqueta, total_monto=total_monto, detalles=detalles)
            )

        if usar_monto_sugerido:
            agregar_escenario(
                ETIQUETA_MONTO_SUGERIDO,
                total_sugerido,
                self.__unidades_escenario(desglose_reconstruccion, total_sugerido, total_sugerido),
            )

        if usar_monto_personalizado:
            agregar_escenario(
                ETIQUETA_MONTO_PERSONALIZADO,
                total_personalizado,
                self.__unidades_escenario_personalizado(desglose_reconstruccion),
            )

        for monto in montos_ejemplo:
            etiqueta = f'Monto {convertir_numero_a_formato_chileno(monto, decimales=0)} UF'
            agregar_escenario(
                etiqueta,
                float(monto),
                self.__unidades_escenario(desglose_reconstruccion, float(monto), total_sugerido),
            )

        return escenarios

    def __detalle(
        self,
        cotizacion: Cotizacion,
        opcion,
        unidades_escenario: list[DesgloseReconstruccionUnidad],
        cantidad_cuotas: int,
        valor_uf: float,
        factores_cuotas: list[FactorCuotasCompany],
        prima_neta_minima: float | None,
    ) -> DetalleDesglose:
        # Totales de referencia: la prima tal como viene cotizada, sobre el
        # monto asegurado de la propia cotización (comparación del Excel).
        totales = CalculadoraDesgloseUnidades.calcular_totales(cotizacion, opcion)

        desglose = CalculadoraDesgloseUnidades.calcular_desglose_unidades(
            cotizacion,
            opcion,
            unidades_escenario,
            cantidad_cuotas,
            factores_cuotas,
            valor_uf,
            prima_neta_minima,
        )
        # El desglose por unidad solo incluye las unidades no descartadas
        desglose = [unidad for unidad in desglose if not unidad.descartada]

        # Cuota de la opción completa, como fila de referencia del Excel
        cuota_referencia_uf = ServicioCalculoValorCuota.calcular_valor_cuota(
            totales.prima_bruta, cantidad_cuotas, factores_cuotas
        )
        cuota_referencia_pesos = ServicioCalculoValorCuota.calcular_valor_cuota_pesos(
            cuota_referencia_uf, valor_uf
        )

        return DetalleDesglose(
            cotizacion=cotizacion,
            opcion=opcion,
            totales=totales,
            desglose=desglose,
            cuota_referencia_uf=cuota_referencia_uf,
            cuota_referencia_pesos=cuota_referencia_pesos,
        )

    def __unidades_escenario(
        self,
        desglose_reconstruccion: list[DesgloseReconstruccionUnidad],
        total_monto: float,
        total_sugerido: float,
    ) -> list[DesgloseReconstruccionUnidad]:
        """Unidades con el monto del escenario repartido por el prorrateo sugerido.

        El `prorrateo_pago` de cada unidad es su porción del monto sugerido sobre
        el sugerido total; el monto asegurado del escenario se reparte con ese
        mismo prorrateo. Las unidades descartadas quedan en 0.
        """

        items: list[DesgloseReconstruccionUnidad] = []

        for item in desglose_reconstruccion:
            sugerido = item.monto_asegurado_sugerido or 0.0

            if item.descartada or total_sugerido <= 0:
                prorrateo_pago = 0.0
                monto_asegurado = 0.0
            else:
                prorrateo_pago = sugerido / total_sugerido
                monto_asegurado = total_monto * prorrateo_pago

            items.append(
                DesgloseReconstruccionUnidad(
                    id_unidad=item.id_unidad,
                    identificador_unidad=item.identificador_unidad,
                    prorrateo=item.prorrateo,
                    fila_origen=item.fila_origen,
                    monto_reconstruccion=item.monto_reconstruccion,
                    monto_asegurado_sugerido=item.monto_asegurado_sugerido,
                    prorrateo_pago=prorrateo_pago,
                    descartada=item.descartada,
                    monto_asegurado=monto_asegurado,
                    monto_asegurado_personalizado=None,
                )
            )

        return items

    def __unidades_escenario_personalizado(
        self,
        desglose_reconstruccion: list[DesgloseReconstruccionUnidad],
    ) -> list[DesgloseReconstruccionUnidad]:
        """Unidades con el monto efectivo por unidad (personalizado o sugerido).

        Usa el monto asegurado efectivo de cada unidad: el personalizado si existe,
        y en caso contrario el sugerido. El `prorrateo_pago` es el ya calculado por
        la reconstrucción sobre ese monto efectivo. Las unidades descartadas quedan en 0.
        """

        items: list[DesgloseReconstruccionUnidad] = []

        for item in desglose_reconstruccion:
            if item.descartada:
                prorrateo_pago = 0.0
                monto_asegurado = 0.0
            else:
                prorrateo_pago = item.prorrateo_pago
                monto_asegurado = item.monto_asegurado

            items.append(
                DesgloseReconstruccionUnidad(
                    id_unidad=item.id_unidad,
                    identificador_unidad=item.identificador_unidad,
                    prorrateo=item.prorrateo,
                    fila_origen=item.fila_origen,
                    monto_reconstruccion=item.monto_reconstruccion,
                    monto_asegurado_sugerido=item.monto_asegurado_sugerido,
                    prorrateo_pago=prorrateo_pago,
                    descartada=item.descartada,
                    monto_asegurado=monto_asegurado,
                    monto_asegurado_personalizado=item.monto_asegurado_personalizado,
                )
            )

        return items

    def __buscar_cotizaciones(self, ids_cotizacion: list[int], id_solicitud: int) -> list[Cotizacion]:
        cotizaciones: list[Cotizacion] = []

        for id_cotizacion in ids_cotizacion:
            cotizacion = self.repositorio_cotizaciones.obtener_por_id(id_cotizacion)

            if cotizacion is None:
                raise RecursoNoEncontradoException(f'Cotización {id_cotizacion} no encontrada')

            if not self.repositorio_cotizaciones.cotizacion_pertenece_a_solicitud(cotizacion, id_solicitud):
                raise ConflictoEnAccionException(
                    f'La cotización {id_cotizacion} no pertenece a la solicitud {id_solicitud}'
                )

            cotizaciones.append(cotizacion)

        return cotizaciones

    def __factores_por_company(self, cotizaciones: list[Cotizacion]) -> dict[int, list[FactorCuotasCompany]]:
        """Factores de cuotas de cada compañía, consultados una sola vez por compañía."""

        factores: dict[int, list[FactorCuotasCompany]] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id

            if id_company not in factores:
                factores[id_company] = self.repositorio_company_seguros.obtener_factores_cuotas(id_company)

        return factores

    def __encabezado(
        self,
        solicitud: SolicitudCotizacion,
        proceso: ProcesoComercial,
        desglose_reconstruccion: list[DesgloseReconstruccionUnidad],
        total_asegurado: float,
        cantidad_cuotas: int,
        valor_uf: float,
    ) -> dict:
        activas = [item for item in desglose_reconstruccion if not item.descartada]

        return {
            'cliente': proceso.nombre_cliente,
            'id_solicitud': solicitud.id,
            'fecha': solicitud.fecha,
            'cantidad_unidades': len(activas),
            'monto_asegurado_total': total_asegurado,
            'monto_asegurado_sugerido_total': CalculadoraDesgloseReconstruccion.total_monto_asegurado_sugerido(desglose_reconstruccion),
            'cantidad_cuotas': cantidad_cuotas,
            'valor_uf': valor_uf,
        }
