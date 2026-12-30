import base64
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.aplicacion.evaluacion_proyectos.use_cases.armar_estudio_comercial_condominio import ArmarEstudioComercialCondominioUseCase
from app.aplicacion.evaluacion_proyectos.use_cases.armar_estudio_unidades import ArmarEstudioUnidadesUseCase
from app.aplicacion.evaluacion_proyectos.use_cases.generar_desglose_unidades import GenerarDesgloseUnidadesUseCase
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.lib.limpieza_archivos import eliminar_ruta, eliminar_rutas
from app.infraestructura.lib.nombre_archivo import etiqueta_tipo_seguro, sanear_nombre_archivo
from app.presentacion.api.auth.dependencias.permisos_requeridos import permisos_requeridos
from app.presentacion.api.estudio_comercial.deps import (
    get_armar_estudio_comercial_use_case,
    get_armar_estudio_unidades_use_case,
    get_generar_desglose_unidades_use_case,
)
from app.presentacion.api.estudio_comercial.dto.armar_estudio_comercial_request import ArmarEstudioComercialRequest
from app.presentacion.api.estudio_comercial.dto.generar_documentos_unidades_request import GenerarDocumentosUnidadesRequest

router = APIRouter(prefix='/estudio-comercial', tags=['Estudio Comercial'])


@router.post('/', status_code = status.HTTP_201_CREATED)
def armar_estudio_comercial(
    request: ArmarEstudioComercialRequest,
    usuario: Usuario = Depends(permisos_requeridos('ARMAR_ESTUDIO_COMERCIAL')),
    use_case: ArmarEstudioComercialCondominioUseCase = Depends(get_armar_estudio_comercial_use_case)
):
    ruta_archivo, nombre_archivo = use_case.ejecutar(
        id_proceso_comercial=request.id_proceso_comercial,
        monto_asegurado_actual=request.monto_asegurado_actual,
        con_monto_sugerido=request.con_monto_sugerido,
        infraseguro_primer_ejemplo=request.infraseguro_primer_ejemplo,
        infraseguro_segundo_ejemplo=request.infraseguro_segundo_ejemplo,
        cantidad_cuotas=request.cantidad_cuotas,
        ids_cotizacion=request.ids_cotizacion,
        secciones=request.secciones,
        valor_uf=request.valor_uf,
        usuario=usuario
    )

    try:
        with open(ruta_archivo, 'rb') as f:
            archivo_bytes = f.read()
        archivo_base64 = base64.b64encode(archivo_bytes).decode('utf-8')
    finally:
        # El archivo se genera solo para devolverlo en la respuesta.
        eliminar_ruta(Path(ruta_archivo).parent)

    return {
        'archivo_base64': archivo_base64,
        'nombre_archivo': nombre_archivo,
    }


@router.post('/unidades/documentos', status_code = status.HTTP_200_OK)
def generar_documentos_unidades(
    request: GenerarDocumentosUnidadesRequest,
    usuario: Usuario = Depends(permisos_requeridos('ARMAR_ESTUDIO_COMERCIAL')),
    armar_estudio_use_case: ArmarEstudioUnidadesUseCase = Depends(get_armar_estudio_unidades_use_case),
    generar_desglose_use_case: GenerarDesgloseUnidadesUseCase = Depends(get_generar_desglose_unidades_use_case),
):
    escenarios = armar_estudio_use_case.ejecutar(
        id_proceso_comercial=request.id_proceso_comercial,
        ids_cotizacion=request.ids_cotizacion,
        cantidad_cuotas=request.cantidad_cuotas,
        valor_uf=request.valor_uf,
        tipo_seguro=request.tipo_seguro,
        usar_monto_sugerido=request.usar_monto_sugerido,
        usar_monto_personalizado=request.usar_monto_personalizado,
        montos_ejemplo=request.montos_ejemplo,
        usuario=usuario,
    )

    rutas_pptx = armar_estudio_use_case.generar_archivos_pptx(
        escenarios=escenarios,
        valor_uf=request.valor_uf,
        cantidad_cuotas=request.cantidad_cuotas,
    )

    ruta_desglose = generar_desglose_use_case.ejecutar(
        id_solicitud=request.id_solicitud,
        ids_cotizacion=request.ids_cotizacion,
        cantidad_cuotas=request.cantidad_cuotas,
        valor_uf=request.valor_uf,
        tipo_seguro=request.tipo_seguro,
        usar_monto_sugerido=request.usar_monto_sugerido,
        usar_monto_personalizado=request.usar_monto_personalizado,
        montos_ejemplo=request.montos_ejemplo,
        rut_usuario=usuario.rut
    )

    nombre_condominio = (
        escenarios[0].resultado.nombre_condominio.strip()
        if escenarios and escenarios[0].resultado.nombre_condominio
        else ''
    )
    tipo_seguro = etiqueta_tipo_seguro(request.tipo_seguro)
    nombre_base = sanear_nombre_archivo(
        f'Documentos Unidades {nombre_condominio} - Seguro {tipo_seguro}'.strip(),
        fallback=f'documentos_unidades_solicitud_{request.id_solicitud}',
    )

    nombre_zip = f'{nombre_base}.zip'
    carpeta_salida = Path(tempfile.mkdtemp(prefix='documentos_unidades_'))
    ruta_zip = carpeta_salida / nombre_zip

    with zipfile.ZipFile(ruta_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for indice, (ruta_pptx, escenario) in enumerate(zip(rutas_pptx, escenarios), start=1):
            etiqueta = sanear_nombre_archivo(escenario.etiqueta, fallback=f'Escenario {indice}')
            nombre_pptx = sanear_nombre_archivo(
                f'Estudio Unidades {nombre_condominio} - {etiqueta} - Seguro {tipo_seguro}',
                fallback=Path(ruta_pptx).stem,
            )
            zf.write(ruta_pptx, arcname=f'estudio/{nombre_pptx}.pptx')

        ruta_desglose_path = Path(ruta_desglose)
        nombre_desglose = sanear_nombre_archivo(
            f'Desglose Unidades {nombre_condominio} - Seguro {tipo_seguro}',
            fallback=ruta_desglose_path.stem,
        )
        zf.write(ruta_desglose_path, arcname=f'desglose/{nombre_desglose}.xlsx')

    carpeta_pptx = Path(rutas_pptx[0]).parent if rutas_pptx else None
    rutas_a_limpiar = [carpeta_salida, Path(ruta_desglose).parent]
    if carpeta_pptx is not None:
        rutas_a_limpiar.append(carpeta_pptx)

    return FileResponse(
        str(ruta_zip),
        media_type='application/zip',
        filename=nombre_zip,
        background=BackgroundTask(eliminar_rutas, *rutas_a_limpiar),
    )
