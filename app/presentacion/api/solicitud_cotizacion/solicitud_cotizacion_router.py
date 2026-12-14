import json
import math
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from app.aplicacion.cotizacion.dto.datos_opcion_cotizacion import DatosOpcionCotizacion
from app.aplicacion.cotizacion.use_cases.actualizar_cotizacion import ActualizarCotizacionUseCase
from app.aplicacion.cotizacion.use_cases.eliminar_cotizacion import EliminarCotizacionUseCase
from app.aplicacion.cotizacion.use_cases.obtener_cotizaciones_por_solicitud import ObtenerCotizacionesPorSolicitudUseCase
from app.aplicacion.cotizacion.use_cases.registrar_cotizacion_a_solicitud import RegistrarCotizacionASolicitudUseCase
from app.aplicacion.evaluacion_proyectos.use_cases.listar_estudios_comerciales import ListarEstudiosComercialesUseCase
from app.aplicacion.evaluacion_proyectos.use_cases.subir_estudio_comercial import SubirEstudioComercialUseCase
from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.aplicacion.solicitud_cotizacion.dto.filtro_panel_cotizaciones import FiltroPanelCotizaciones
from app.aplicacion.solicitud_cotizacion.dto.filtro_solicitudes_cotizacion import FiltroSolicitudesCotizacion
from app.aplicacion.solicitud_cotizacion.use_cases.eliminar_solicitud_cotizacion import EliminarSolicitudCotizacionUseCase
from app.aplicacion.solicitud_cotizacion.use_cases.obtener_detalle_solicitud import ObtenerDetalleSolicitudUseCase
from app.aplicacion.solicitud_cotizacion.use_cases.obtener_panel_cotizaciones import ObtenerPanelCotizacionesUseCase
from app.aplicacion.solicitud_cotizacion.use_cases.obtener_resumen_solicitudes_cotizacion_activas import ObtenerResumenSolicitudesCotizacionActivasUseCase
from app.core.archivos import TAMANO_MAXIMO_ARCHIVO
from app.dominio.cotizacion.repositorio_cotizaciones import RepositorioCotizaciones
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.cotizacion.adaptadores.cotizacion_json_adapter import CotizacionJsonAdapter
from app.presentacion.api.auth.dependencias.permisos_requeridos import permisos_requeridos
from app.presentacion.api.cotizacion.dto.cotizacion_json import OpcionCotizacionRequest
from app.presentacion.api.cotizacion.dependencias.deps import (
    get_actualizar_cotizacion_use_case,
    get_eliminar_cotizacion_use_case,
    get_listar_estudios_comerciales_use_case,
    get_obtener_cotizaciones_por_solicitud_use_case,
    get_registrar_cotizacion_a_solicitud_use_case,
    get_repositorio_cotizaciones,
    get_subir_estudio_comercial_use_case,
)
from app.presentacion.api.estudio_comercial.deps import get_repositorio_estudios
from app.presentacion.api.exceptions.bad_request_exception import BadRequestException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.presentacion.api.solicitud_cotizacion.dependencias.deps import get_authorization_service, get_eliminar_solicitud_cotizacion_use_case, get_obtener_detalle_solicitud_use_case, get_obtener_panel_cotizaciones_use_case, get_obtener_resumen_solicitudes_cotizacion_activas_use_case
from app.presentacion.api.usuario.lib.usuario_tiene_permiso import usuario_tiene_permiso
from app.dominio.estudio_comercial.estudio_comercial_condominio.repositorio_estudios_comerciales import RepositorioEstudiosComerciales


router = APIRouter(prefix='/solicitudes-cotizacion', tags=['SolicitudesCotizacion'])


def _parsear_opciones(opciones: str) -> list[DatosOpcionCotizacion]:
    """Convierte el campo `opciones` (JSON) en las opciones de cobertura.

    Valida la forma de cada opción y el modo de cotización (tasa o prima).
    La regla de tipos según el tipo de solicitud la valida la capa de
    aplicación, porque necesita la solicitud.
    """

    try:
        crudas = json.loads(opciones)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail='El campo opciones debe ser un JSON válido')

    if not isinstance(crudas, list) or not crudas:
        raise HTTPException(status_code=400, detail='Debe enviar al menos una opción de cobertura')

    datos_opciones: list[DatosOpcionCotizacion] = []

    for cruda in crudas:
        try:
            opcion = OpcionCotizacionRequest(**cruda)
        except (ValidationError, TypeError):
            raise HTTPException(status_code=400, detail='La forma de una opción de cobertura no es válida')

        if opcion.modo == 'tasa':
            if opcion.tasa_afecta is None or opcion.tasa_excenta is None or opcion.tasa_politica is None:
                raise HTTPException(
                    status_code=400,
                    detail=f'La opción {opcion.tipo_cobertura} en modo "tasa" requiere tasa_afecta, tasa_excenta y tasa_politica',
                )
        elif opcion.modo == 'prima':
            if opcion.prima_afecta is None or opcion.prima_excenta is None:
                raise HTTPException(
                    status_code=400,
                    detail=f'La opción {opcion.tipo_cobertura} en modo "prima" requiere prima_afecta y prima_excenta',
                )
        else:
            raise HTTPException(status_code=400, detail='El modo debe ser "tasa" o "prima"')

        datos_opciones.append(
            DatosOpcionCotizacion(
                tipo_cobertura=opcion.tipo_cobertura,
                modo=opcion.modo,
                tasa_afecta=opcion.tasa_afecta or 0.0,
                tasa_excenta=opcion.tasa_excenta or 0.0,
                tasa_politica=opcion.tasa_politica or 0.0,
                prima_afecta=opcion.prima_afecta or 0.0,
                prima_excenta=opcion.prima_excenta or 0.0,
                asistencia_afecta=opcion.asistencia_afecta,
                asistencia_excenta=opcion.asistencia_excenta,
            )
        )

    return datos_opciones

@router.get('/', status_code=status.HTTP_200_OK)
def obtener_solicitudes(
    texto_busqueda: str | None = Query(None),
    estado: str | None = Query(None),
    prioridad: str | None = Query(None),
    rut_usuario: str | None = Query(None),
    pagina: int = Query(1, ge=1),
    tamano_pagina: int = Query(10, ge=1, le=100),
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: ObtenerResumenSolicitudesCotizacionActivasUseCase = Depends(get_obtener_resumen_solicitudes_cotizacion_activas_use_case)
):
    puede_ver_todas = usuario_tiene_permiso('VER_SOLICITUDES_COTIZACION_GLOBAL', usuario)
    rut_scoping = None if puede_ver_todas else usuario.rut

    filtro = FiltroSolicitudesCotizacion(
        texto_busqueda=texto_busqueda,
        estado=estado,
        prioridad=prioridad,
        rut_usuario=rut_usuario,
        pagina=pagina,
        tamano_pagina=tamano_pagina,
    )
    listado = use_case.ejecutar(rut_scoping, filtro)

    total_paginas = math.ceil(listado.total / tamano_pagina) if listado.total > 0 else 1

    return {
        'data': listado.solicitudes,
        'contadores': {
            'informacion_incompleta': listado.contadores.informacion_incompleta,
            'listas_para_cotizar': listado.contadores.listas_para_cotizar,
            'cotizaciones_emitidas': listado.contadores.cotizaciones_emitidas,
            'estudios_emitidos': listado.contadores.estudios_emitidos,
        },
        'total': listado.total,
        'pagina': pagina,
        'tamano_pagina': tamano_pagina,
        'total_paginas': total_paginas,
    }


@router.get('/panel-estudios', status_code=status.HTTP_200_OK)
def obtener_panel_cotizaciones(
    texto_busqueda: str | None = Query(None),
    estado: str | None = Query(None),
    prioridad: str | None = Query(None),
    rut_ejecutivo: str | None = Query(None),
    pagina: int = Query(1, ge=1),
    tamano_pagina: int = Query(10, ge=1, le=100),
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: ObtenerPanelCotizacionesUseCase = Depends(get_obtener_panel_cotizaciones_use_case)
):
    puede_ver_todas = usuario_tiene_permiso('VER_SOLICITUDES_COTIZACION_GLOBAL', usuario)
    rut_scoping = None if puede_ver_todas else usuario.rut

    filtro = FiltroPanelCotizaciones(
        texto_busqueda=texto_busqueda,
        estado=estado,
        prioridad=prioridad,
        rut_ejecutivo=rut_ejecutivo,
        pagina=pagina,
        tamano_pagina=tamano_pagina,
    )
    listado = use_case.ejecutar(rut_scoping, filtro)

    total_paginas = math.ceil(listado.total / tamano_pagina) if listado.total > 0 else 1

    return {
        'data': listado.filas,
        'contadores': {
            'cotizaciones_vigentes': listado.contadores.cotizaciones_vigentes,
            'cotizaciones_por_vencer': listado.contadores.cotizaciones_por_vencer,
            'cotizaciones_vencidas': listado.contadores.cotizaciones_vencidas,
            'estudios_pendientes': listado.contadores.estudios_pendientes,
            'estudios_emitidos': listado.contadores.estudios_emitidos,
        },
        'total': listado.total,
        'pagina': pagina,
        'tamano_pagina': tamano_pagina,
        'total_paginas': total_paginas,
    }

@router.get('/{id}', status_code=status.HTTP_200_OK)
def obtener_detalle_solicitud(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_SOLICITUDES_COTIZACION_PROPIAS', 'VER_SOLICITUDES_COTIZACION_GLOBAL')),
    use_case: ObtenerDetalleSolicitudUseCase = Depends(get_obtener_detalle_solicitud_use_case)
):
    solicitud = use_case.ejecutar(id, usuario)

    return {
        'solicitud': solicitud
    }


@router.delete('/{id}', status_code=status.HTTP_200_OK)
def eliminar_solicitud_cotizacion(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('ELIMINAR_SOLICITUD_COTIZACION')),
    use_case: EliminarSolicitudCotizacionUseCase = Depends(get_eliminar_solicitud_cotizacion_use_case)
):
    use_case.ejecutar(
        id_solicitud=id,
        rut_usuario=usuario.rut,
    )

    return {
        'message': 'Solicitud de cotización eliminada'
    }


@router.get('/{id}/cotizaciones', status_code=status.HTTP_200_OK)
def obtener_cotizaciones_por_solicitud(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_COTIZACIONES_GLOBAL', 'VER_COTIZACIONES_PROPIAS')),
    use_case: ObtenerCotizacionesPorSolicitudUseCase = Depends(get_obtener_cotizaciones_por_solicitud_use_case)
):
    rut_usuario = usuario.rut if not usuario_tiene_permiso('VER_COTIZACIONES_GLOBAL', usuario) else None
    cotizaciones = use_case.ejecutar(id, usuario)

    return {
        'cotizaciones': [CotizacionJsonAdapter(cotizacion).to_cotizacion_json() for cotizacion in cotizaciones]
    } 


@router.get('/{id}/cotizaciones/{id_cotizacion}/archivo', status_code=status.HTTP_200_OK)
def descargar_archivo_cotizacion(
    id: int,
    id_cotizacion: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_COTIZACIONES_GLOBAL', 'VER_COTIZACIONES_PROPIAS')),
    authorization_service: AuthorizationService = Depends(get_authorization_service),
    repositorio: RepositorioCotizaciones = Depends(get_repositorio_cotizaciones)
):
    if not authorization_service.usuario_puede_ver_cotizaciones(usuario, id):
        raise UsuarioNoAutorizadoException

    cotizacion = repositorio.obtener_por_id(id_cotizacion)
    if cotizacion is None or not repositorio.cotizacion_pertenece_a_solicitud(cotizacion, id):
        raise HTTPException(status_code=404, detail='Cotización no encontrada')

    if cotizacion.nombre_archivo is None:
        raise HTTPException(status_code=404, detail='Archivo no encontrado')

    ruta = os.path.join(CotizacionJsonAdapter.RUTA_BASE, cotizacion.nombre_archivo)
    if not os.path.exists(ruta):
        raise HTTPException(status_code=404, detail='Archivo no encontrado')

    return FileResponse(ruta, media_type='application/pdf', filename=cotizacion.nombre_archivo)


@router.post('/{id}/cotizaciones', status_code=status.HTTP_201_CREATED)
def registrar_cotizacion_a_solicitud(
    id: int,
    monto_total_asegurado: float = Form(...),
    opciones: str = Form(...),
    id_company: int = Form(...),
    fecha_emision: str = Form(...),
    fecha_vencimiento: str = Form(...),
    archivo: UploadFile | None = File(None),
    usuario: Usuario = Depends(permisos_requeridos('CARGAR_COTIZACIONES')),
    use_case: RegistrarCotizacionASolicitudUseCase = Depends(get_registrar_cotizacion_a_solicitud_use_case)
):
    datos_opciones = _parsear_opciones(opciones)

    nombre_archivo = None
    contenido_archivo = None

    if archivo is not None:
        if archivo.content_type != 'application/pdf':
            raise HTTPException(status_code=400, detail='Solo se permiten archivos PDF')

        contenido_archivo = archivo.file.read()

        if len(contenido_archivo) > TAMANO_MAXIMO_ARCHIVO:
            raise HTTPException(status_code=400, detail='El archivo excede el tamaño máximo de 25 MB')

    use_case.ejecutar(
        rut_usuario=usuario.rut,
        id_solicitud=id,
        monto_total_asegurado=monto_total_asegurado,
        id_company=id_company,
        fecha_emision=fecha_emision,
        fecha_vencimiento=fecha_vencimiento,
        opciones=datos_opciones,
        contenido_archivo=contenido_archivo,
    )

    return {
        'message': 'Cotización registrada'
    }


@router.put('/{id_solicitud}/cotizaciones/{id_cotizacion}', status_code=status.HTTP_200_OK)
def actualizar_cotizacion(
    id_solicitud: int,
    id_cotizacion: int,
    monto_total_asegurado: float = Form(...),
    opciones: str = Form(...),
    id_company: int = Form(...),
    fecha_emision: str = Form(...),
    fecha_vencimiento: str = Form(...),
    archivo: UploadFile | None = File(None),
    eliminar_archivo: str = Form('false'),
    usuario: Usuario = Depends(permisos_requeridos('ACTUALIZAR_COTIZACION')),
    use_case: ActualizarCotizacionUseCase = Depends(get_actualizar_cotizacion_use_case)
):
    datos_opciones = _parsear_opciones(opciones)

    contenido_archivo = None

    if archivo is not None:
        if archivo.content_type != 'application/pdf':
            raise HTTPException(status_code=400, detail='Solo se permiten archivos PDF')

        contenido_archivo = archivo.file.read()

        if len(contenido_archivo) > TAMANO_MAXIMO_ARCHIVO:
            raise HTTPException(status_code=400, detail='El archivo excede el tamaño máximo de 25 MB')

    use_case.ejecutar(
        id_cotizacion=id_cotizacion,
        id_solicitud=id_solicitud,
        rut_usuario=usuario.rut,
        monto_total_asegurado=monto_total_asegurado,
        id_company=id_company,
        fecha_emision=fecha_emision,
        fecha_vencimiento=fecha_vencimiento,
        opciones=datos_opciones,
        contenido_archivo=contenido_archivo,
        eliminar_archivo=eliminar_archivo.lower() == 'true',
    )

    return {
        'message': 'Cotización actualizada'
    }


@router.delete('/{id_solicitud}/cotizaciones/{id_cotizacion}', status_code=status.HTTP_200_OK)
def eliminar_cotizacion(
    id_solicitud: int,
    id_cotizacion: int,
    usuario: Usuario = Depends(permisos_requeridos('ELIMINAR_COTIZACION')),
    use_case: EliminarCotizacionUseCase = Depends(get_eliminar_cotizacion_use_case)
):
    use_case.ejecutar(
        id_cotizacion=id_cotizacion,
        id_solicitud=id_solicitud,
        rut_usuario=usuario.rut,
    )

    return {
        'message': 'Cotización eliminada'
    }


@router.post('/{id}/estudios-comerciales', status_code=status.HTTP_201_CREATED)
def subir_estudio_comercial(
    id: int,
    archivo: UploadFile = File(...),
    usuario = Depends(permisos_requeridos('SUBIR_ESTUDIO_COMERCIAL')),
    use_case: SubirEstudioComercialUseCase = Depends(get_subir_estudio_comercial_use_case)
):
    if archivo.content_type != 'application/pdf':
        raise BadRequestException('Solo se permiten archivos PDF')

    contenido = archivo.file.read()

    if len(contenido) > TAMANO_MAXIMO_ARCHIVO:
        raise BadRequestException('El archivo excede el tamaño máximo de 25 MB')

    # La validación leyó el stream completo; hay que rebobinarlo para que el
    # use case pueda escribirlo sin recibir un archivo vacío.
    archivo.file.seek(0)
    contenido_archivo = archivo.file.read()

    id_estudio, nombre_unico = use_case.ejecutar(contenido_archivo=contenido_archivo, id_solicitud=id, usuario=usuario)

    return {
        'id': id_estudio,
        'id_solicitud': id,
        'nombre_archivo': nombre_unico,
        'mensaje': 'Estudio comercial subido correctamente',
    }


@router.get('/{id}/estudios-comerciales', status_code=status.HTTP_200_OK)
def listar_estudios_comerciales(
    id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_ESTUDIOS_COMERCIALES_PROPIOS', 'VER_ESTUDIOS_COMERCIALES_TODOS')),
    use_case: ListarEstudiosComercialesUseCase = Depends(get_listar_estudios_comerciales_use_case),
):
    estudios = use_case.ejecutar(id_solicitud=id, usuario=usuario)

    return estudios


@router.get('/{id}/estudios-comerciales/{estudio_id}/archivo', status_code=status.HTTP_200_OK)
def descargar_archivo_estudio(
    id: int,
    estudio_id: int,
    usuario: Usuario = Depends(permisos_requeridos('VER_ESTUDIOS_COMERCIALES_PROPIOS', 'VER_ESTUDIOS_COMERCIALES_TODOS')),
    authorization_service: AuthorizationService = Depends(get_authorization_service),
    repositorio: RepositorioEstudiosComerciales = Depends(get_repositorio_estudios)
):
    if not authorization_service.usuario_puede_descargar_estudio_comercial(usuario, id):
        raise UsuarioNoAutorizadoException

    estudios = repositorio.listar_por_id_solicitud(id)
    estudio = next((e for e in estudios if e.id == estudio_id), None)
    if estudio is None or estudio.nombre_archivo is None:
        raise HTTPException(status_code=404, detail='Estudio no encontrado')

    ruta = f'documentos/estudios_finales/{estudio.nombre_archivo}'
    if not os.path.exists(ruta):
        raise HTTPException(status_code=404, detail='Archivo no encontrado')

    return FileResponse(ruta, media_type='application/pdf', filename=estudio.nombre_archivo)