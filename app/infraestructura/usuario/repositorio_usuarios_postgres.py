from psycopg import sql
from psycopg.rows import DictRow

from app.dominio.usuario.usuario import Usuario
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.infraestructura.db.conexion import obtener_conexion
from app.infraestructura.usuario.adaptadores.tuplerows_usuario_adapter import TupleRowsUsuarioAdapter

class RepositorioUsuariosPostgres(RepositorioUsuarios):

    def buscar(self, rut: str) -> Usuario | None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                query = '''
                    select U.rut, U.nombre, 
                    U.correo, U.telefono,
                    U.meta_mensual_uf,
                    U.password_hash,
                    U.fecha_registro,
                    U.habilitado, U.eliminado,
                    U.porcentaje_comision,
                    U.fecha_cambio_password,
                    U.cambio_password_obligatorio,
                    (
                        U.cambio_password_obligatorio
                        or (
                            POL.vigencia_dias is not null
                            and (
                                U.fecha_cambio_password is null
                                or U.fecha_cambio_password + make_interval(days => POL.vigencia_dias) <= now()
                            )
                        )
                    ) as requiere_cambio_password,
                    S.id as id_sucursal,
                    S.nombre as nombre_sucursal, 
                    RU.codigo_rol,
                    R.nombre as rol,
                    PR.codigo_permiso, 
                    P.descripcion as descripcion_permiso,
                    P.nombre as nombre_permiso
                    from Usuario U
                    inner join Sucursal S
                    on U.id_sucursal = S.id
                    left join RolUsuario RU
                    on U.rut = RU.rut_usuario
                    left join Rol R
                    on RU.codigo_rol = R.codigo
                    left join PermisoRol PR
                    on R.codigo = PR.codigo_rol
                    left join Permiso P
                    on PR.codigo_permiso = P.codigo
                    left join lateral (
                        select case CS.vigencia_password_unidad
                            when 'MESES' then CS.vigencia_password_valor * 30
                            else CS.vigencia_password_valor
                        end as vigencia_dias
                        from ConfiguracionSeguridad CS
                        where CS.id = 1
                    ) POL on true
                    where U.rut = %(rut)s
                '''
                params = {
                    'rut': rut
                }

                cur.execute(query, params)
                rows = cur.fetchall()

                if rows is None or len(rows) == 0:
                    return None

                return TupleRowsUsuarioAdapter(rows).to_usuario()
            
    def existe_correo(self, correo: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                query = '''
                    select correo
                    from Usuario
                    where correo = %(correo)s
                '''
                params = {
                    'correo': correo
                }

                cur.execute(query, params)
                row = cur.fetchone()

                return row is not None


    def existe_telefono(self, telefono: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                query = '''
                    select telefono
                    from Usuario
                    where telefono = %(telefono)s
                '''
                params = {
                    'telefono': telefono
                }

                cur.execute(query, params)
                row = cur.fetchone()

                return row is not None

            
    def obtener_todos(self) -> list[Usuario]:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                query = '''
                    select U.rut, U.nombre, 
                    U.correo, U.telefono,
                    U.meta_mensual_uf,
                    U.password_hash,
                    U.fecha_registro,
                    U.habilitado, U.eliminado,
                    U.porcentaje_comision,
                    U.fecha_cambio_password,
                    U.cambio_password_obligatorio,
                    (
                        U.cambio_password_obligatorio
                        or (
                            POL.vigencia_dias is not null
                            and (
                                U.fecha_cambio_password is null
                                or U.fecha_cambio_password + make_interval(days => POL.vigencia_dias) <= now()
                            )
                        )
                    ) as requiere_cambio_password,
                    S.id as id_sucursal,
                    S.nombre as nombre_sucursal, 
                    RU.codigo_rol,
                    R.nombre as rol,
                    PR.codigo_permiso, 
                    P.descripcion as descripcion_permiso,
                    P.nombre as nombre_permiso
                    from Usuario U
                    inner join Sucursal S
                    on U.id_sucursal = S.id
                    left join RolUsuario RU
                    on U.rut = RU.rut_usuario
                    left join Rol R
                    on RU.codigo_rol = R.codigo
                    left join PermisoRol PR
                    on R.codigo = PR.codigo_rol
                    left join Permiso P
                    on PR.codigo_permiso = P.codigo
                    left join lateral (
                        select case CS.vigencia_password_unidad
                            when 'MESES' then CS.vigencia_password_valor * 30
                            else CS.vigencia_password_valor
                        end as vigencia_dias
                        from ConfiguracionSeguridad CS
                        where CS.id = 1
                    ) POL on true
                    where U.eliminado = false
                '''

                cur.execute(query)
                rows = cur.fetchall()

                if rows is None or len(rows) == 0:
                    return []

                datos_usuarios: dict[str, list[DictRow]] = {}

                for row in rows:
                    if row['rut'] not in datos_usuarios:
                        datos_usuarios[row['rut']] = []

                    datos_usuarios[row['rut']].append(row)

                usuarios: list[Usuario] = []

                for values in datos_usuarios.values():
                    usuarios.append(TupleRowsUsuarioAdapter(values).to_usuario())

                return usuarios

    def registrar(self, usuario: Usuario) -> bool:

        if not usuario.sucursal:
            return False

        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    insert into Usuario (rut, nombre, correo, telefono, id_sucursal, password_hash, fecha_cambio_password, cambio_password_obligatorio, meta_mensual_uf, porcentaje_comision)
                    values (%(rut)s, %(nombre)s, %(correo)s, %(telefono)s, %(id_sucursal)s, %(password_hash)s, %(fecha_cambio_password)s, %(cambio_password_obligatorio)s, %(meta_mensual_uf)s, %(porcentaje_comision)s)
                '''
                params = {
                    'rut': usuario.rut,
                    'nombre': usuario.nombre,
                    'correo': usuario.correo,
                    'telefono': usuario.telefono,
                    'id_sucursal': usuario.sucursal.id,
                    'password_hash': usuario.password_hash,
                    'fecha_cambio_password': usuario.fecha_cambio_password,
                    'cambio_password_obligatorio': usuario.cambio_password_obligatorio,
                    'meta_mensual_uf': usuario.meta_mensual_uf,
                    'porcentaje_comision': usuario.porcentaje_comision,
                }

                cur.execute(query, params)

                for rol in usuario.roles:
                    query = '''
                        insert into RolUsuario (rut_usuario, codigo_rol)
                        values (%(rut_usuario)s, %(codigo_rol)s)
                    '''

                    params = {
                        'rut_usuario': usuario.rut,
                        'codigo_rol': rol.codigo
                    }

                    cur.execute(query, params)

                return True

    def eliminar(self, rut: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set eliminado = true
                    where rut = %(rut)s
                '''
                params = {
                    'rut': rut
                }

                cur.execute(query, params)
                return cur.rowcount > 0
            
    def actualizar(self, usuario: Usuario) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set nombre = %(nombre)s,
                        correo = %(correo)s,
                        telefono = %(telefono)s,
                        id_sucursal = %(id_sucursal)s,
                        password_hash = %(password_hash)s,
                        fecha_cambio_password = %(fecha_cambio_password)s,
                        cambio_password_obligatorio = %(cambio_password_obligatorio)s,
                        meta_mensual_uf = %(meta_mensual_uf)s,
                        porcentaje_comision = %(porcentaje_comision)s,
                        habilitado = %(habilitado)s
                    where rut = %(rut)s
                '''
                params = {
                    'rut': usuario.rut,
                    'nombre': usuario.nombre,
                    'correo': usuario.correo,
                    'telefono': usuario.telefono,
                    'id_sucursal': usuario.sucursal.id if usuario.sucursal else None,
                    'password_hash': usuario.password_hash,
                    'fecha_cambio_password': usuario.fecha_cambio_password,
                    'cambio_password_obligatorio': usuario.cambio_password_obligatorio,
                    'meta_mensual_uf': usuario.meta_mensual_uf,
                    'porcentaje_comision': usuario.porcentaje_comision,
                    'habilitado': usuario.habilitado
                }

                cur.execute(query, params)
                return True

    def actualizar_nombre(self, rut: str, nombre: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set nombre = %(nombre)s
                    where rut = %(rut)s
                '''
                params = {
                    'rut': rut,
                    'nombre': nombre
                }

                cur.execute(query, params)
                return cur.rowcount > 0

    def registrar_cambio_password(self, rut: str, password_hash: str) -> bool:
        """Registra el cambio de contraseña del propio usuario.

        Además de guardar el hash: reinicia el reloj de vigencia
        (fecha_cambio_password) y limpia la flag de cambio obligatorio.
        """
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set password_hash = %(password_hash)s,
                        fecha_cambio_password = current_timestamp,
                        cambio_password_obligatorio = false
                    where rut = %(rut)s
                '''
                params = {
                    'rut': rut,
                    'password_hash': password_hash
                }

                cur.execute(query, params)
                return cur.rowcount > 0

    def marcar_cambio_password_obligatorio(self, rut: str, obligatorio: bool) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set cambio_password_obligatorio = %(obligatorio)s
                    where rut = %(rut)s
                '''
                params = {
                    'rut': rut,
                    'obligatorio': obligatorio
                }

                cur.execute(query, params)
                return cur.rowcount > 0

    def restablecer_password_temporal(self, rut: str, password_hash: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set password_hash = %(password_hash)s,
                        fecha_cambio_password = current_timestamp,
                        cambio_password_obligatorio = true
                    where rut = %(rut)s
                '''
                params = {
                    'rut': rut,
                    'password_hash': password_hash
                }

                cur.execute(query, params)
                return cur.rowcount > 0

    def marcar_habilitado(self, rut: str, habilitado: bool) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    update Usuario
                    set habilitado = %(habilitado)s
                    where rut = %(rut)s
                '''
                params = {
                    'rut': rut,
                    'habilitado': habilitado
                }

                cur.execute(query, params)
                return cur.rowcount > 0

    def asignar_roles(self, rut: str, codigo_roles: list[str]) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    delete from RolUsuario
                    where rut_usuario = %(rut_usuario)s
                '''
                params = {
                    'rut_usuario': rut
                }

                cur.execute(query, params)

                for codigo_rol in codigo_roles:
                    query = '''
                        insert into RolUsuario (rut_usuario, codigo_rol)
                        values (%(rut_usuario)s, %(codigo_rol)s)
                    '''

                    params = {
                        'rut_usuario': rut,
                        'codigo_rol': codigo_rol
                    }

                    cur.execute(query, params)

                return True

    def _construir_where(
        self,
        texto_busqueda: str | None,
        params: dict,
    ) -> sql.Composable:
        condiciones: list[sql.Composable] = []

        condiciones.append(sql.SQL('U.eliminado = false'))

        if texto_busqueda:
            condiciones.append(sql.SQL(
                '('
                'UNACCENT(LOWER(U.rut)) LIKE UNACCENT(LOWER(%(texto_busqueda)s)) '
                'OR UNACCENT(LOWER(U.nombre)) LIKE UNACCENT(LOWER(%(texto_busqueda)s)) '
                'OR UNACCENT(LOWER(U.correo)) LIKE UNACCENT(LOWER(%(texto_busqueda)s)) '
                'OR UNACCENT(LOWER(U.telefono)) LIKE UNACCENT(LOWER(%(texto_busqueda)s)) '
                'OR UNACCENT(LOWER(R.nombre)) LIKE UNACCENT(LOWER(%(texto_busqueda)s))'
                ')'
            ))
            params['texto_busqueda'] = f'%{texto_busqueda}%'

        return sql.SQL(' WHERE ') + sql.SQL(' AND ').join(condiciones)

    def obtener_paginados(
        self,
        texto_busqueda: str | None,
        pagina: int,
        tamano_pagina: int,
    ) -> tuple[list[Usuario], int]:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                params: dict = {}
                where_clause = self._construir_where(texto_busqueda, params)

                count_query = sql.SQL('''
                    SELECT COUNT(DISTINCT U.rut) as total
                    FROM Usuario U
                    LEFT JOIN RolUsuario RU ON U.rut = RU.rut_usuario
                    LEFT JOIN Rol R ON RU.codigo_rol = R.codigo
                    {where_clause}
                ''').format(where_clause=where_clause)
                cur.execute(count_query, params)
                total = cur.fetchone()['total'] # type: ignore

                offset = (pagina - 1) * tamano_pagina

                data_query = sql.SQL('''
                    WITH usuarios_paginados AS (
                        SELECT DISTINCT U.rut, U.nombre
                        FROM Usuario U
                        LEFT JOIN RolUsuario RU ON U.rut = RU.rut_usuario
                        LEFT JOIN Rol R ON RU.codigo_rol = R.codigo
                        {where_clause}
                        ORDER BY U.nombre
                        LIMIT %(tamano_pagina)s OFFSET %(offset)s
                    )
                    SELECT U.rut, U.nombre,
                    U.correo, U.telefono,
                    U.meta_mensual_uf,
                    U.password_hash,
                    U.fecha_registro,
                    U.habilitado, U.eliminado,
                    U.porcentaje_comision,
                    U.fecha_cambio_password,
                    U.cambio_password_obligatorio,
                    (
                        U.cambio_password_obligatorio
                        or (
                            POL.vigencia_dias is not null
                            and (
                                U.fecha_cambio_password is null
                                or U.fecha_cambio_password + make_interval(days => POL.vigencia_dias) <= now()
                            )
                        )
                    ) as requiere_cambio_password,
                    S.id as id_sucursal,
                    S.nombre as nombre_sucursal,
                    RU.codigo_rol,
                    R.nombre as rol,
                    PR.codigo_permiso,
                    P.descripcion as descripcion_permiso,
                    P.nombre as nombre_permiso
                    FROM usuarios_paginados UP
                    INNER JOIN Usuario U ON U.rut = UP.rut
                    INNER JOIN Sucursal S ON U.id_sucursal = S.id
                    LEFT JOIN RolUsuario RU ON U.rut = RU.rut_usuario
                    LEFT JOIN Rol R ON RU.codigo_rol = R.codigo
                    LEFT JOIN PermisoRol PR ON R.codigo = PR.codigo_rol
                    LEFT JOIN Permiso P ON PR.codigo_permiso = P.codigo
                    LEFT JOIN LATERAL (
                        SELECT CASE CS.vigencia_password_unidad
                            WHEN 'MESES' THEN CS.vigencia_password_valor * 30
                            ELSE CS.vigencia_password_valor
                        END AS vigencia_dias
                        FROM ConfiguracionSeguridad CS
                        WHERE CS.id = 1
                    ) POL ON TRUE
                    ORDER BY U.nombre
                ''').format(where_clause=where_clause)
                page_params = {**params, "tamano_pagina": tamano_pagina, "offset": offset}
                cur.execute(data_query, page_params)
                rows = cur.fetchall()

                if rows is None or len(rows) == 0:
                    return [], total

                datos_usuarios: dict[str, list[DictRow]] = {}

                for row in rows:
                    if row['rut'] not in datos_usuarios:
                        datos_usuarios[row['rut']] = []

                    datos_usuarios[row['rut']].append(row)

                usuarios: list[Usuario] = []

                for values in datos_usuarios.values():
                    usuarios.append(TupleRowsUsuarioAdapter(values).to_usuario())

                return usuarios, total

    def usuario_tiene_permiso(self, usuario: Usuario, codigo_permiso: str) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:

                query = '''
                    select PR.codigo_permiso
                    from Usuario U
                    inner join RolUsuario RU
                    on U.rut = RU.rut_usuario
                    inner join PermisoRol PR
                    on RU.codigo_rol = PR.codigo_rol
                    where U.rut = %(rut)s
                    and PR.codigo_permiso = %(codigo_permiso)s
                '''
                params = {
                    'rut': usuario.rut,
                    'codigo_permiso': codigo_permiso
                }

                cur.execute(query, params)
                row = cur.fetchone()

                return row is not None