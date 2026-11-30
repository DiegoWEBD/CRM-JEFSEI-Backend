from app.dominio.seguridad.configuracion_seguridad import ConfiguracionSeguridad
from app.dominio.seguridad.repositorio_configuracion_seguridad import RepositorioConfiguracionSeguridad
from app.infraestructura.db.conexion import obtener_conexion


class RepositorioConfiguracionSeguridadPostgres(RepositorioConfiguracionSeguridad):

    def obtener(self) -> ConfiguracionSeguridad | None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    select vigencia_password_valor,
                    vigencia_password_unidad,
                    actualizado_por,
                    actualizado_en
                    from ConfiguracionSeguridad
                    where id = 1
                '''

                cur.execute(query)
                row = cur.fetchone()

                if row is None:
                    return None

                return ConfiguracionSeguridad(
                    vigencia_password_valor=row['vigencia_password_valor'],
                    vigencia_password_unidad=row['vigencia_password_unidad'],
                    actualizado_por=row['actualizado_por'],
                    actualizado_en=row['actualizado_en'],
                )

    def guardar(self, configuracion: ConfiguracionSeguridad) -> bool:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                query = '''
                    insert into ConfiguracionSeguridad (
                        id,
                        vigencia_password_valor,
                        vigencia_password_unidad,
                        actualizado_por,
                        actualizado_en
                    )
                    values (1, %(vigencia_password_valor)s, %(vigencia_password_unidad)s, %(actualizado_por)s, current_timestamp)
                    on conflict (id) do update set
                        vigencia_password_valor = excluded.vigencia_password_valor,
                        vigencia_password_unidad = excluded.vigencia_password_unidad,
                        actualizado_por = excluded.actualizado_por,
                        actualizado_en = current_timestamp
                '''
                params = {
                    'vigencia_password_valor': configuracion.vigencia_password_valor,
                    'vigencia_password_unidad': configuracion.vigencia_password_unidad,
                    'actualizado_por': configuracion.actualizado_por,
                }

                cur.execute(query, params)
                return cur.rowcount > 0
