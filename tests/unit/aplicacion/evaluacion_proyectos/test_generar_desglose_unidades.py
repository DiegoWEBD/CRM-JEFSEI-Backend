from unittest.mock import MagicMock

import pytest

from app.aplicacion.evaluacion_proyectos.use_cases.generar_desglose_unidades import GenerarDesgloseUnidadesUseCase
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.factor_cuotas_company.factor_cuotas_company import FactorCuotasCompany
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion
from app.dominio.unidades.unidad_alicuota import UnidadAlicuota

CANTIDAD_CUOTAS = 11
VALOR_UF = 38000.0


def _solicitud(id=10, tipo='unidades', monto_asegurado=41500.0):
    solicitud = MagicMock()
    solicitud.id = id
    solicitud.tipo = tipo
    solicitud.monto_asegurado = monto_asegurado
    return solicitud


def _cotizacion(id=7):
    cotizacion = MagicMock()
    cotizacion.id = id
    cotizacion.monto_total_asegurado = 41500.0

    opcion = MagicMock()
    opcion.tipo_cobertura = 'incendio_sismo'
    opcion.tasa_afecta = 0.6
    opcion.tasa_excenta = 1.92
    opcion.tasa_politica = 0.0
    opcion.asistencia_afecta = 0.0
    opcion.asistencia_excenta = 0.0

    cotizacion.opciones = [opcion]
    return cotizacion


def _unidades():
    return [
        UnidadAlicuota(identificador_unidad='Depto 1', prorrateo=0.030456521, fila_origen=2),
        UnidadAlicuota(identificador_unidad='Depto 2', prorrateo=0.069543479, fila_origen=3),
    ]


def _desglose_reconstruccion():
    # Depto 1: 144,97 → sugerido 200 (prorrateo_pago 1/3)
    # Depto 2: 331,03 → sugerido 400 (prorrateo_pago 2/3)
    return CalculadoraDesgloseReconstruccion.calcular(4760.0, _unidades())


AUSENTE = object()


def _use_case(
    solicitud=AUSENTE,
    unidades=None,
    cotizacion=AUSENTE,
    proceso=AUSENTE,
    pertenece=True,
    desglose=AUSENTE,
    total_sugerido=600.0,
):
    authorization_service = MagicMock()
    authorization_service.usuario_puede_ver_solicitud_cotizacion.return_value = True

    repositorio_solicitudes = MagicMock()
    repositorio_solicitudes.buscar.return_value = _solicitud() if solicitud is AUSENTE else solicitud

    repositorio_unidades = MagicMock()
    repositorio_unidades.listar_por_oportunidad.return_value = unidades if unidades is not None else _unidades()

    repositorio_cotizaciones = MagicMock()
    repositorio_cotizaciones.obtener_por_id.return_value = _cotizacion() if cotizacion is AUSENTE else cotizacion
    repositorio_cotizaciones.cotizacion_pertenece_a_solicitud.return_value = pertenece

    repositorio_procesos_comerciales = MagicMock()
    proceso_oportunidad = MagicMock(id=42, id_prospecto=5)
    repositorio_procesos_comerciales.buscar_por_solicitud_cotizacion.return_value = (
        proceso_oportunidad if proceso is AUSENTE else proceso
    )

    calcular_desglose_reconstruccion = MagicMock()
    calcular_desglose_reconstruccion.ejecutar.return_value = (
        (_desglose_reconstruccion() if desglose is AUSENTE else desglose),
        total_sugerido,
    )

    repositorio_company_seguros = MagicMock()
    repositorio_company_seguros.obtener_factores_cuotas.return_value = [
        FactorCuotasCompany(numero_cuotas=CANTIDAD_CUOTAS, factor=2.0),
    ]

    generador_excel = MagicMock()
    generador_excel.generar.return_value = 'documentos/estudios/desglose/desglose.xlsx'

    use_case = GenerarDesgloseUnidadesUseCase(
        authorization_service=authorization_service,
        repositorio_solicitudes=repositorio_solicitudes,
        repositorio_unidades=repositorio_unidades,
        repositorio_cotizaciones=repositorio_cotizaciones,
        repositorio_procesos_comerciales=repositorio_procesos_comerciales,
        calcular_desglose_reconstruccion=calcular_desglose_reconstruccion,
        repositorio_company_seguros=repositorio_company_seguros,
        generador_excel=generador_excel,
    )

    return use_case, generador_excel


@pytest.mark.unit
class TestGenerarDesgloseUnidadesValidaciones:

    def test_sin_cotizaciones_es_conflicto(self):
        use_case, _ = _use_case()

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_solicitud_no_encontrada(self):
        use_case, _ = _use_case(solicitud=None)

        with pytest.raises(RecursoNoEncontradoException):
            use_case.ejecutar(id_solicitud=99, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_usuario_no_autorizado(self):
        use_case, _ = _use_case()
        use_case.authorization_service.usuario_puede_ver_solicitud_cotizacion.return_value = False

        with pytest.raises(UsuarioNoAutorizadoException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_solicitud_que_no_es_de_unidades_es_conflicto(self):
        use_case, _ = _use_case(solicitud=_solicitud(tipo='espacios_comunes'))

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_solicitud_sin_monto_asegurado_es_conflicto(self):
        use_case, _ = _use_case(solicitud=_solicitud(monto_asegurado=None))

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_solicitud_sin_unidades_es_conflicto(self):
        use_case, _ = _use_case(unidades=[])

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_desglose_no_calculable_es_conflicto(self):
        use_case, _ = _use_case(desglose=None, total_sugerido=None)

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_total_sugerido_cero_es_conflicto(self):
        use_case, _ = _use_case(total_sugerido=0.0)

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_cantidad_de_cuotas_invalida_es_conflicto(self):
        use_case, _ = _use_case()

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=0, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_valor_uf_invalido_es_conflicto(self):
        use_case, _ = _use_case()

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=0, rut_usuario='1-1')

    def test_solicitud_sin_oportunidad_es_recurso_no_encontrado(self):
        use_case, _ = _use_case(proceso=None)

        with pytest.raises(RecursoNoEncontradoException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_cotizacion_no_encontrada(self):
        use_case, _ = _use_case(cotizacion=None)

        with pytest.raises(RecursoNoEncontradoException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_cotizacion_de_otra_solicitud_es_conflicto(self):
        use_case, _ = _use_case(pertenece=False)

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

    def test_sin_rut_no_se_valida_autorizacion(self):
        use_case, _ = _use_case()

        use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario=None)

        use_case.authorization_service.usuario_puede_ver_solicitud_cotizacion.assert_not_called()


@pytest.mark.unit
class TestGenerarDesgloseUnidadesExcel:

    def test_calcula_las_primas_por_unidad_usando_la_tasa_y_prorrateo_de_pago(self):
        use_case, generador_excel = _use_case()

        ruta = use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

        assert ruta == 'documentos/estudios/desglose/desglose.xlsx'

        id_solicitud, unidades_base, escenarios, encabezado = generador_excel.generar.call_args.args
        assert id_solicitud == 10
        assert len(escenarios) == 1

        assert encabezado['id_solicitud'] == 10
        assert encabezado['cantidad_unidades'] == 2
        assert encabezado['monto_asegurado_sugerido_total'] == 600.0
        assert encabezado['cantidad_cuotas'] == CANTIDAD_CUOTAS
        assert encabezado['valor_uf'] == VALOR_UF

        # Hoja por monto configurado: por defecto solo «Monto sugerido»
        escenario = escenarios[0]
        assert escenario.etiqueta == 'Monto sugerido'
        assert escenario.total_monto == 600.0

        assert len(escenario.detalles) == 1
        detalle = escenario.detalles[0]
        assert detalle.cotizacion.id == 7

        # Fila de referencia: totales registrados de la cotización (41.500 UF, sin redondear)
        assert detalle.totales.monto_asegurado == 41500.0
        assert detalle.totales.prima_neta == pytest.approx(104.58)
        assert detalle.totales.prima_iva == pytest.approx(4.731)
        assert detalle.totales.prima_bruta == pytest.approx(109.311)

        # Cuota de referencia: prima bruta de la cotización x factor 2,0 de la compañía
        assert detalle.cuota_referencia_uf == pytest.approx(218.622)
        assert detalle.cuota_referencia_pesos == pytest.approx(8307636.0)

        desglose = detalle.desglose

        # El cálculo se hace por unidad con su monto asegurado y la tasa de la cotización.
        # Las asistencias se prorratean por prorrateo_pago (aquí 0).
        # Depto 1 (200 UF, 1/3): afecta 0,12 | excenta 0,384 | neta 0,504 | IVA 0,0228 | bruta 0,5268
        # Depto 2 (400 UF, 2/3): afecta 0,24 | excenta 0,768 | neta 1,008 | IVA 0,0456 | bruta 1,0536
        assert [u.identificador_unidad for u in desglose] == ['Depto 1', 'Depto 2']

        assert desglose[0].prorrateo_pago == pytest.approx(1 / 3)
        assert desglose[0].monto_asegurado == 200.0
        assert desglose[0].monto_reconstruccion == pytest.approx(144.97303996)
        assert desglose[0].monto_asegurado_sugerido == 200.0
        assert desglose[0].prima_afecta == pytest.approx(0.12)
        assert desglose[0].prima_excenta == pytest.approx(0.384)
        assert desglose[0].prima_neta == pytest.approx(0.504)
        assert desglose[0].prima_iva == pytest.approx(0.0228)
        assert desglose[0].prima_bruta == pytest.approx(0.5268)
        assert desglose[0].valor_cuota_uf == pytest.approx(1.0536)
        assert desglose[0].valor_cuota_pesos == pytest.approx(40036.8)

        assert desglose[1].prorrateo_pago == pytest.approx(2 / 3)
        assert desglose[1].monto_asegurado == 400.0
        assert desglose[1].prima_afecta == pytest.approx(0.24)
        assert desglose[1].prima_excenta == pytest.approx(0.768)
        assert desglose[1].prima_neta == pytest.approx(1.008)
        assert desglose[1].prima_iva == pytest.approx(0.0456)
        assert desglose[1].prima_bruta == pytest.approx(1.0536)
        assert desglose[1].valor_cuota_uf == pytest.approx(2.1072)
        assert desglose[1].valor_cuota_pesos == pytest.approx(80073.6)

    def test_las_asistencias_se_prorratean_por_unidad(self):
        cotizacion = _cotizacion()
        cotizacion.opciones[0].asistencia_afecta = 5.0
        cotizacion.opciones[0].asistencia_excenta = 3.0
        use_case, generador_excel = _use_case(cotizacion=cotizacion)

        use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

        _, _, escenarios, _ = generador_excel.generar.call_args.args
        desglose = escenarios[0].detalles[0].desglose

        # Tasas sobre el monto de cada unidad + asistencias prorrateadas (1/3 y 2/3).
        # Depto 1: afecta = 0,12 + 5*(1/3) = 1,7866..., exenta = 0,384 + 3*(1/3) = 1,384
        assert desglose[0].prima_afecta == pytest.approx(1.7866666666666664)
        assert desglose[0].prima_excenta == pytest.approx(1.384)
        assert desglose[1].prima_afecta == pytest.approx(3.573333333333333)
        assert desglose[1].prima_excenta == pytest.approx(2.768)

    def test_las_unidades_se_ordenan_por_fila_de_origen(self):
        unidades = [
            UnidadAlicuota(identificador_unidad='Depto 2', prorrateo=0.5, fila_origen=3),
            UnidadAlicuota(identificador_unidad='Depto 1', prorrateo=0.5, fila_origen=2),
        ]
        # El caso de uso pasa las unidades ordenadas al cálculo del desglose
        desglose = CalculadoraDesgloseReconstruccion.calcular(
            4760.0, sorted(unidades, key=lambda u: u.fila_origen)
        )
        use_case, generador_excel = _use_case(unidades=unidades, desglose=desglose)

        use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

        desglose_resultado = generador_excel.generar.call_args.args[2][0].detalles[0].desglose

        assert [u.identificador_unidad for u in desglose_resultado] == ['Depto 1', 'Depto 2']

    def test_las_unidades_descartadas_no_llegan_al_excel(self):
        desglose = CalculadoraDesgloseReconstruccion.calcular(4760.0, [
            UnidadAlicuota(identificador_unidad='Depto 1', prorrateo=0.030456521, fila_origen=2),
            UnidadAlicuota(identificador_unidad='Depto 2', prorrateo=0.069543479, fila_origen=3, descartada=True),
        ])
        use_case, generador_excel = _use_case(desglose=desglose, total_sugerido=200.0)

        use_case.ejecutar(id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1')

        _, _, escenarios, encabezado = generador_excel.generar.call_args.args
        desglose_resultado = escenarios[0].detalles[0].desglose

        assert [u.identificador_unidad for u in desglose_resultado] == ['Depto 1']
        assert encabezado['cantidad_unidades'] == 1
        assert 'cantidad_unidades_descartadas' not in encabezado

    def test_por_defecto_es_colectiva_y_no_aplica_prima_minima(self):
        use_case, generador_excel = _use_case()

        use_case.ejecutar(
            id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF, rut_usuario='1-1'
        )

        use_case.repositorio_company_seguros.obtener_prima_neta_minima_unidades.assert_not_called()

        _, _, escenarios, _ = generador_excel.generar.call_args.args
        assert escenarios[0].detalles[0].desglose[0].prima_neta == pytest.approx(0.504)

    def test_seguro_individual_aplica_la_prima_neta_minima(self):
        use_case, generador_excel = _use_case()
        use_case.repositorio_company_seguros.obtener_prima_neta_minima_unidades.return_value = 2.5

        use_case.ejecutar(
            id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF,
            rut_usuario='1-1', tipo_seguro='individual',
        )

        _, _, escenarios, _ = generador_excel.generar.call_args.args
        desglose = escenarios[0].detalles[0].desglose

        # Las netas (0,504 y 1,008) igualan el mínimo 2,5
        assert desglose[0].prima_neta == pytest.approx(2.5)
        assert desglose[1].prima_neta == pytest.approx(2.5)

    def test_los_montos_de_ejemplo_generan_una_hoja_por_monto(self):
        use_case, generador_excel = _use_case()

        use_case.ejecutar(
            id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF,
            rut_usuario='1-1', usar_monto_sugerido=True, montos_ejemplo=[400000.0],
        )

        _, _, escenarios, _ = generador_excel.generar.call_args.args

        assert [e.etiqueta for e in escenarios] == ['Monto sugerido', 'Monto 400.000 UF']
        assert [e.total_monto for e in escenarios] == [600.0, 400000.0]

        # El monto de ejemplo se reparte con el prorrateo del sugerido (1/3 y 2/3)
        desglose = escenarios[1].detalles[0].desglose
        assert desglose[0].monto_asegurado == pytest.approx(400000 / 3)
        assert desglose[1].monto_asegurado == pytest.approx(400000 * 2 / 3)
        assert desglose[0].prorrateo_pago == pytest.approx(1 / 3)

    def test_sin_montos_configurados_es_conflicto(self):
        use_case, _ = _use_case()

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(
                id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF,
                rut_usuario='1-1', usar_monto_sugerido=False, montos_ejemplo=[],
            )

    def test_tipo_seguro_invalido_es_conflicto(self):
        use_case, _ = _use_case()

        with pytest.raises(ConflictoEnAccionException):
            use_case.ejecutar(
                id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF,
                rut_usuario='1-1', tipo_seguro='otra',
            )

    def test_monto_personalizado_usa_monto_efectivo_por_unidad_con_fallback_al_sugerido(self):
        # Depto 1: personalizado 300 (en vez de sugerido 200). Depto 2: sin personalizado => usa sugerido 400.
        # Total efectivo = 700.
        desglose = CalculadoraDesgloseReconstruccion.calcular(4760.0, [
            UnidadAlicuota(
                identificador_unidad='Depto 1', prorrateo=0.030456521, fila_origen=2,
                monto_asegurado_personalizado=300.0,
            ),
            UnidadAlicuota(identificador_unidad='Depto 2', prorrateo=0.069543479, fila_origen=3),
        ])
        use_case, generador_excel = _use_case(desglose=desglose, total_sugerido=700.0)

        use_case.ejecutar(
            id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF,
            rut_usuario='1-1', usar_monto_sugerido=False, usar_monto_personalizado=True,
        )

        _, _, escenarios, _ = generador_excel.generar.call_args.args

        assert [e.etiqueta for e in escenarios] == ['Monto personalizado']
        assert escenarios[0].total_monto == 700.0

        desglose_resultado = escenarios[0].detalles[0].desglose
        assert desglose_resultado[0].monto_asegurado == 300.0
        assert desglose_resultado[1].monto_asegurado == 400.0
        assert desglose_resultado[0].prorrateo_pago == pytest.approx(300.0 / 700.0)
        assert desglose_resultado[1].prorrateo_pago == pytest.approx(400.0 / 700.0)

    def test_monto_personalizado_puede_convivir_con_sugerido_y_ejemplos(self):
        use_case, generador_excel = _use_case()

        use_case.ejecutar(
            id_solicitud=10, ids_cotizacion=[7], cantidad_cuotas=CANTIDAD_CUOTAS, valor_uf=VALOR_UF,
            rut_usuario='1-1', usar_monto_sugerido=True, usar_monto_personalizado=True, montos_ejemplo=[1000.0],
        )

        _, _, escenarios, _ = generador_excel.generar.call_args.args

        assert [e.etiqueta for e in escenarios] == ['Monto sugerido', 'Monto personalizado', 'Monto 1.000 UF']
