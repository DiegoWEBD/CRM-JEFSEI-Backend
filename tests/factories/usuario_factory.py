from datetime import datetime

import bcrypt

from app.dominio.usuario.usuario import Usuario
from app.dominio.rol.rol import Rol
from app.dominio.permiso.permiso import Permiso
from app.dominio.sucursal.sucursal import Sucursal

# Contraseña de prueba y su hash bcrypt REAL: la reautenticación (L-10) verifica
# con bcrypt, así que los usuarios de test deben llevar un hash válido de una
# contraseña conocida.
PASSWORD_PRUEBA = 'clave-prueba-123'
PASSWORD_HASH = bcrypt.hashpw(
    PASSWORD_PRUEBA.encode('utf-8'), bcrypt.gensalt()
).decode('utf-8')


def crear_permiso_mock(
    codigo: str = "VER_USUARIOS",
    descripcion: str = "Ver usuarios",
    nombre: str = "Ver usuarios",
) -> Permiso:
    return Permiso(codigo=codigo, descripcion=descripcion, nombre=nombre)


def crear_rol_mock(
    codigo: str = "GERENTE",
    nombre: str = "Gerente",
    permisos: list[Permiso] | None = None,
) -> Rol:
    if permisos is None:
        permisos = [crear_permiso_mock()]
    return Rol(codigo=codigo, nombre=nombre, permisos=permisos)


def crear_sucursal_mock(
    id: int = 1,
    nombre: str = "Sucursal Principal",
) -> Sucursal:
    return Sucursal(id=id, nombre=nombre)


def crear_usuario_mock(
    rut: str = "12345678-9",
    nombre: str = "Juan Pérez",
    correo: str = "juan@test.com",
    telefono: str = "+56912345678",
    sucursal: Sucursal | None = None,
    habilitado: bool = True,
    eliminado: bool = False,
    meta_mensual_uf: int | None = 100,
    roles: list[Rol] | None = None,
    password_hash: str = PASSWORD_HASH,
    porcentaje_comision: float | None = 0.05,
    fecha_cambio_password: datetime | None = None,
    cambio_password_obligatorio: bool = False,
    requiere_cambio_password: bool = False,
) -> Usuario:
    if sucursal is None:
        sucursal = crear_sucursal_mock()
    if roles is None:
        roles = [crear_rol_mock()]
    return Usuario(
        rut=rut,
        nombre=nombre,
        correo=correo,
        telefono=telefono,
        sucursal=sucursal,
        habilitado=habilitado,
        eliminado=eliminado,
        meta_mensual_uf=meta_mensual_uf,
        roles=roles,
        password_hash=password_hash,
        porcentaje_comision=porcentaje_comision,
        fecha_cambio_password=fecha_cambio_password,
        cambio_password_obligatorio=cambio_password_obligatorio,
        requiere_cambio_password=requiere_cambio_password,
    )


def crear_usuario_admin_mock(**kwargs) -> Usuario:
    kwargs.setdefault("nombre", "Admin Test")
    kwargs.setdefault("correo", "admin@test.com")
    permisos_admin = [
        crear_permiso_mock(codigo="VER_USUARIOS", descripcion="Ver usuarios"),
        crear_permiso_mock(codigo="OBTENER_USUARIOS", descripcion="Obtener usuarios"),
        crear_permiso_mock(codigo="USUARIO_LISTAR", descripcion="Listar usuarios"),
        crear_permiso_mock(codigo="USUARIO_VER_DETALLE", descripcion="Ver detalle de usuario"),
        crear_permiso_mock(codigo="USUARIO_CREAR", descripcion="Crear usuario"),
        crear_permiso_mock(codigo="USUARIO_EDITAR_DATOS", descripcion="Editar datos de usuario"),
        crear_permiso_mock(codigo="USUARIO_ASIGNAR_ROLES", descripcion="Asignar roles de usuario"),
        crear_permiso_mock(codigo="USUARIO_HABILITAR", descripcion="Habilitar o deshabilitar usuario"),
        crear_permiso_mock(codigo="USUARIO_RESTABLECER_PASSWORD", descripcion="Restablecer contraseña de usuario"),
        crear_permiso_mock(codigo="USUARIO_ELIMINAR", descripcion="Eliminar usuario"),
        crear_permiso_mock(codigo="ADMINISTRAR_ROLES", descripcion="Administrar roles y permisos"),
        crear_permiso_mock(codigo="ADMINISTRAR_POLITICA_PASSWORD", descripcion="Administrar política de contraseñas"),
        crear_permiso_mock(codigo="VER_METRICAS_GERENCIA", descripcion="Ver métricas gerencia"),
        crear_permiso_mock(codigo="VER_METRICAS_EJECUTIVO", descripcion="Ver métricas ejecutivo"),
        crear_permiso_mock(codigo="VER_ALERTAS", descripcion="Ver alertas y notificaciones"),
        crear_permiso_mock(codigo="GESTIONAR_RECORDATORIO_PROPIO", descripcion="Gestionar recordatorios propios"),
        crear_permiso_mock(codigo="GESTIONAR_RECORDATORIO_GLOBAL", descripcion="Gestionar recordatorios de cualquier usuario"),
        crear_permiso_mock(codigo="VER_COMPANIES", descripcion="Consultar companias de seguros"),
        crear_permiso_mock(codigo="VER_PRODUCTOS", descripcion="Consultar productos"),
    ]
    kwargs.setdefault("roles", [crear_rol_mock(codigo="ADMIN", nombre="Administrador", permisos=permisos_admin)])
    return crear_usuario_mock(**kwargs)
