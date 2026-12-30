from docxtpl import DocxTemplate, InlineImage, RichText
from docx.shared import Mm
from pathlib import Path
from datetime import datetime, timezone

from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.repositorio_cotizaciones import RepositorioCotizaciones
from app.dominio.estudio_comercial.seccion_estudio_comercial.seccion_estudio_comercial import SeccionEstudioComercial
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.proceso_comercial.repositorio_procesos_comerciales import RepositorioProcesosComerciales
from app.dominio.solicitud_cotizacion.repositorio_solicitudes_cotizacion import RepositorioSolicitudesCotizacion
from app.dominio.usuario.usuario import Usuario
from app.dominio.estudio_comercial.detalle_estudio_comercial.detalle_estudio_comercial import DetalleEstudioComercial
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.cotizacion.servicio_calculo_primas import ServicioCalculoPrimas
from app.dominio.cotizacion.servicio_calculo_valor_cuota import ServicioCalculoValorCuota
from app.dominio.prospecto.repositorio_prospectos import RepositorioProspectos
from app.dominio.prospecto.prospecto_condominio.servicio_calculo_reconstruccion import ServicioCalculoReconstruccion
from app.infraestructura.lib.convertir_numero_a_formato_chileno import convertir_numero_a_formato_chileno
from app.infraestructura.lib.nombre_archivo import sanear_nombre_archivo
from app.presentacion.api.estudio_comercial.dto.seccion_estudio_comercial_request import SeccionEstudioComercialRequest


ORDEN_COBERTURA_ESTUDIO = {
    'incendio': 0,
    'incendio_sismo': 1,
    'general': 2,
}

ETIQUETA_COBERTURA_ESTUDIO = {
    'incendio': 'Sólo incendio',
    'incendio_sismo': 'Incendio + Sismo',
    'general': '',
}


class ArmarEstudioComercialCondominioUseCase:

    def __init__(
        self,
        authorization_service: AuthorizationService,
        repositorio_prospectos: RepositorioProspectos,
        repositorio_company_seguros: RepositorioCompanySeguros,
        repositorio_cotizaciones: RepositorioCotizaciones,
        repositorio_procesos_comerciales: RepositorioProcesosComerciales,
        repositorio_solicitudes_cotizacion: RepositorioSolicitudesCotizacion
    ):
        self.authorization_service = authorization_service
        self.repositorio_prospectos = repositorio_prospectos
        self.repositorio_company_seguros = repositorio_company_seguros
        self.repositorio_cotizaciones = repositorio_cotizaciones
        self.repositorio_procesos_comerciales = repositorio_procesos_comerciales
        self.repositorio_solicitudes_cotizacion = repositorio_solicitudes_cotizacion
        self.datos_plantilla: dict[str, object] = {}
        self.doc = DocxTemplate('app/infraestructura/templates/Plantilla Estudio Condominio.docx')

    def ejecutar(
        self,
        id_proceso_comercial: int,
        monto_asegurado_actual: float | None,
        con_monto_sugerido: bool,
        infraseguro_primer_ejemplo: float | None,
        infraseguro_segundo_ejemplo: float | None,
        cantidad_cuotas: int,
        ids_cotizacion: list[int],
        secciones: list[SeccionEstudioComercialRequest] | None,
        valor_uf: float,
        usuario: Usuario
    ) -> str:

        if len(ids_cotizacion) == 0:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio sin cotizaciones')

        proceso = self.repositorio_procesos_comerciales.buscar(id_proceso_comercial)

        if not proceso:
            raise RecursoNoEncontradoException('Oportunidad no encontrada')

        if proceso.cerrado:
            raise ConflictoEnAccionException('No se puede armar un estudio de una oportunidad cerrada')

        prospecto = self.repositorio_prospectos.buscar_prospecto_condominio(proceso.id_prospecto)

        if not prospecto or prospecto.id is None:
            raise RecursoNoEncontradoException('Prospecto no encontrado')
        
        if not self.authorization_service.usuario_puede_crear_estudio_comercial(usuario.rut, prospecto.id):
            raise UsuarioNoAutorizadoException

        if prospecto.year_construccion is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, falta el año de construcción del condominio')

        if prospecto.metros_cuadrados is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, faltan los metros cuadrados')
        
        if prospecto.cantidad_departamentos is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, falta la cantidad de unidades')
        
        if prospecto.porcentaje_espacios_comunes is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, falta el porcentaje de espacios comunes')

        if prospecto.uf_por_metro_cuadrado is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, falta el valor de la UF / m²')

        if prospecto.porcentaje_depreciacion is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, falta el porcentaje de depreciación')

        if prospecto.condominio_vertical is None:
            raise ConflictoEnAccionException('No se puede armar el estudio del condominio con datos incompletos, falta determinar si el condominio es vertical u horizontal')

        es_unidades = proceso.producto.codigo == 'unidades'

        cotizaciones = self.__buscar_cotizaciones(ids_cotizacion, proceso.id)

        rt = RichText()
        rt.add('\f')

        self.datos_plantilla = {
            'nombre_administrador': prospecto.administrador.nombre_administrador if prospecto.administrador else '',
            'nombre_condominio': prospecto.nombre_riesgo.upper() if prospecto.nombre_riesgo else '',
            'metros_cuadrados': convertir_numero_a_formato_chileno(prospecto.metros_cuadrados),
            'year_construccion': prospecto.year_construccion,
            'cantidad_unidades': prospecto.cantidad_departamentos,
            'direccion': prospecto.direccion,
            'comuna': prospecto.comuna,
            'uf_por_metro_cuadrado': convertir_numero_a_formato_chileno(prospecto.uf_por_metro_cuadrado),
            'porcentaje_depreciacion': round(prospecto.porcentaje_depreciacion * 100),
            'porcentaje_espacios_comunes': round(prospecto.porcentaje_espacios_comunes * 100),
            'condominio_vertical': prospecto.condominio_vertical,
            'tipo_estudio': 'unidades' if es_unidades else 'espacios_comunes',
            'cantidad_cuotas': cantidad_cuotas,
            'year_actual': datetime.now(tz=timezone.utc).year,
            'page_break': rt
        }

        ruta_docx = self.__armar_estudio(
            id_prospecto=prospecto.id,
            monto_asegurado_actual=monto_asegurado_actual,
            infraseguro_primer_ejemplo=infraseguro_primer_ejemplo,
            infraseguro_segundo_ejemplo=infraseguro_segundo_ejemplo,
            metros_cuadrados_construidos=prospecto.metros_cuadrados,
            valor_uf_por_metro_cuadrado=prospecto.uf_por_metro_cuadrado,
            porcentaje_depreciacion=prospecto.porcentaje_depreciacion,
            cantidad_cuotas=cantidad_cuotas,
            porcentaje_bienes_espacios_comunes=prospecto.porcentaje_espacios_comunes,
            cotizaciones=cotizaciones,
            secciones=secciones,
            valor_uf=valor_uf,
            con_monto_sugerido=con_monto_sugerido,
            cantidad_unidades=prospecto.cantidad_departamentos,
            es_unidades=es_unidades
        )

        nombre_condominio = (prospecto.nombre_riesgo or '').strip()
        tipo = 'Unidades' if es_unidades else 'Espacios Comunes'
        nombre_descarga = sanear_nombre_archivo(
            f'Estudio {tipo} {nombre_condominio}'.strip(),
            fallback=f'estudio_comercial_{id_proceso_comercial}',
        )

        return str(ruta_docx), f'{nombre_descarga}.docx'

    def __buscar_cotizaciones(
        self, ids_cotizacion: list[int], id_proceso_comercial: int
    ) -> list[Cotizacion]:
        """Carga las cotizaciones del body validando que cada una pertenezca a una
        de las solicitudes de la oportunidad (evita filtrar cotizaciones ajenas al .docx)."""

        solicitudes = self.repositorio_solicitudes_cotizacion.obtener_solicitudes(id_proceso_comercial)
        ids_solicitud = [solicitud.id for solicitud in solicitudes if solicitud.id is not None]

        cotizaciones: list[Cotizacion] = []

        for id_cotizacion in ids_cotizacion:
            cotizacion = self.repositorio_cotizaciones.obtener_por_id(id_cotizacion)

            if cotizacion is None:
                raise RecursoNoEncontradoException(f'Cotización {id_cotizacion} no encontrada')

            if not any(
                self.repositorio_cotizaciones.cotizacion_pertenece_a_solicitud(cotizacion, id_solicitud)
                for id_solicitud in ids_solicitud
            ):
                raise ConflictoEnAccionException(
                    f'La cotización {id_cotizacion} no pertenece a la oportunidad {id_proceso_comercial}'
                )

            cotizaciones.append(cotizacion)

        return cotizaciones

    def __armar_estudio(
        self,
        id_prospecto: int,
        monto_asegurado_actual: float | None,
        infraseguro_primer_ejemplo: float | None,
        infraseguro_segundo_ejemplo: float | None,
        metros_cuadrados_construidos: float,
        valor_uf_por_metro_cuadrado: float,
        porcentaje_depreciacion: float,
        cantidad_cuotas: int,
        porcentaje_bienes_espacios_comunes: float,
        cotizaciones: list[Cotizacion],
        valor_uf: float,
        secciones: list[SeccionEstudioComercialRequest] | None,
        con_monto_sugerido: bool,
        cantidad_unidades: int,
        es_unidades: bool

    ) -> str:
        
        valor_total_reconstruccion_iva = ServicioCalculoReconstruccion.calcular_valor_reconstruccion(
            metros_cuadrados_construidos, valor_uf_por_metro_cuadrado
        )
        valor_total_reconstruccion_depreciacion_iva = ServicioCalculoReconstruccion.calcular_valor_reconstruccion_depreciacion(
            valor_total_reconstruccion_iva, porcentaje_depreciacion
        )

        if not es_unidades:
            monto_asegurado_sugerido = ServicioCalculoReconstruccion.calcular_valor_espacio_comun(
                valor_total_reconstruccion_depreciacion_iva, porcentaje_bienes_espacios_comunes
            )
        else:
            monto_asegurado_sugerido = ServicioCalculoReconstruccion.calcular_valor_unidades(valor_total_reconstruccion_iva)

        self.datos_plantilla.update({
            'valor_reconstruccion': convertir_numero_a_formato_chileno(valor_total_reconstruccion_iva),
            'valor_reconstruccion_depreciacion': convertir_numero_a_formato_chileno(valor_total_reconstruccion_depreciacion_iva),
            'monto_asegurado_sugerido': convertir_numero_a_formato_chileno(monto_asegurado_sugerido),
            'monto_asegurado_ejemplo_50': convertir_numero_a_formato_chileno(monto_asegurado_sugerido * 0.5, decimales=0),
            'con_monto_sugerido': con_monto_sugerido
        })

        if secciones is not None:
            self.__armar_secciones_estudio(secciones, cotizaciones, cantidad_cuotas, valor_uf)
        else:
            self.datos_plantilla['secciones'] = None
            self.__armar_estudio_sin_secciones(
                cotizaciones=cotizaciones,
                monto_asegurado_actual=monto_asegurado_actual,
                monto_asegurado_sugerido=monto_asegurado_sugerido,
                infraseguro_primer_ejemplo=infraseguro_primer_ejemplo,
                infraseguro_segundo_ejemplo=infraseguro_segundo_ejemplo,
                cantidad_cuotas=cantidad_cuotas,
                valor_uf=valor_uf,
                cantidad_unidades=cantidad_unidades
            )

        nombre_estudio = f'estudio_comercial_condominio_id_{id_prospecto}'

        carpeta_estudio = Path( f'documentos/estudios/{nombre_estudio}')

        # crea toda la ruta si no existe
        carpeta_estudio.mkdir(parents=True, exist_ok=True)

        ruta_docx = carpeta_estudio / f'{nombre_estudio}.docx'

        self.doc.render(self.datos_plantilla)

        self.doc.save(ruta_docx)

        return str(ruta_docx)
    

    def __armar_secciones_estudio(
        self,
        secciones: list[SeccionEstudioComercialRequest],
        cotizaciones: list[Cotizacion],
        cantidad_cuotas: int,
        valor_uf: float
    ):
        secciones_estudio: list[SeccionEstudioComercial] = []

        for seccion in secciones:
            grupos_detalles: list[dict[str, object]] = []

            for tipo_cobertura in ORDEN_COBERTURA_ESTUDIO:
                detalles_grupo: list[DetalleEstudioComercial] = []
                for cotizacion in cotizaciones:
                    for opcion in cotizacion.opciones:
                        if opcion.tipo_cobertura != tipo_cobertura:
                            continue
                        detalle = self.__detalle_estudio(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            monto_asegurado=seccion.monto_asegurado,
                            porcentaje_infraseguro=0,
                            cantidad_cuotas=cantidad_cuotas
                        )
                        detalles_grupo.append(detalle)

                if detalles_grupo:
                    grupos_detalles.append({
                        'etiqueta_cobertura': ETIQUETA_COBERTURA_ESTUDIO.get(tipo_cobertura, ''),
                        'detalles': detalles_grupo,
                    })

            seccion_estudio = SeccionEstudioComercial(
                titulo=seccion.titulo,
                monto_asegurado=seccion.monto_asegurado,
                numero_propietarios=seccion.numero_propietarios,
                detalles=[],  # se renderiza por grupos
            )
            # adjuntar grupos para el render (atributo dinámico)
            seccion_estudio.grupos_detalles = grupos_detalles  # type: ignore[attr-defined]

            secciones_estudio.append(seccion_estudio)

        self.__renderizar_secciones_docx(secciones_estudio, valor_uf)

    
    def __armar_estudio_sin_secciones(
        self,
        cotizaciones: list[Cotizacion],
        monto_asegurado_actual: float | None,
        monto_asegurado_sugerido: float,
        infraseguro_primer_ejemplo: float | None,
        infraseguro_segundo_ejemplo: float | None,
        cantidad_cuotas: int,
        valor_uf: float,
        cantidad_unidades: int
    ):
        infraseguro_actual = None

        if monto_asegurado_actual is not None:
            infraseguro_actual = 1 - (monto_asegurado_actual / monto_asegurado_sugerido)

        monto_asegurado_primer_ejemplo = monto_asegurado_sugerido * (1 - infraseguro_primer_ejemplo) if infraseguro_primer_ejemplo is not None else None
        monto_asegurado_segundo_ejemplo = monto_asegurado_sugerido * (1 - infraseguro_segundo_ejemplo) if infraseguro_segundo_ejemplo is not None else None

        self.datos_plantilla.update({
            'monto_asegurado_actual': convertir_numero_a_formato_chileno(monto_asegurado_actual) if monto_asegurado_actual is not None else None,
            'porcentaje_infraseguro_actual': round(infraseguro_actual * 100) if infraseguro_actual is not None else None,
            'monto_asegurado_primer_ejemplo': convertir_numero_a_formato_chileno(monto_asegurado_primer_ejemplo, decimales=0) if monto_asegurado_primer_ejemplo is not None else None,
            'porcentaje_infraseguro_primer_ejemplo': convertir_numero_a_formato_chileno(infraseguro_primer_ejemplo * 100) if infraseguro_primer_ejemplo is not None else None,
            'monto_asegurado_segundo_ejemplo': convertir_numero_a_formato_chileno(monto_asegurado_segundo_ejemplo, decimales=0) if monto_asegurado_segundo_ejemplo is not None else None,
            'porcentaje_infraseguro_segundo_ejemplo': convertir_numero_a_formato_chileno(infraseguro_segundo_ejemplo * 100) if infraseguro_segundo_ejemplo is not None else None,
        })

        grupos_monto_asegurado_actual: list[dict[str, object]] = []
        grupos_monto_asegurado_primer_ejemplo: list[dict[str, object]] = []
        grupos_monto_asegurado_segundo_ejemplo: list[dict[str, object]] = []
        grupos_monto_asegurado_sugerido: list[dict[str, object]] = []

        for tipo_cobertura in ORDEN_COBERTURA_ESTUDIO:
            detalles_actual: list[DetalleEstudioComercial] = []
            detalles_primer: list[DetalleEstudioComercial] = []
            detalles_segundo: list[DetalleEstudioComercial] = []
            detalles_sugerido: list[DetalleEstudioComercial] = []

            for cotizacion in cotizaciones:
                for opcion in cotizacion.opciones:
                    if opcion.tipo_cobertura != tipo_cobertura:
                        continue

                    detalles_sugerido.append(self.__detalle_estudio(
                        cotizacion=cotizacion,
                        opcion=opcion,
                        monto_asegurado=monto_asegurado_sugerido,
                        porcentaje_infraseguro=0,
                        cantidad_cuotas=cantidad_cuotas,
                    ))

                    if monto_asegurado_actual is not None and infraseguro_actual is not None:
                        detalles_actual.append(self.__detalle_estudio(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            monto_asegurado=monto_asegurado_actual,
                            porcentaje_infraseguro=infraseguro_actual,
                            cantidad_cuotas=cantidad_cuotas,
                        ))

                    if monto_asegurado_primer_ejemplo is not None and infraseguro_primer_ejemplo is not None:
                        detalles_primer.append(self.__detalle_estudio(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            monto_asegurado=monto_asegurado_primer_ejemplo,
                            porcentaje_infraseguro=infraseguro_primer_ejemplo,
                            cantidad_cuotas=cantidad_cuotas,
                        ))

                    if monto_asegurado_segundo_ejemplo is not None and infraseguro_segundo_ejemplo is not None:
                        detalles_segundo.append(self.__detalle_estudio(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            monto_asegurado=monto_asegurado_segundo_ejemplo,
                            porcentaje_infraseguro=infraseguro_segundo_ejemplo,
                            cantidad_cuotas=cantidad_cuotas,
                        ))

            etiqueta = ETIQUETA_COBERTURA_ESTUDIO.get(tipo_cobertura, '')
            if detalles_sugerido:
                grupos_monto_asegurado_sugerido.append({'etiqueta_cobertura': etiqueta, 'detalles': detalles_sugerido})
            if detalles_actual:
                grupos_monto_asegurado_actual.append({'etiqueta_cobertura': etiqueta, 'detalles': detalles_actual})
            if detalles_primer:
                grupos_monto_asegurado_primer_ejemplo.append({'etiqueta_cobertura': etiqueta, 'detalles': detalles_primer})
            if detalles_segundo:
                grupos_monto_asegurado_segundo_ejemplo.append({'etiqueta_cobertura': etiqueta, 'detalles': detalles_segundo})


        self.__renderizar_grupos_docx(grupos_monto_asegurado_actual, cantidad_unidades, 'grupos_monto_asegurado_actual', valor_uf)
        self.__renderizar_grupos_docx(grupos_monto_asegurado_primer_ejemplo, cantidad_unidades, 'grupos_monto_asegurado_primer_ejemplo', valor_uf)
        self.__renderizar_grupos_docx(grupos_monto_asegurado_segundo_ejemplo, cantidad_unidades, 'grupos_monto_asegurado_segundo_ejemplo', valor_uf)
        self.__renderizar_grupos_docx(grupos_monto_asegurado_sugerido, cantidad_unidades, 'grupos_monto_asegurado_sugerido', valor_uf)

    
    def __detalle_estudio( 
        self, 
        cotizacion: Cotizacion, 
        opcion: OpcionCobertura,
        monto_asegurado: float, 
        porcentaje_infraseguro: float,
        cantidad_cuotas: int
    ) -> DetalleEstudioComercial:

        tasa_afecta = opcion.tasa_afecta
        tasa_excenta = opcion.tasa_excenta
        tasa_politica = opcion.tasa_politica

        prima_afecta = ServicioCalculoPrimas.calcular_prima_afecta(
            monto_asegurado, tasa_afecta, tasa_politica, opcion.asistencia_afecta
        )
        prima_excenta = ServicioCalculoPrimas.calcular_prima_excenta(
            monto_asegurado, tasa_excenta, opcion.asistencia_excenta
        )
        iva_prima_afecta = ServicioCalculoPrimas.calcular_iva_prima_afecta(prima_afecta)
        prima_neta = ServicioCalculoPrimas.calcular_prima_neta(prima_afecta, prima_excenta)
        prima_bruta = ServicioCalculoPrimas.calcular_prima_bruta(prima_neta, iva_prima_afecta)

        factores_cuotas = self.repositorio_company_seguros.obtener_factores_cuotas(cotizacion.company.id)

        valor_cuota = ServicioCalculoValorCuota.calcular_valor_cuota(
            prima_bruta=prima_bruta,
            cantidad_cuotas=cantidad_cuotas,
            factores_cuotas=factores_cuotas,
        )

        return DetalleEstudioComercial(
            cotizacion=cotizacion,
            opcion=opcion,
            monto_asegurado=monto_asegurado,
            porcentaje_infraseguro=porcentaje_infraseguro,
            prima_neta=prima_neta,
            prima_bruta=prima_bruta,
            valor_cuota=valor_cuota
        )

    @staticmethod
    def __nombre_company_con_opcion(detalle: DetalleEstudioComercial) -> str:
        """Nombre de la compañía con la opción de cobertura, si aplica.

        Para la opción `general` no se agrega sufijo, para no cambiar el
        formato de las líneas de negocio que ya se muestran sin etiqueta.
        """

        nombre = detalle.cotizacion.company.nombre.upper()
        etiqueta = ETIQUETA_COBERTURA_ESTUDIO.get(
            detalle.opcion.tipo_cobertura, detalle.opcion.etiqueta
        )

        return f'{nombre} — {etiqueta}' if etiqueta else nombre

    def __renderizar_secciones_docx(self, secciones: list[SeccionEstudioComercial] | None, valor_uf: float):

        if not secciones:
            self.datos_plantilla['secciones'] = None
            return

        datos_secciones = []

        for i, seccion in enumerate(secciones):
            rt = RichText()
            
            if i > 0:
                rt.add('\f')  # Agrega un salto de página antes de la sección, excepto para la primera sección
            
            grupos_datos = []
            grupos = getattr(seccion, 'grupos_detalles', None) or []
            for grupo in grupos:
                detalles_grupo = []
                for detalle in grupo.get('detalles', []):
                    valor_cuota_pesos = ServicioCalculoValorCuota.calcular_valor_cuota_pesos(detalle.valor_cuota, valor_uf)
                    prorrateo_uf: float | None = None
                    prorrateo_pesos: float | None = None

                    if seccion.numero_propietarios is not None:
                        prorrateo_uf = detalle.valor_cuota / seccion.numero_propietarios
                        prorrateo_pesos = valor_cuota_pesos / seccion.numero_propietarios

                    logo = InlineImage(
                        self.doc,
                        f'app/infraestructura/logos/companies/company_{detalle.cotizacion.company.id}.png',
                        width=Mm(25)
                    )

                    detalles_grupo.append({
                        'logo': logo,
                        'nombre_company': detalle.cotizacion.company.nombre.upper(),
                        'monto_asegurado': convertir_numero_a_formato_chileno(detalle.monto_asegurado),
                        'prima_anual': convertir_numero_a_formato_chileno(detalle.prima_bruta),
                        'valor_cuota_uf': convertir_numero_a_formato_chileno(detalle.valor_cuota),
                        'valor_cuota_pesos': convertir_numero_a_formato_chileno(valor_cuota_pesos, decimales=0),
                        'prorrateo_uf': convertir_numero_a_formato_chileno(prorrateo_uf, 4) if prorrateo_uf is not None else None,
                        'prorrateo_pesos': convertir_numero_a_formato_chileno(prorrateo_pesos, decimales=0) if prorrateo_pesos is not None else None,
                        'numero_propietarios': seccion.numero_propietarios
                    })

                if detalles_grupo:
                    grupos_datos.append({
                        'etiqueta_cobertura': grupo.get('etiqueta_cobertura', ''),
                        'detalles': detalles_grupo,
                    })

            datos_secciones.append({
                'n': i + 1,
                'page_break': rt,
                'titulo': seccion.titulo.upper(),
                'monto_asegurado': convertir_numero_a_formato_chileno(seccion.monto_asegurado),
                'numero_propietarios': seccion.numero_propietarios,
                'grupos_detalles_monto_asegurado': grupos_datos,
                # Compatibilidad con loops antiguos de la plantilla.
                'detalles_monto_asegurado': [d for g in grupos_datos for d in g.get('detalles', [])],
            })

        self.datos_plantilla['secciones'] = datos_secciones
    

    def __renderizar_grupos_docx(self, grupos: list[dict[str, object]], cantidad_unidades: int, dict_key: str, valor_uf: float):
        grupos_datos = []

        for grupo in grupos:
            detalles_datos = []
            for detalle in grupo.get('detalles', []):
                valor_cuota_pesos = ServicioCalculoValorCuota.calcular_valor_cuota_pesos(detalle.valor_cuota, valor_uf)
                prorrateo_pesos = valor_cuota_pesos / cantidad_unidades

                logo = InlineImage(
                    self.doc,
                    f'app/infraestructura/logos/companies/company_{detalle.cotizacion.company.id}.png',
                    width=Mm(25)
                )

                detalles_datos.append({
                    'logo': logo,
                    'nombre_company': detalle.cotizacion.company.nombre.upper(),
                    'monto_asegurado': convertir_numero_a_formato_chileno(detalle.monto_asegurado),
                    'prima_anual': convertir_numero_a_formato_chileno(detalle.prima_bruta),
                    'valor_cuota_uf': convertir_numero_a_formato_chileno(detalle.valor_cuota),
                    'valor_cuota_pesos': convertir_numero_a_formato_chileno(valor_cuota_pesos, decimales=0),
                    'prorrateo_pesos': convertir_numero_a_formato_chileno(prorrateo_pesos, decimales=0)
                })

            if detalles_datos:
                grupos_datos.append({
                    'etiqueta_cobertura': grupo.get('etiqueta_cobertura', ''),
                    'detalles': detalles_datos,
                })

        self.datos_plantilla[dict_key] = grupos_datos
        # Compatibilidad con loops antiguos de la plantilla (tablas/resúmenes).
        clave_plana = dict_key.replace('grupos_monto_asegurado', 'detalles_monto_asegurado', 1)
        self.datos_plantilla[clave_plana] = [d for g in grupos_datos for d in g.get('detalles', [])]


    
