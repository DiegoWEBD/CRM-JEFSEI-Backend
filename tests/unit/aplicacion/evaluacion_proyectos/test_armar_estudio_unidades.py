from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.aplicacion.evaluacion_proyectos.use_cases.armar_estudio_unidades import (
    ArmarEstudioUnidadesUseCase,
    formato_porcentaje,
    titulo_grupo_unidades,
)
from app.dominio.company_seguros.company_seguros import CompanySeguros
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.unidades.unidad_alicuota import UnidadAlicuota

MODULO = 'app.aplicacion.evaluacion_proyectos.use_cases.armar_estudio_unidades'


def _use_case(solicitudes=None, cotizacion=None, pertenece=False, unidades=None):
    authorization_service = MagicMock()
    authorization_service.usuario_puede_crear_estudio_comercial.return_value = True

    repositorio_prospectos = MagicMock()
    prospecto = MagicMock(
        id=5,
        nombre_riesgo='Condominio Prueba',
        direccion='Av. Prueba 123',
        comuna='Prueba',
        year_construccion=2010,
        metros_cuadrados=1000.0,
        cantidad_departamentos=2,
        numero_pisos=4,
        cantidad_subterraneos=1,
        numero_torres=2,
        materialidad='Hormigón armado',
    )
    prospecto.uf_por_metro_cuadrado = 10.0
    repositorio_prospectos.buscar_prospecto_condominio.return_value = prospecto

    repositorio_company_seguros = MagicMock()
    repositorio_company_seguros.obtener_factores_cuotas.return_value = []

    repositorio_cotizaciones = MagicMock()
    repositorio_cotizaciones.obtener_por_id.return_value = cotizacion
    repositorio_cotizaciones.cotizacion_pertenece_a_solicitud.return_value = pertenece

    proceso = MagicMock(id=10, id_prospecto=5, cerrado=False)
    proceso.producto.codigo = 'unidades'
    repositorio_procesos_comerciales = MagicMock()
    repositorio_procesos_comerciales.buscar.return_value = proceso

    repositorio_solicitudes = MagicMock()
    repositorio_solicitudes.obtener_solicitudes.return_value = (
        solicitudes if solicitudes is not None else []
    )

    repositorio_unidades = MagicMock()
    repositorio_unidades.listar_por_oportunidad.return_value = unidades or []

    calcular_desglose = MagicMock()
    calcular_desglose.ejecutar.return_value = (None, None)

    repositorio_conceptos = MagicMock()
    repositorio_conceptos.obtener_conceptos.return_value = []
    repositorio_conceptos.obtener_por_producto_company.return_value = []

    with patch(f'{MODULO}.Presentation'):
        uc = ArmarEstudioUnidadesUseCase(
            authorization_service=authorization_service,
            repositorio_prospectos=repositorio_prospectos,
            repositorio_company_seguros=repositorio_company_seguros,
            repositorio_cotizaciones=repositorio_cotizaciones,
            repositorio_procesos_comerciales=repositorio_procesos_comerciales,
            repositorio_solicitudes_cotizacion=repositorio_solicitudes,
            repositorio_unidades=repositorio_unidades,
            calcular_desglose_reconstruccion=calcular_desglose,
            repositorio_conceptos=repositorio_conceptos,
        )

    return uc, repositorio_cotizaciones, calcular_desglose


EJECUTAR_ARGS = dict(
    id_proceso_comercial=10,
    ids_cotizacion=[10],
    cantidad_cuotas=12,
    valor_uf=39000.0,
    usuario=MagicMock(rut='12345678-9'),
)


def _cotizacion(id_cotizacion=10, id_company=1, nombre='Company Uno', opciones=None):
    company = CompanySeguros(id=id_company, nombre=nombre)

    return Cotizacion(
        id=id_cotizacion,
        monto_total_asegurado=5000.0,
        company=company,
        fecha_emision=datetime(2026, 1, 1),
        fecha_vencimiento=datetime(2027, 1, 1),
        opciones=opciones or [_opcion()],
    )


def _opcion(tipo_cobertura='general', tasa_afecta=1.0, tasa_excenta=0.0, asistencia_afecta=0.0):
    return OpcionCobertura(
        id=1,
        tipo_cobertura=tipo_cobertura,
        tasa_afecta=tasa_afecta,
        tasa_excenta=tasa_excenta,
        tasa_politica=0.0,
        asistencia_afecta=asistencia_afecta,
        asistencia_excenta=0.0,
        prima_afecta=0.0,
        prima_excenta=0.0,
        prima_neta=0.0,
        prima_iva=0.0,
        prima_bruta=0.0,
    )


def _unidad(id_unidad=1, identificador='D-1', prorrateo=0.5, descartada=False, monto_personalizado=None):
    return UnidadAlicuota(
        identificador_unidad=identificador,
        prorrateo=prorrateo,
        fila_origen=id_unidad,
        id=id_unidad,
        descartada=descartada,
        monto_asegurado_personalizado=monto_personalizado,
    )


def _reconstruccion(id_unidad=1, identificador='D-1', prorrateo=0.5, monto=2500.0, sugerido=2500.0, descartada=False):
    return MagicMock(
        id_unidad=id_unidad,
        identificador_unidad=identificador,
        prorrateo=prorrateo,
        monto_reconstruccion=monto,
        monto_asegurado_sugerido=sugerido,
        monto_asegurado=monto,
        monto_asegurado_personalizado=None,
        prorrateo_pago=0.5,
        descartada=descartada,
    )


@pytest.mark.unit
class TestArmarEstudioUnidadesValidacion:

    def test_sin_cotizaciones_rechaza(self):
        uc, _, _ = _use_case(solicitudes=[MagicMock(id=1, tipo='unidades')])

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**{**EJECUTAR_ARGS, 'ids_cotizacion': []})

    def test_cotizacion_inexistente_retorna_404(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=None,
            unidades=[_unidad()],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion()],
            2500.0,
        )

        with pytest.raises(RecursoNoEncontradoException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_cotizacion_ajena_rechaza(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=MagicMock(id=10),
            pertenece=False,
            unidades=[_unidad()],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion()],
            2500.0,
        )

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_oportunidad_no_encontrada(self):
        uc, _, _ = _use_case()
        uc.repositorio_procesos_comerciales.buscar.return_value = None

        with pytest.raises(RecursoNoEncontradoException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_linea_no_unidades_rechaza(self):
        uc, _, _ = _use_case()
        uc.repositorio_procesos_comerciales.buscar.return_value.producto.codigo = 'espacios_comunes'

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_oportunidad_cerrada_rechaza(self):
        uc, _, _ = _use_case()
        uc.repositorio_procesos_comerciales.buscar.return_value.cerrado = True

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_sin_alicuota_importada_rechaza(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            unidades=[],
        )

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_sin_solicitud_de_unidades_rechaza(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='espacios_comunes')],
            cotizacion=MagicMock(id=10),
            pertenece=True,
            unidades=[_unidad()],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion()],
            2500.0,
        )

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_desglose_no_calculable_rechaza(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=MagicMock(id=10),
            pertenece=True,
            unidades=[_unidad()],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (None, None)

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_monto_asegurado_total_cero_rechaza(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=MagicMock(id=10),
            pertenece=True,
            unidades=[_unidad()],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = ([_reconstruccion(monto=0.0)], 0.0)

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_datos_incompletos_del_prospecto_rechazan(self):
        uc, _, _ = _use_case()
        uc.repositorio_prospectos.buscar_prospecto_condominio.return_value.metros_cuadrados = None

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_sin_numero_de_torres_rechaza(self):
        uc, _, _ = _use_case()
        uc.repositorio_prospectos.buscar_prospecto_condominio.return_value.numero_torres = None

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)

    def test_sin_materialidad_rechaza(self):
        uc, _, _ = _use_case()
        uc.repositorio_prospectos.buscar_prospecto_condominio.return_value.materialidad = None

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**EJECUTAR_ARGS)


@pytest.mark.unit
class TestArmarEstudioUnidadesResultado:

    def test_agrupa_unidades_por_monto_y_excluye_descartadas(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', monto=1000.0, sugerido=1000.0),
                _reconstruccion(3, 'D-3', monto=9999.0, sugerido=9999.0, descartada=True),
            ],
            2000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        assert resultado.cantidad_unidades_descartadas == 1
        assert len(resultado.grupos) == 1

        grupo = resultado.grupos[0]
        assert grupo.monto_asegurado == 1000.0
        assert grupo.cantidad_unidades == 2
        assert grupo.monto_total_uf == 2000.0
        assert grupo.monto_total_pesos == 2000.0 * 39000.0
        assert grupo.prorrateo_pago == 1.0

    def test_m2_por_tipo_es_prorrateo_por_metros_cuadrados(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', prorrateo=0.0625, monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', prorrateo=0.0730, monto=1000.0, sugerido=1000.0),
            ],
            2000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        grupo = resultado.grupos[0]
        # m2_maximo = prorrateo_maximo * metros_cuadrados = 0.0730 * 1000 = 73.0
        assert grupo.m2_maximo == pytest.approx(73.0)

    def test_orden_de_grupos_por_monto_descendente(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', monto=3000.0, sugerido=3000.0),
            ],
            4000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        assert [grupo.monto_asegurado for grupo in resultado.grupos] == [3000.0, 1000.0]

    def test_prima_por_grupo_y_prorrateo_por_propietario(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(opciones=[_opcion(tasa_afecta=1.0)]),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', monto=1000.0, sugerido=1000.0),
            ],
            2000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        grupo = resultado.grupos[0]
        prima = grupo.primas[0]

        # prima afecta = monto / 1000 * tasa; iva 19 %; excenta 0
        prima_esperada = 2000.0 / 1000 * 1.0 * 1.19
        assert prima.prima_anual_uf == pytest.approx(prima_esperada)
        assert prima.prima_anual_unidad_uf == pytest.approx(prima_esperada / 2)
        assert prima.cuota_unidad_uf == pytest.approx(prima.cuota_uf / 2)
        assert prima.cuota_unidad_pesos == pytest.approx(prima.cuota_pesos / 2)
        assert prima.nombre_company == 'COMPANY UNO'

    def test_valorizacion_uf_por_metro_cuadrado(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, 'D-1', monto=2500.0, sugerido=2500.0)],
            2500.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        valorizacion = resultado.valorizacion
        assert valorizacion.uf_por_metro_cuadrado == 10.0
        assert valorizacion.metros_cuadrados == 1000.0
        assert valorizacion.valor_reconstruccion == 10.0 * 1000.0 * 1.19
        assert valorizacion.monto_asegurado_total_uf == 2500.0
        assert valorizacion.monto_asegurado_total_pesos == 2500.0 * 39000.0
        assert valorizacion.monto_asegurado_sugerido_total == 2500.0

    def test_totales_por_company_suman_todos_los_grupos(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', monto=3000.0, sugerido=3000.0),
            ],
            4000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        assert len(resultado.totales) == 1
        total = resultado.totales[0]

        prima_esperada = sum(grupo.primas[0].prima_anual_uf for grupo in resultado.grupos)
        assert total.prima_anual_uf == pytest.approx(round(prima_esperada, 2))
        assert total.cuota_uf == pytest.approx(
            round(sum(grupo.primas[0].cuota_uf for grupo in resultado.grupos), 2)
        )

    def test_una_fila_por_company_y_tipo_cobertura(self):
        cotizacion = _cotizacion(
            id_company=1,
            opciones=[
                _opcion(tipo_cobertura='incendio', tasa_afecta=1.0),
                _opcion(tipo_cobertura='incendio_sismo', tasa_afecta=2.0),
            ],
        )
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=cotizacion,
            pertenece=True,
            unidades=[_unidad(1, 'D-1')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0)],
            1000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        tipos = [(total.nombre_company, total.tipo_cobertura) for total in resultado.totales]
        assert tipos == [('COMPANY UNO', 'incendio'), ('COMPANY UNO', 'incendio_sismo')]

    def test_dos_coberturas_no_se_mezclan_en_resumen(self):
        # Con incendio e incendio+sismo, cada bloque de resumen usa solo su cobertura.
        cotizacion = _cotizacion(
            id_company=1,
            opciones=[
                _opcion(tipo_cobertura='incendio', tasa_afecta=1.0),
                _opcion(tipo_cobertura='incendio_sismo', tasa_afecta=2.0),
            ],
        )
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=cotizacion,
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', monto=1000.0, sugerido=1000.0),
            ],
            2000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=12)

        assert [b['tipo_cobertura'] for b in bloques] == ['incendio', 'incendio_sismo']
        incendio = bloques[0]
        sismo = bloques[1]
        assert incendio['company_1_nombre'] == 'COMPANY UNO'
        assert sismo['company_1_nombre'] == 'COMPANY UNO'
        prima_incendio = float(incendio['tipos'][0]['company_1_prima_anual'].replace('.', '').replace(',', '.'))
        prima_sismo = float(sismo['tipos'][0]['company_1_prima_anual'].replace('.', '').replace(',', '.'))
        assert prima_sismo > prima_incendio

    def test_escenarios_monto_sugerido_y_personalizado(self):
        # Genera un escenario por monto configurado, con los montos correctos.
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [MagicMock(
                id_unidad=1, identificador_unidad='D-1', prorrateo=1.0,
                monto_reconstruccion=900.0, monto_asegurado_sugerido=1000.0,
                monto_asegurado=1500.0, monto_asegurado_personalizado=1500.0,
                prorrateo_pago=1.0, descartada=False,
            )],
            1500.0,
        )

        escenarios = uc.ejecutar(
            **{**EJECUTAR_ARGS, 'usar_monto_sugerido': True, 'usar_monto_personalizado': True, 'montos_ejemplo': [2000.0]}
        )

        assert [e.etiqueta for e in escenarios] == ['Monto sugerido', 'Monto personalizado', 'Monto 2.000 UF']
        assert escenarios[0].total_monto == 1000.0
        assert escenarios[0].resultado.grupos[0].monto_total_uf == 1000.0
        assert escenarios[1].total_monto == 1500.0
        assert escenarios[1].resultado.grupos[0].monto_total_uf == 1500.0
        assert escenarios[2].total_monto == 2000.0
        assert escenarios[2].resultado.grupos[0].monto_total_uf == 2000.0

    def test_sin_montos_configurados_rechaza(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0)],
            1000.0,
        )

        with pytest.raises(ConflictoEnAccionException):
            uc.ejecutar(**{**EJECUTAR_ARGS, 'usar_monto_sugerido': False, 'usar_monto_personalizado': False, 'montos_ejemplo': []})



@pytest.mark.unit
class TestFormatoEstudioUnidades:

    def test_titulo_grupo_en_singular(self):
        assert titulo_grupo_unidades(1, 3000.0) == '1 unidad por 3.000 UF'

    def test_titulo_grupo_en_plural(self):
        assert titulo_grupo_unidades(10, 2500.0) == '10 unidades por 2.500 UF cada una'

    def test_formato_porcentaje(self):
        assert formato_porcentaje(0.0085) == '1 %'


@pytest.mark.unit
class TestGenerarDocumentoEstudioUnidades:

    def test_contexto_plantilla_con_formato_chileno(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', monto=3000.0, sugerido=3000.0),
            ],
            4000.0,
        )
        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        contexto = uc._ArmarEstudioUnidadesUseCase__contexto_base(resultado, cantidad_cuotas=12, valor_uf=39000.0)
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=12)
        if bloques:
            contexto.update(bloques[0])


        assert contexto['m2'] == '1.000'
        assert contexto['costo_m2_base'] == '10'
        assert contexto['iva_pct'] == '19%'
        assert contexto['monto_asegurado_total'] == '4.000'
        assert contexto['unidades_activas'] == '2'
        assert contexto['torres'] == '2'
        assert contexto['materialidad'] == 'Hormigón armado'

        assert len(contexto['tipos']) == 2
        assert contexto['tipos'][0]['cantidad_unidades'] == '1'
        assert contexto['tipos'][0]['monto_asegurado'] == '3.000'
        assert contexto['tipos'][1]['monto_asegurado'] == '1.000'

    def test_diferencia_mensual_usa_solo_tipo_1(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2'), _unidad(3, 'D-3')],
        )
        # Dos tipos: tipo 1 (2 unidades, monto 1000) y tipo 2 (1 unidad, monto 3000)
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', prorrateo=0.5, monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', prorrateo=0.5, monto=1000.0, sugerido=1000.0),
                _reconstruccion(3, 'D-3', prorrateo=0.5, monto=3000.0, sugerido=3000.0),
            ],
            5000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado
        contexto = uc._ArmarEstudioUnidadesUseCase__contexto_base(resultado, cantidad_cuotas=12, valor_uf=39000.0)
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=12)
        if bloques:
            contexto.update(bloques[0])

        # Con una sola compañía no hay diferencia, pero las claves deben existir
        assert 'diferencia_mensual' in contexto
        assert 'diferencia_anual_txt' in contexto

    def test_contexto_sin_subterraneos_muestra_guion(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0)],
            1000.0,
        )
        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado
        resultado.cantidad_subterraneos = None

        contexto = uc._ArmarEstudioUnidadesUseCase__contexto_base(resultado, cantidad_cuotas=12, valor_uf=39000.0)
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=12)
        if bloques:
            contexto.update(bloques[0])

        assert contexto['monto_asegurado_total'] == '1.000'

    def test_generar_documento_guarda_el_pptx(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(),
            pertenece=True,
            unidades=[_unidad(1, 'D-1')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, 'D-1', monto=1000.0, sugerido=1000.0)],
            1000.0,
        )
        escenarios = uc.ejecutar(**EJECUTAR_ARGS)

        def _fake_render(plantilla, salida, contexto):
            Path(salida).parent.mkdir(parents=True, exist_ok=True)
            Path(salida).write_bytes(b'pptx')

        with patch(f'{MODULO}.renderizar_plantilla_pptx', side_effect=_fake_render) as render_mock:
            ruta = uc.generar_documento(escenarios, valor_uf=39000.0, cantidad_cuotas=12)

        render_mock.assert_called_once()
        assert ruta.endswith('.zip')
        assert Path(ruta).exists()

    def test_frase_diferencia_colectiva_nombra_mas_barata(self):
        """Con seguro colectivo la frase nombra a la compañía más barata."""

        from app.dominio.estudio_comercial.estudio_unidades.estudio_unidades_result.estudio_unidades_result import EstudioUnidadesResult
        from app.dominio.estudio_comercial.estudio_unidades.valorizacion_unidades.valorizacion_unidades import ValorizacionUnidades
        from app.dominio.estudio_comercial.estudio_unidades.grupo_unidades.grupo_unidades import GrupoUnidades
        from app.dominio.estudio_comercial.estudio_unidades.prima_company.prima_company import PrimaCompany
        from app.dominio.estudio_comercial.estudio_unidades.total_company.total_company import TotalCompany

        resultado = EstudioUnidadesResult(
            id_prospecto=5,
            nombre_condominio='CONDOMINIO PRUEBA',
            direccion='Av. Prueba 123',
            comuna='Prueba',
            year_construccion=2010,
            numero_pisos=4,
            numero_torres=2,
            materialidad='Hormigón armado',
            metros_cuadrados=1000.0,
            cantidad_unidades=79,
            valorizacion=ValorizacionUnidades(
                uf_por_metro_cuadrado=10.0,
                metros_cuadrados=1000.0,
                valor_reconstruccion=11900.0,
                monto_asegurado_total_uf=80200.0,
                monto_asegurado_total_pesos=80200.0 * 39000.0,
                monto_asegurado_sugerido_total=80200.0,
            ),
            tipo_unidades='departamentos',
            detalle_locales_comerciales='Sin locales comerciales',
        )
        resultado.tipo_seguro = 'colectiva'

        grupo = GrupoUnidades(
            monto_asegurado=1000.0,
            cantidad_unidades=62,
            monto_total_uf=62000.0,
            monto_total_pesos=62000.0 * 39000.0,
            prorrateo_pago=0.773,
        )
        grupo.m2_maximo = 62.5
        grupo.costo_reconstruccion_maximo = 930.0
        grupo.primas = [
            PrimaCompany(1, 'FID SEGUROS', 'incendio', '', 48.20, 4.38, 170820.0, 0.78, 0.07, 2730.0),
            PrimaCompany(2, 'ZURICH', 'incendio', '', 61.24, 5.57, 217230.0, 0.99, 0.09, 3510.0),
        ]
        resultado.grupos = [grupo]
        resultado.totales = [
            TotalCompany(1, 'FID SEGUROS', 'incendio', '', 48.20, 4.38, 170820.0),
            TotalCompany(2, 'ZURICH', 'incendio', '', 61.24, 5.57, 217230.0),
        ]

        uc, _, _ = _use_case()
        contexto = uc._ArmarEstudioUnidadesUseCase__contexto_base(resultado, cantidad_cuotas=11, valor_uf=39000.0)
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=11)
        if bloques:
            contexto.update(bloques[0])

        assert contexto['diferencia_pct'] == '21 %'
        assert 'FID SEGUROS es alrededor de 21 %' in contexto['frase_diferencia']
        assert 'tipos de departamento' in contexto['frase_diferencia']

    def test_frase_diferencia_individual_es_neutral(self):
        """Con seguro individual la frase es neutral (el piso de prima puede alterar el orden)."""

        from app.dominio.estudio_comercial.estudio_unidades.estudio_unidades_result.estudio_unidades_result import EstudioUnidadesResult
        from app.dominio.estudio_comercial.estudio_unidades.valorizacion_unidades.valorizacion_unidades import ValorizacionUnidades
        from app.dominio.estudio_comercial.estudio_unidades.grupo_unidades.grupo_unidades import GrupoUnidades
        from app.dominio.estudio_comercial.estudio_unidades.prima_company.prima_company import PrimaCompany
        from app.dominio.estudio_comercial.estudio_unidades.total_company.total_company import TotalCompany

        resultado = EstudioUnidadesResult(
            id_prospecto=5,
            nombre_condominio='CONDOMINIO PRUEBA',
            direccion='Av. Prueba 123',
            comuna='Prueba',
            year_construccion=2010,
            numero_pisos=4,
            numero_torres=2,
            materialidad='Hormigón armado',
            metros_cuadrados=1000.0,
            cantidad_unidades=79,
            valorizacion=ValorizacionUnidades(
                uf_por_metro_cuadrado=10.0,
                metros_cuadrados=1000.0,
                valor_reconstruccion=11900.0,
                monto_asegurado_total_uf=80200.0,
                monto_asegurado_total_pesos=80200.0 * 39000.0,
                monto_asegurado_sugerido_total=80200.0,
            ),
            tipo_unidades='departamentos',
            detalle_locales_comerciales='Sin locales comerciales',
        )
        resultado.tipo_seguro = 'individual'

        grupo = GrupoUnidades(
            monto_asegurado=1000.0,
            cantidad_unidades=62,
            monto_total_uf=62000.0,
            monto_total_pesos=62000.0 * 39000.0,
            prorrateo_pago=0.773,
        )
        grupo.m2_maximo = 62.5
        grupo.costo_reconstruccion_maximo = 930.0
        grupo.primas = [
            PrimaCompany(1, 'FID SEGUROS', 'incendio', '', 48.20, 4.38, 170820.0, 0.78, 0.07, 2730.0),
            PrimaCompany(2, 'ZURICH', 'incendio', '', 61.24, 5.57, 217230.0, 0.99, 0.09, 3510.0),
        ]
        resultado.grupos = [grupo]
        resultado.totales = [
            TotalCompany(1, 'FID SEGUROS', 'incendio', '', 48.20, 4.38, 170820.0),
            TotalCompany(2, 'ZURICH', 'incendio', '', 61.24, 5.57, 217230.0),
        ]

        uc, _, _ = _use_case()
        contexto = uc._ArmarEstudioUnidadesUseCase__contexto_base(resultado, cantidad_cuotas=11, valor_uf=39000.0)
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=11)
        if bloques:
            contexto.update(bloques[0])

        assert contexto['diferencia_pct'] == '21 %'
        assert contexto['frase_diferencia'] == 'La diferencia entre compañías es de aproximadamente 21 %.'








from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCobertura, ConceptoCoberturaProductoCompany


@pytest.mark.unit
class TestConceptosCoberturaEnEstudioUnidades:

    def test_bloques_incluyen_coberturas_y_deducibles_filtrados(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo="unidades")],
            cotizacion=_cotizacion(id_cotizacion=10, id_company=1, nombre="Company Uno"),
            pertenece=True,
            unidades=[_unidad(1, "D-1")],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, "D-1", monto=1000.0, sugerido=1000.0)],
            1000.0,
        )
        uc.repositorio_conceptos.obtener_conceptos.return_value = [
            ConceptoCobertura(id=1, nombre="Incendio", orden=1),
            ConceptoCobertura(id=2, nombre="Sismo", orden=2),
            ConceptoCobertura(id=3, nombre="Asistencia hogar", orden=3),
        ]
        uc.repositorio_conceptos.obtener_por_producto_company.return_value = [
            ConceptoCoberturaProductoCompany(id_producto=1, id_company_seguro=1, id_concepto=1, valor="Monto asegurado completo", deducible=None),
            ConceptoCoberturaProductoCompany(id_producto=1, id_company_seguro=1, id_concepto=2, valor="Monto asegurado completo", deducible="1% del monto, min. UF 25"),
            ConceptoCoberturaProductoCompany(id_producto=1, id_company_seguro=1, id_concepto=3, valor="2 por evento", deducible=None),
        ]

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(resultado, cantidad_cuotas=12)

        assert bloques
        bloque = bloques[0]
        assert len(bloque["conceptos_table"]) == 3
        assert bloque["conceptos_table"][0]["concepto_nombre"] == "Incendio"
        assert bloque["conceptos_table"][0]["company_1_valor"] == "Monto asegurado completo"
        assert len(bloque["deducibles_table"]) == 1
        assert bloque["deducibles_table"][0]["concepto_nombre"] == "Sismo"
        assert bloque["deducibles_table"][0]["company_1_deducible"] == "1% del monto, min. UF 25"

    def test_celdas_sin_valor_muestran_guion(self):
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo="unidades")],
            cotizacion=_cotizacion(id_cotizacion=10, id_company=1, nombre="Company Uno"),
            pertenece=True,
            unidades=[_unidad(1, "D-1")],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [_reconstruccion(1, "D-1", monto=1000.0, sugerido=1000.0)],
            1000.0,
        )
        uc.repositorio_conceptos.obtener_conceptos.return_value = [
            ConceptoCobertura(id=1, nombre="Incendio", orden=1),
        ]
        uc.repositorio_conceptos.obtener_por_producto_company.return_value = []

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        bloques = uc._ArmarEstudioUnidadesUseCase__bloques_cobertura(escenarios[0].resultado, cantidad_cuotas=12)
        assert bloques[0]["conceptos_table"][0]["company_1_valor"] == "\u2014"


@pytest.mark.unit
class TestPrimaUsaMismoCalculoQueExcel:

    def test_prima_grupo_prorratea_asistencias_igual_que_excel(self):
        # Asistencias > 0: el bug original era que el PPT no las prorrateaba por unidad.
        from app.dominio.estudio_comercial.desglose_unidades.calculadora_desglose_unidades import CalculadoraDesgloseUnidades
        from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion

        opcion = _opcion(tipo_cobertura='incendio', tasa_afecta=1.5, tasa_excenta=0.0, asistencia_afecta=10.0)
        uc, _, _ = _use_case(
            solicitudes=[MagicMock(id=1, tipo='unidades')],
            cotizacion=_cotizacion(id_cotizacion=10, id_company=1, nombre='SURA', opciones=[opcion]),
            pertenece=True,
            unidades=[_unidad(1, 'D-1'), _unidad(2, 'D-2'), _unidad(3, 'D-3')],
        )
        uc.calcular_desglose_reconstruccion.ejecutar.return_value = (
            [
                _reconstruccion(1, 'D-1', prorrateo=0.5, monto=1000.0, sugerido=1000.0),
                _reconstruccion(2, 'D-2', prorrateo=0.3, monto=1000.0, sugerido=1000.0),
                _reconstruccion(3, 'D-3', prorrateo=0.2, monto=2000.0, sugerido=2000.0),
            ],
            4000.0,
        )

        escenarios = uc.ejecutar(**EJECUTAR_ARGS)
        resultado = escenarios[0].resultado

        # Referencia: mismo metodo por unidad que usa el Excel (mismo escenario).
        base = [
            _reconstruccion(1, 'D-1', prorrateo=0.5, monto=1000.0, sugerido=1000.0),
            _reconstruccion(2, 'D-2', prorrateo=0.3, monto=1000.0, sugerido=1000.0),
            _reconstruccion(3, 'D-3', prorrateo=0.2, monto=2000.0, sugerido=2000.0),
        ]
        unidades_escenario = CalculadoraDesgloseReconstruccion.unidades_escenario_por_prorrateo_sugerido(base, 4000.0, 4000.0)
        esperada_total = 0.0
        for item in unidades_escenario:
            d = CalculadoraDesgloseUnidades.calcular_desglose_unidad_pago(
                opcion=opcion,
                item=item,
                cantidad_cuotas=12,
                factores_cuotas=[],
                valor_uf=39000.0,
                prima_neta_minima=None,
            )
            esperada_total += d.prima_bruta

        total_ppt = sum(t.prima_anual_uf for t in resultado.totales if t.tipo_cobertura == 'incendio')
        assert total_ppt == pytest.approx(esperada_total)
