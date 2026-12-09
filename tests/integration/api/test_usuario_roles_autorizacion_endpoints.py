from unittest.mock import MagicMock

import pytest

from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.aplicacion.usuario.use_cases.actualizar_roles_usuario import ActualizarRolesUsuarioUseCase
from app.dominio.rol.repositorio_roles import RepositorioRoles
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario
from app.main import app
from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.usuario.deps import get_actualizar_roles_usuario_use_case
from tests.factories.auth_factory import crear_token_mock, headers_auth
from tests.factories.usuario_factory import (
    PASSWORD_PRUEBA,
    crear_permiso_mock,
    crear_rol_mock,
    crear_usuario_mock,
)

RUT_OBJETIVO = '12345678-9'
RUT_EJECUTOR = '11111111-1'

# Permisos que trae el rol GERENTE_GENERAL al que se intenta asignar.
PERMISOS_GERENTE_GENERAL = [
    crear_permiso_mock(codigo='ADMINISTRAR_USUARIOS'),
    crear_permiso_mock(codigo='USUARIO_ELIMINAR'),
]


def _ejecutor(*codigos_permiso) -> Usuario:
    permisos = [crear_permiso_mock(codigo=codigo) for codigo in codigos_permiso]
    return crear_usuario_mock(rut=RUT_EJECUTOR, roles=[crear_rol_mock(permisos=permisos)])


@pytest.fixture
def headers_auth_validos():
    return headers_auth(crear_token_mock())


@pytest.fixture
def usuario_holder():
    # Con USUARIO_ASIGNAR_ROLES pasa el gate del endpoint; el techo se evalúa aparte.
    return {'usuario': _ejecutor('USUARIO_ASIGNAR_ROLES', 'VER_ALERTAS')}


@pytest.fixture
def client(usuario_holder):
    repositorio_usuarios = MagicMock(spec=RepositorioUsuarios)
    repositorio_usuarios.buscar.return_value = crear_usuario_mock(rut=RUT_OBJETIVO)
    repositorio_usuarios.asignar_roles.return_value = True

    repositorio_roles = MagicMock(spec=RepositorioRoles)
    repositorio_roles.obtener_todos.return_value = [
        crear_rol_mock(codigo='GERENTE_GENERAL'),
    ]
    repositorio_roles.obtener_con_permisos.return_value = [
        crear_rol_mock(codigo='GERENTE_GENERAL', permisos=PERMISOS_GERENTE_GENERAL),
    ]

    authorization_service = AuthorizationService(
        authorization_repository=MagicMock(),
        repositorio_prospectos=MagicMock(),
        repositorio_usuarios=MagicMock(),
        repositorio_procesos_comerciales=MagicMock(),
        repositorio_solicitudes_cotizacion=MagicMock(),
        repositorio_roles=repositorio_roles,
    )

    use_case = ActualizarRolesUsuarioUseCase(
        repositorio_usuarios,
        repositorio_roles,
        MagicMock(spec=ServicioAuditoria),
        authorization_service,
    )

    def override_get_current_user():
        return usuario_holder['usuario']

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_actualizar_roles_usuario_use_case] = lambda: use_case

    from starlette.testclient import TestClient

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.mark.integration
class TestRolesAutorizacionEndpoint:
    """Fase 1.1 (techo) y 1.2 (auto-rol) sobre PUT /usuarios/{rut}/roles."""

    def test_asignar_rol_superior_sin_administrar_roles_retorna_403(
        self, client, headers_auth_validos
    ):
        response = client.put(
            f'/usuarios/{RUT_OBJETIVO}/roles',
            json={
                'codigo_roles': ['GERENTE_GENERAL'],
                'contrasena_reautenticacion': PASSWORD_PRUEBA,
            },
            headers=headers_auth_validos,
        )

        assert response.status_code == 403

    def test_administrar_roles_permite_asignar_rol_superior(
        self, client, usuario_holder, headers_auth_validos
    ):
        usuario_holder['usuario'] = _ejecutor(
            'USUARIO_ASIGNAR_ROLES', 'ADMINISTRAR_ROLES'
        )

        response = client.put(
            f'/usuarios/{RUT_OBJETIVO}/roles',
            json={
                'codigo_roles': ['GERENTE_GENERAL'],
                'contrasena_reautenticacion': PASSWORD_PRUEBA,
            },
            headers=headers_auth_validos,
        )

        assert response.status_code == 200

    def test_asignar_roles_a_si_mismo_retorna_409(
        self, client, usuario_holder, headers_auth_validos
    ):
        usuario_holder['usuario'] = _ejecutor(
            'USUARIO_ASIGNAR_ROLES', 'ADMINISTRAR_ROLES'
        )
        # El ejecutor es también el objetivo: auto-asignación.
        usuario_holder['usuario'].rut = RUT_OBJETIVO

        response = client.put(
            f'/usuarios/{RUT_OBJETIVO}/roles',
            json={
                'codigo_roles': ['GERENTE_GENERAL'],
                'contrasena_reautenticacion': PASSWORD_PRUEBA,
            },
            headers=headers_auth_validos,
        )

        assert response.status_code == 409

    def test_reautenticacion_incorrecta_retorna_403(
        self, client, usuario_holder, headers_auth_validos
    ):
        """L-10: sin la contraseña correcta del actor, la acción sensible se rechaza."""
        usuario_holder['usuario'] = _ejecutor(
            'USUARIO_ASIGNAR_ROLES', 'ADMINISTRAR_ROLES'
        )

        response = client.put(
            f'/usuarios/{RUT_OBJETIVO}/roles',
            json={
                'codigo_roles': ['GERENTE_GENERAL'],
                'contrasena_reautenticacion': 'password-incorrecta',
            },
            headers=headers_auth_validos,
        )

        assert response.status_code == 403
