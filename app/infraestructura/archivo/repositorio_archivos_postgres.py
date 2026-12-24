from psycopg import sql

from app.dominio.archivo.archivo import Archivo
from app.dominio.archivo.repositorio_archivos import RepositorioArchivos
from app.infraestructura.db.conexion import obtener_conexion


class RepositorioArchivosPostgres(RepositorioArchivos):

    @staticmethod
    def _mapear_archivo(row) -> Archivo:
        return Archivo(
            id=row['id'],
            id_prospecto=row['id_prospecto'],
            nombre_almacenado=row['nombre_almacenado'],
            nombre_original=row['nombre_original'],
            tipo_contenido=row['tipo_contenido'],
            tamano_bytes=row['tamano_bytes'],
            rut_subido_por=row['rut_subido_por'],
            created_at=row['created_at'],
        )

    def insertar(
        self,
        id_prospecto: int,
        nombre_almacenado: str,
        nombre_original: str,
        tipo_contenido: str,
        tamano_bytes: int,
        rut_subido_por: str
    ) -> Archivo:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    insert into Archivo
                        (id_prospecto, nombre_almacenado, nombre_original,
                         tipo_contenido, tamano_bytes, rut_subido_por)
                    values
                        (%(id_prospecto)s, %(nombre_almacenado)s, %(nombre_original)s,
                         %(tipo_contenido)s, %(tamano_bytes)s, %(rut_subido_por)s)
                    returning id, created_at
                '''
                params = {
                    'id_prospecto': id_prospecto,
                    'nombre_almacenado': nombre_almacenado,
                    'nombre_original': nombre_original,
                    'tipo_contenido': tipo_contenido,
                    'tamano_bytes': tamano_bytes,
                    'rut_subido_por': rut_subido_por,
                }
                cur.execute(query, params)
                row = cur.fetchone()

                if row is None:
                    raise Exception('Error al registrar el archivo')

                return Archivo(
                    id=row['id'],
                    id_prospecto=id_prospecto,
                    nombre_almacenado=nombre_almacenado,
                    nombre_original=nombre_original,
                    tipo_contenido=tipo_contenido,
                    tamano_bytes=tamano_bytes,
                    rut_subido_por=rut_subido_por,
                    created_at=row['created_at'],
                )

    def listar_por_prospecto(
        self,
        id_prospecto: int,
        texto_busqueda: str | None,
        pagina: int,
        tamano_pagina: int,
    ) -> tuple[list[Archivo], int]:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                condiciones: list[sql.Composable] = [
                    sql.SQL('id_prospecto = %(id_prospecto)s')
                ]
                params: dict = {'id_prospecto': id_prospecto}

                if texto_busqueda:
                    condiciones.append(
                        sql.SQL(
                            "UNACCENT(LOWER(nombre_original)) LIKE UNACCENT(LOWER(%(texto_busqueda)s))"
                        )
                    )
                    params['texto_busqueda'] = f"%{texto_busqueda}%"

                where_clause = sql.SQL(' AND ').join(condiciones)

                count_query = sql.SQL('''
                    SELECT COUNT(*) AS total
                    FROM Archivo
                    WHERE {where_clause}
                ''').format(where_clause=where_clause)
                cur.execute(count_query, params)
                row = cur.fetchone()
                total = row['total'] if row else 0

                offset = (pagina - 1) * tamano_pagina
                data_query = sql.SQL('''
                    SELECT id, id_prospecto, nombre_almacenado, nombre_original,
                           tipo_contenido, tamano_bytes, rut_subido_por, created_at
                    FROM Archivo
                    WHERE {where_clause}
                    ORDER BY created_at DESC, id DESC
                    LIMIT %(tamano_pagina)s OFFSET %(offset)s
                ''').format(where_clause=where_clause)
                data_params = {**params, 'tamano_pagina': tamano_pagina, 'offset': offset}
                cur.execute(data_query, data_params)
                rows = cur.fetchall()

                return [self._mapear_archivo(row) for row in rows], total

    def obtener_por_id(self, id_archivo: int) -> Archivo | None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    select id, id_prospecto, nombre_almacenado, nombre_original,
                           tipo_contenido, tamano_bytes, rut_subido_por, created_at
                    from Archivo
                    where id = %(id_archivo)s
                '''
                params = {'id_archivo': id_archivo}
                cur.execute(query, params)
                row = cur.fetchone()

                if row is None:
                    return None

                return Archivo(
                    id=row['id'],
                    id_prospecto=row['id_prospecto'],
                    nombre_almacenado=row['nombre_almacenado'],
                    nombre_original=row['nombre_original'],
                    tipo_contenido=row['tipo_contenido'],
                    tamano_bytes=row['tamano_bytes'],
                    rut_subido_por=row['rut_subido_por'],
                    created_at=row['created_at'],
                )

    def eliminar(self, id_archivo: int) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    delete from Archivo
                    where id = %(id_archivo)s
                    returning id
                '''
                params = {'id_archivo': id_archivo}
                cur.execute(query, params)
                row = cur.fetchone()
                return row is not None

    def existe_nombre_original(self, id_prospecto: int, nombre_original: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    select exists(
                        select 1 from Archivo
                        where id_prospecto = %(id_prospecto)s
                        and unaccent(lower(nombre_original)) = unaccent(lower(%(nombre_original)s))
                    )
                '''
                params = {
                    'id_prospecto': id_prospecto,
                    'nombre_original': nombre_original,
                }
                cur.execute(query, params)
                row = cur.fetchone()
                return row['exists'] # type: ignore
