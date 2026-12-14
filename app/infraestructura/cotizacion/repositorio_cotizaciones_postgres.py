from datetime import datetime, timezone

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import GENERAL, INCENDIO, INCENDIO_SISMO, OpcionCobertura
from app.dominio.cotizacion.repositorio_cotizaciones import RepositorioCotizaciones
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.infraestructura.cotizacion.adaptadores.dictrow_cotizacion_adapter import DictRowCotizacionAdapter
from app.infraestructura.cotizacion.adaptadores.dictrow_opcion_cobertura_adapter import (
    DictRowOpcionCoberturaAdapter,
)
from app.infraestructura.db.conexion import obtener_conexion

# Orden estable para las opciones de una cotización.
ORDEN_TIPOS_COBERTURA = {INCENDIO: 0, INCENDIO_SISMO: 1, GENERAL: 2}


class RepositorioCotizacionesPostgres(RepositorioCotizaciones):

    def obtener_por_solicitud(self, id_solicitud: int) -> list[Cotizacion]:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                query = '''
                    select C.id,
                    C.monto_total_asegurado,
                    C.id_company,
                    CS.nombre as nombre_company,
                    C.fecha_emision,
                    C.fecha_vencimiento,
                    C.nombre_archivo
                    from Cotizacion C
                    inner join CompanySeguros CS
                    on C.id_company = CS.id
                    where C.id_solicitud = %(id_solicitud)s
                '''

                params = {
                    'id_solicitud': id_solicitud
                }

                cur.execute(query, params)
                rows = cur.fetchall()

                opciones_por_cotizacion = self._cargar_opciones(
                    cur, [row['id'] for row in rows]
                )

                return [
                    DictRowCotizacionAdapter(row).to_cotizacion(
                        opciones_por_cotizacion.get(row['id'], [])
                    )
                    for row in rows
                ]

    def obtener_por_id(self, id_cotizacion: int) -> Cotizacion | None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    select C.id,
                    C.monto_total_asegurado,
                    C.id_company,
                    CS.nombre as nombre_company,
                    C.fecha_emision,
                    C.fecha_vencimiento,
                    C.nombre_archivo
                    from Cotizacion C
                    inner join CompanySeguros CS
                    on C.id_company = CS.id
                    where C.id = %(id_cotizacion)s
                '''
                params = {'id_cotizacion': id_cotizacion}
                cur.execute(query, params)
                row = cur.fetchone()

                if row is None:
                    return None

                opciones = self._cargar_opciones(cur, [id_cotizacion]).get(id_cotizacion, [])

                return DictRowCotizacionAdapter(row).to_cotizacion(opciones)

    @staticmethod
    def _cargar_opciones(cur, ids_cotizacion: list[int]) -> dict[int, list[OpcionCobertura]]:
        """Carga las opciones de varias cotizaciones en una sola consulta."""

        if not ids_cotizacion:
            return {}

        query = '''
            select O.id,
            O.id_cotizacion,
            O.tipo_cobertura,
            O.tasa_afecta,
            O.tasa_excenta,
            O.tasa_politica,
            O.asistencia_afecta,
            O.asistencia_excenta,
            O.prima_afecta,
            O.prima_excenta,
            O.prima_neta,
            O.prima_iva,
            O.prima_bruta
            from CotizacionOpcion O
            where O.id_cotizacion = any(%(ids)s)
        '''

        params = {'ids': ids_cotizacion}

        cur.execute(query, params)
        rows = cur.fetchall()

        opciones: dict[int, list[OpcionCobertura]] = {}
        for row in rows:
            opcion = DictRowOpcionCoberturaAdapter(row).to_opcion_cobertura()
            opciones.setdefault(row['id_cotizacion'], []).append(opcion)

        for lista in opciones.values():
            lista.sort(key=lambda opcion: ORDEN_TIPOS_COBERTURA[opcion.tipo_cobertura])

        return opciones

    def registrar_cotizacion_a_solicitud(self, id_solicitud: int, cotizacion: Cotizacion, rut_usuario: str) -> None:

        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                # Registro de la cotización

                query = '''
                    insert into Cotizacion(
                        id_solicitud,
                        id_company, 
                        fecha_emision, 
                        fecha_vencimiento, 
                        monto_total_asegurado, 
                        nombre_archivo
                    )
                    values(
                        %(id_solicitud)s,
                        %(id_company)s, 
                        %(fecha_emision)s, 
                        %(fecha_vencimiento)s, 
                        %(monto_total_asegurado)s, 
                        %(nombre_archivo)s
                    )
                    returning id
                '''

                params = {
                    'id_solicitud': id_solicitud,
                    'id_company': cotizacion.company.id,
                    'fecha_emision': cotizacion.fecha_emision,
                    'fecha_vencimiento': cotizacion.fecha_vencimiento,
                    'monto_total_asegurado': cotizacion.monto_total_asegurado,
                    'nombre_archivo': cotizacion.nombre_archivo
                }

                cur.execute(query, params)
                id_cotizacion = cur.fetchone()['id']

                self._insertar_opciones(cur, id_cotizacion, cotizacion.opciones)

    @staticmethod
    def _insertar_opciones(cur, id_cotizacion: int, opciones: list[OpcionCobertura]) -> None:
        query = '''
            insert into CotizacionOpcion(
                id_cotizacion,
                tipo_cobertura,
                tasa_afecta,
                tasa_excenta,
                tasa_politica,
                asistencia_afecta,
                asistencia_excenta,
                prima_afecta,
                prima_excenta,
                prima_neta,
                prima_iva,
                prima_bruta
            )
            values(
                %(id_cotizacion)s,
                %(tipo_cobertura)s,
                %(tasa_afecta)s,
                %(tasa_excenta)s,
                %(tasa_politica)s,
                %(asistencia_afecta)s,
                %(asistencia_excenta)s,
                %(prima_afecta)s,
                %(prima_excenta)s,
                %(prima_neta)s,
                %(prima_iva)s,
                %(prima_bruta)s
            )
        '''

        for opcion in opciones:
            params = {
                'id_cotizacion': id_cotizacion,
                'tipo_cobertura': opcion.tipo_cobertura,
                'tasa_afecta': opcion.tasa_afecta,
                'tasa_excenta': opcion.tasa_excenta,
                'tasa_politica': opcion.tasa_politica,
                'asistencia_afecta': opcion.asistencia_afecta,
                'asistencia_excenta': opcion.asistencia_excenta,
                'prima_afecta': opcion.prima_afecta,
                'prima_excenta': opcion.prima_excenta,
                'prima_neta': opcion.prima_neta,
                'prima_iva': opcion.prima_iva,
                'prima_bruta': opcion.prima_bruta,
            }

            cur.execute(query, params)

    def registrar_renovacion_cotizada(self, numero_poliza_renovacion: str):
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                # Registro de la cotización

                query = '''
                    update Poliza
                    set renovacion_cotizada = true
                    where numero_poliza = %(numero_poliza)s
                '''

                params = {
                    'numero_poliza': numero_poliza_renovacion
                }

                cur.execute(query, params)

    def eliminar(self, cotizacion: Cotizacion) -> None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    delete from Cotizacion
                    where id = %(id)s
                '''

                params = {
                    'id': cotizacion.id
                }

                cur.execute(query, params)

    def actualizar(self, id_cotizacion: int, cotizacion: Cotizacion) -> None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Cotizacion set
                        id_company = %(id_company)s,
                        fecha_emision = %(fecha_emision)s,
                        fecha_vencimiento = %(fecha_vencimiento)s,
                        monto_total_asegurado = %(monto_total_asegurado)s,
                        nombre_archivo = %(nombre_archivo)s
                    where id = %(id)s
                '''

                params = {
                    'id': id_cotizacion,
                    'id_company': cotizacion.company.id,
                    'fecha_emision': cotizacion.fecha_emision,
                    'fecha_vencimiento': cotizacion.fecha_vencimiento,
                    'monto_total_asegurado': cotizacion.monto_total_asegurado,
                    'nombre_archivo': cotizacion.nombre_archivo,
                }

                cur.execute(query, params)

                # Las opciones se reemplazan por completo en cada actualización

                query_eliminar = '''
                    delete from CotizacionOpcion
                    where id_cotizacion = %(id_cotizacion)s
                '''

                cur.execute(query_eliminar, {'id_cotizacion': id_cotizacion})

                self._insertar_opciones(cur, id_cotizacion, cotizacion.opciones)

    def cotizacion_pertenece_a_solicitud(self, cotizacion: Cotizacion, id_solicitud: int) -> bool:
        with obtener_conexion() as conn:
                with conn.cursor() as cur:
                    query = '''
                        select id_solicitud
                        from Cotizacion
                        where id = %(id_cotizacion)s
                    '''
    
                    params = {
                        'id_cotizacion': cotizacion.id
                    }
    
                    cur.execute(query, params)
                    row = cur.fetchone()

                    if row is None:
                        return False

                    return row['id_solicitud'] == id_solicitud
