from datetime import datetime

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.aplicacion.historial_estado.use_cases.obtener_historial_estados_proceso_comercial import ObtenerHistorialEstadosProcesoComercialUseCase
from app.aplicacion.poliza.use_cases.registrar_poliza_a_proceso_comercial import RegistrarPolizaAProcesoComercialUseCase
from app.aplicacion.proceso_comercial.use_cases.administrar_unidades_alicuota import SIN_CAMBIO, AdministrarUnidadesAlicuotaUseCase, CambioUnidadAlicuota
from app.aplicacion.proceso_comercial.use_cases.actualizar_fecha_estimada_cierre import ActualizarFechaEstimadaCierreUseCase
from app.aplicacion.proceso_comercial.use_cases.actualizar_probabilidad_cierre_ejecutivo import ActualizarProbabilidadCierreEjecutivoUseCase
from app.aplicacion.proceso_comercial.use_cases.cambiar_estado_manual import CambiarEstadoManualUseCase
from app.aplicacion.proceso_comercial.use_cases.cerrar_proceso_comercial import CerrarProcesoComercialUseCase
from app.aplicacion.proceso_comercial.use_cases.crear_proceso_comercial import CrearProcesoComercialUseCase
from app.aplicacion.proceso_comercial.use_cases.descartar_proceso_comercial import DescartarProcesoComercialUseCase
from app.aplicacion.proceso_comercial.use_cases.generar_excel_desglose_reconstruccion_unidades import GenerarExcelDesgloseReconstruccionUnidadesUseCase
from app.aplicacion.proceso_comercial.use_cases.importar_alicuota_oportunidad import ImportarAlicuotaOportunidadUseCase
from app.aplicacion.proceso_comercial.use_cases.obtener_alicuota_oportunidad import ObtenerAlicuotaOportunidadUseCase
from app.aplicacion.proceso_comercial.use_cases.obtener_desglose_reconstruccion_unidades import ObtenerDesgloseReconstruccionUnidadesUseCase
from app.aplicacion.proceso_comercial.use_cases.obtener_todos_procesos_comerciales import ObtenerTodosProcesosComercialesUseCase
from app.aplicacion.solicitud_cotizacion.use_cases.obtener_solicitudes_cotizacion import ObtenerSolicitudesCotizacionUseCase
from app.aplicacion.solicitud_cotizacion.use_cases.solicitar_cotizacion.dto.solicitud_cotizacion_request import SolicitudCotizacionRequest
from app.aplicacion.solicitud_cotizacion.use_cases.solicitar_cotizacion.solicitar_cotizacion import SolicitarCotizacionUseCase
from app.aplicacion.solicitud_cotizacion.use_cases.solicitar_cotizacion.solicitar_recotizacion import SolicitarRecotizacionUseCase
from app.dominio.unidades.unidad_alicuota import UnidadAlicuota
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.historial_estado.adaptadores.historial_estado_json_adapter import HistorialEstadoJsonAdapter
from app.infraestructura.lib.limpieza_archivos import eliminar_ruta
from app.infraestructura.lib.parsear_fecha_sin_hora import parsear_fecha_sin_hora
from app.presentacion.api.auth.dependencias.permisos_requeridos import permisos_requeridos
from app.presentacion.api.exceptions.bad_request_exception import BadRequestException
from app.presentacion.api.historial_estado.dependencias.deps import get_obtener_historial_estados_proceso_comercial_use_case
from app.presentacion.api.poliza.dependencias.deps import get_registrar_poliza_a_proceso_comercial_use_case
from app.presentacion.api.proceso_comercial.dependencias.deps import get_administrar_unidades_alicuota_use_case, get_actualizar_fecha_estimada_cierre_use_case, get_actualizar_probabilidad_cierre_ejecutivo_use_case, get_cambiar_estado_manual_use_case, get_cerrar_proceso_comercial_use_case, get_crear_proceso_comercial_use_case, get_descartar_proceso_comercial_use_case, get_generar_excel_desglose_reconstruccion_unidades_use_case, get_importar_alicuota_oportunidad_use_case, get_obtener_alicuota_oportunidad_use_case, get_obtener_desglose_reconstruccion_unidades_use_case, get_obtener_todos_procesos_comerciales_use_case
from app.presentacion.api.proceso_comercial.dto.actualizar_unidades_alicuota_request import ActualizarUnidadesAlicuotaRequest
from app.presentacion.api.proceso_comercial.dto.filtros_procesos_comerciales import FiltrosProcesosComerciales
from app.presentacion.api.proceso_comercial.dto.importar_alicuota_oportunidad_request import ImportarAlicuotaOportunidadRequest
from app.presentacion.api.proceso_comercial.dto.requests.actualizar_fecha_estimada_cierre_request import ActualizarFechaEstimadaCierreRequest
from app.presentacion.api.proceso_comercial.dto.requests.actualizar_probabilidad_cierre_ejecutivo_request import ActualizarProbabilidadCierreEjecutivoRequest
from app.presentacion.api.proceso_comercial.dto.requests.cambiar_estado_manual_request import CambiarEstadoManualRequest
from app.presentacion.api.proceso_comercial.dto.requests.cerrar_proceso_comercial_request import CerrarProcesoComercialRequest
from app.presentacion.api.proceso_comercial.dto.requests.crear_proceso_comercial_request import CrearProcesoComercialRequest
from app.presentacion.api.proceso_comercial.dto.requests.descartar_proceso_comercial_request import DescartarProcesoComercialRequest
from app.presentacion.api.proceso_comercial.dto.requests.registrar_poliza_a_proceso_comercial_request import RegistrarPolizaAProcesoComercialRequest
from app.presentacion.api.solicitud_cotizacion.dependencias.deps import get_obtener_solicitudes_cotizacion_use_case, get_solicitar_cotizacion_use_case, get_solicitar_recotizacion_use_case
from app.presentacion.api.usuario.lib.usuario_tiene_permiso import usuario_tiene_permiso

router = APIRouter(prefix='/procesos-comerciales', tags=['ProcesosComerciales'])

@router.post('/reportes', status_code=status.HTTP_200_OK)
def obtener_reportes_procesos_comerciales(
    request: FiltrosProcesosComerciales,
    _ = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES')),
    use_case: ObtenerTodosProcesosComercialesUseCase = Depends(get_obtener_todos_procesos_comerciales_use_case),
):
    return use_case.ejecutar(request)


@router.post('/{id}/cerrar')
def cerrar_proceso_comercial(
    id: int,
    request: CerrarProcesoComercialRequest,
    usuario = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES')),
    use_case: CerrarProcesoComercialUseCase = Depends(get_cerrar_proceso_comercial_use_case)
):
    use_case.ejecutar(
        id=id,
        ganado=request.ganado,
        observacion=request.observacion,
        usuario=usuario
    )

    return {
        'message': f'Oportunidad {"ganada" if request.ganado else "perdida"}'
    }


@router.post('/{id}/descartar')
def descartar_proceso_comercial(
    id: int,
    request: DescartarProcesoComercialRequest,
    usuario: Usuario = Depends(permisos_requeridos('DESCARTAR_PROCESO_COMERCIAL')),
    use_case: DescartarProcesoComercialUseCase = Depends(get_descartar_proceso_comercial_use_case)
):
    use_case.ejecutar(
        id=id,
        observacion=request.observacion,
        usuario=usuario
    )

    return {
        'message': 'Oportunidad descartada'
    }


@router.patch('/{id}/fecha-estimada-cierre')
def actualizar_fecha_estimada_cierre(
    id: int,
    request: ActualizarFechaEstimadaCierreRequest,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES_PROPIOS')),
    use_case: ActualizarFechaEstimadaCierreUseCase = Depends(get_actualizar_fecha_estimada_cierre_use_case)
):
    fecha = (
        parsear_fecha_sin_hora(request.fecha_estimada_cierre)
        if request.fecha_estimada_cierre is not None
        else None
    )

    use_case.ejecutar(
        id=id,
        fecha_estimada_cierre=fecha,
        usuario=usuario
    )

    return {
        'message': 'Fecha estimada de cierre actualizada'
    }


@router.patch('/{id}/probabilidad-cierre-ejecutivo')
def actualizar_probabilidad_cierre_ejecutivo(
    id: int,
    request: ActualizarProbabilidadCierreEjecutivoRequest,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES_PROPIOS')),
    use_case: ActualizarProbabilidadCierreEjecutivoUseCase = Depends(get_actualizar_probabilidad_cierre_ejecutivo_use_case)
):
    use_case.ejecutar(
        id=id,
        probabilidad_cierre_ejecutivo=request.probabilidad_cierre_ejecutivo,
        usuario=usuario
    )

    return {
        'message': 'Probabilidad de cierre del ejecutivo actualizada'
    }


@router.post('/{id}/cambiar-estado', status_code=status.HTTP_200_OK)
def cambiar_estado_manual(
    id: int,
    request: CambiarEstadoManualRequest,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES_PROPIOS')),
    use_case: CambiarEstadoManualUseCase = Depends(get_cambiar_estado_manual_use_case)
):
    use_case.ejecutar(
        id=id,
        codigo_estado_destino=request.codigo_estado_destino,
        observacion=request.observacion,
        usuario=usuario
    )

    return {
        'message': 'Estado de la oportunidad actualizado'
    }


@router.post('/', status_code=status.HTTP_201_CREATED)
def crear_proceso_comercial(
    request: CrearProcesoComercialRequest,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES', 'ADMINISTRAR_PROCESOS_COMERCIALES_PROPIOS')),
    use_case: CrearProcesoComercialUseCase = Depends(get_crear_proceso_comercial_use_case)
):

    proceso = use_case.ejecutar(
        tipo=request.tipo,
        id_prospecto=request.id_prospecto,
        usuario=usuario
    )

    return {
        'message': 'Oportunidad comercial creada',
        'oportunidad': proceso
    }


@router.post('/{id}/solicitudes-cotizacion', status_code=status.HTTP_201_CREATED)
def solicitar_cotizacion(
    id: int,
    request: SolicitudCotizacionRequest,
    usuario: Usuario = Depends(permisos_requeridos('SOLICITAR_COTIZACION')),
    use_case: SolicitarCotizacionUseCase = Depends(get_solicitar_cotizacion_use_case)
):
    use_case.ejecutar(id, request, usuario)

    return {
        'message': 'Solicitud de cotización registrada'
    }


@router.post('/{id}/solicitudes-cotizacion/recotizacion', status_code=status.HTTP_201_CREATED)
def solicitar_recotizacion(
    id: int,
    request: SolicitudCotizacionRequest,
    usuario: Usuario = Depends(permisos_requeridos('SOLICITAR_COTIZACION')),
    use_case: SolicitarRecotizacionUseCase = Depends(get_solicitar_recotizacion_use_case)
):
    if request.motivo_recotizacion is None:
        raise BadRequestException('Debe indicar motivo_recotizacion')

    use_case.ejecutar(
        request=request,
        id_proceso_comercial=id,
        usuario=usuario
    )

    return {
        'message': 'Recotización solicitada'
    }


@router.get('/{id}/solicitudes-cotizacion', status_code=status.HTTP_200_OK)
def obtener_solicitudes(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: ObtenerSolicitudesCotizacionUseCase = Depends(get_obtener_solicitudes_cotizacion_use_case)
):
    solicitudes = use_case.ejecutar(id, usuario)

    return {
        'solicitudes': solicitudes
    }


@router.post('/{id}/alicuota', status_code=status.HTTP_200_OK)
def importar_alicuota_oportunidad(
    id: int,
    request: ImportarAlicuotaOportunidadRequest,
    usuario: Usuario = Depends(permisos_requeridos('SOLICITAR_COTIZACION')),
    use_case: ImportarAlicuotaOportunidadUseCase = Depends(get_importar_alicuota_oportunidad_use_case)
):
    unidades = [
        UnidadAlicuota(
            identificador_unidad=unidad.identificador_unidad,
            prorrateo=unidad.prorrateo,
            fila_origen=unidad.fila_origen
        )
        for unidad in request.unidades
    ]

    use_case.ejecutar(
        id_proceso_comercial=id,
        nombre_excel=request.nombre_excel,
        unidades=unidades,
        usuario=usuario
    )

    return {
        'message': 'Alícuota importada',
        'cantidad': len(unidades)
    }

@router.get('/{id}/alicuota', status_code=status.HTTP_200_OK)
def obtener_alicuota_oportunidad(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: ObtenerAlicuotaOportunidadUseCase = Depends(get_obtener_alicuota_oportunidad_use_case)
):
    nombre_excel, unidades, puede_administrar_alicuota = use_case.ejecutar(id, usuario)

    return {
        'nombre_excel': nombre_excel,
        'unidades': [unidad.to_dict() for unidad in unidades],
        'cantidad': len(unidades),
        'cantidad_descartadas': sum(1 for unidad in unidades if unidad.descartada),
        'puede_administrar_alicuota': puede_administrar_alicuota
    }


@router.patch('/{id}/alicuota/unidades', status_code=status.HTTP_200_OK)
def actualizar_unidades_alicuota(
    id: int,
    request: ActualizarUnidadesAlicuotaRequest,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_ALICUOTAS')),
    use_case: AdministrarUnidadesAlicuotaUseCase = Depends(get_administrar_unidades_alicuota_use_case)
):
    cambios = [
        CambioUnidadAlicuota(
            id_unidad=item.id_unidad,
            descartada=item.descartada if 'descartada' in item.model_fields_set else SIN_CAMBIO,
            monto_asegurado_personalizado=(
                item.monto_asegurado_personalizado
                if 'monto_asegurado_personalizado' in item.model_fields_set
                else SIN_CAMBIO
            ),
        )
        for item in request.unidades
    ]

    unidades = use_case.ejecutar(
        id_proceso_comercial=id,
        cambios=cambios,
        usuario=usuario
    )

    return {
        'message': 'Unidades de la alícuota actualizadas',
        'unidades': [unidad.to_dict() for unidad in unidades],
        'cantidad': len(unidades)
    }


@router.get('/{id}/desglose-reconstruccion', status_code=status.HTTP_200_OK)
def obtener_desglose_reconstruccion_unidades(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: ObtenerDesgloseReconstruccionUnidadesUseCase = Depends(get_obtener_desglose_reconstruccion_unidades_use_case)
):
    total, total_sugerido, unidades = use_case.ejecutar(id, usuario)

    return {
        'desglose_calculado': total is not None,
        'monto_asegurado_total': total,
        'monto_asegurado_sugerido_total': total_sugerido,
        'unidades': [unidad.to_dict() for unidad in unidades],
        'cantidad': len(unidades),
        'cantidad_descartadas': sum(1 for unidad in unidades if unidad.descartada)
    }


@router.get('/{id}/desglose-reconstruccion/excel', status_code=status.HTTP_200_OK)
def descargar_desglose_reconstruccion_unidades(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: GenerarExcelDesgloseReconstruccionUnidadesUseCase = Depends(get_generar_excel_desglose_reconstruccion_unidades_use_case)
):
    ruta, nombre_archivo = use_case.ejecutar(id, usuario)
    carpeta = str(__import__('pathlib').Path(ruta).parent)

    return FileResponse(
        ruta,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        filename=nombre_archivo,
        background=BackgroundTask(eliminar_ruta, carpeta),
    )


@router.get('/{id}/historial-estado', status_code=status.HTTP_200_OK)
def obtener_historial_estado(
    id: int,
    _: Usuario = Depends(permisos_requeridos('ADMINISTRAR_PROCESOS_COMERCIALES')),
    use_case: ObtenerHistorialEstadosProcesoComercialUseCase = Depends(get_obtener_historial_estados_proceso_comercial_use_case)
):
    historial = use_case.ejecutar(id)

    return {
        'historial': [HistorialEstadoJsonAdapter(item).to_json() for item in historial]
    }

@router.post('/{id}/polizas', status_code=status.HTTP_201_CREATED)
def registrar_poliza(
    id: int,
    request: RegistrarPolizaAProcesoComercialRequest,
    usuario: Usuario = Depends(permisos_requeridos('CARGAR_POLIZAS_PROPIAS', 'CARGAR_POLIZAS_GLOBAL')),
    use_case_registrar_poliza: RegistrarPolizaAProcesoComercialUseCase = Depends(get_registrar_poliza_a_proceso_comercial_use_case)
):
    use_case_registrar_poliza.ejecutar(
        id_proceso_comercial=id,
        numero_poliza=request.numero_poliza,
        tipo=request.tipo,
        id_company=request.id_company,
        prima_neta=request.prima_neta,
        comision_corredora_pct=request.comision_corredora_pct,
        fecha_emision=parsear_fecha_sin_hora(request.fecha_emision) if request.fecha_emision is not None else None,
        inicio_vigencia=parsear_fecha_sin_hora(request.inicio_vigencia) if request.inicio_vigencia is not None else None,
        fin_vigencia=parsear_fecha_sin_hora(request.fin_vigencia) if request.fin_vigencia is not None else None,
        usuario=usuario
    )

    return {
        'message': f'Póliza {request.numero_poliza} registrada'
    }