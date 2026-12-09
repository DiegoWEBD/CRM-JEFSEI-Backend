from unittest.mock import MagicMock

import pytest

from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.aplicacion.usuario.use_cases.actualizar_roles_usuario import ActualizarRolesUsuarioUseCase
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.rol.repositorio_roles import RepositorioRoles
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from tests.factories.usuario_factory import (
    crear_rol_mock,
    crear_usuario_admin_mock,
    crear_usuario_mock,
)


@pytest.fixture
def repositorio_usuarios_mock():
    return MagicMock(spec=RepositorioUsuarios)


@pytest.fixture
def repositorio_roles_mock():
    return MagicMock(spec=RepositorioRoles)


@pytest.fixture
def servicio_auditoria_mock():
    return MagicMock(spec=ServicioAuditoria)


@pytest.fixture
def authorization_service_mock():
    mock = MagicMock(spec=AuthorizationService)
    mock.usuario_puede_asignar_roles.return_value = True
    return mock


@pytest.fixture
def contexto():
    return ContextoPeticion(ip_origen='127.0.0.1', user_agent='pytest', id_peticion='test-1')


def _uc(
    repositorio_usuarios_mock,
    repositorio_roles_mock,
    servicio_auditoria_mock,
    authorization_service_mock,
):
    return ActualizarRolesUsuarioUseCase(
        repositorio_usuarios_mock,
        repositorio_roles_mock,
        servicio_auditoria_mock,
        authorization_service_mock,
    )


@pytest.mark.unit
class TestActualizarRolesUsuarioUseCase:

    def test_actualizacion_exitosa(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        repositorio_usuarios_mock.buscar.return_value = crear_usuario_mock()
        repositorio_roles_mock.obtener_todos.return_value = [
            crear_rol_mock(codigo='GERENTE_GENERAL'),
            crear_rol_mock(codigo='EJECUTIVO_COMERCIAL'),
        ]
        repositorio_usuarios_mock.asignar_roles.return_value = True

        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)
        resultado = uc.ejecutar(
            rut='12345678-9',
            codigo_roles=['GERENTE_GENERAL'],
            usuario_ejecutor=crear_usuario_admin_mock(rut='11111111-1'),
            contexto=contexto,
        )

        assert resultado is True
        repositorio_usuarios_mock.asignar_roles.assert_called_once_with(
            '12345678-9', ['GERENTE_GENERAL']
        )
        servicio_auditoria_mock.registrar_accion_negocio.assert_called_once()

    def test_sin_roles_es_conflicto(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)

        with pytest.raises(ConflictoEnAccionException, match='Debe asignar al menos un rol'):
            uc.ejecutar(
                rut='12345678-9',
                codigo_roles=[],
                usuario_ejecutor=crear_usuario_admin_mock(rut='11111111-1'),
                contexto=contexto,
            )

    def test_usuario_no_existe(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        repositorio_usuarios_mock.buscar.return_value = None

        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)

        with pytest.raises(RecursoNoEncontradoException, match='El usuario no existe'):
            uc.ejecutar(
                rut='99999999-9',
                codigo_roles=['GERENTE_GENERAL'],
                usuario_ejecutor=crear_usuario_admin_mock(rut='11111111-1'),
                contexto=contexto,
            )

    def test_usuario_eliminado(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        repositorio_usuarios_mock.buscar.return_value = crear_usuario_mock(eliminado=True)

        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)

        with pytest.raises(RecursoNoEncontradoException, match='El usuario no existe'):
            uc.ejecutar(
                rut='12345678-9',
                codigo_roles=['GERENTE_GENERAL'],
                usuario_ejecutor=crear_usuario_admin_mock(rut='11111111-1'),
                contexto=contexto,
            )

    def test_rol_invalido(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        repositorio_usuarios_mock.buscar.return_value = crear_usuario_mock()
        repositorio_roles_mock.obtener_todos.return_value = [
            crear_rol_mock(codigo='GERENTE_GENERAL'),
        ]

        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)

        with pytest.raises(DatoInvalidoException, match='Roles no válidos: FANTASMA'):
            uc.ejecutar(
                rut='12345678-9',
                codigo_roles=['FANTASMA'],
                usuario_ejecutor=crear_usuario_admin_mock(rut='11111111-1'),
                contexto=contexto,
            )

        repositorio_usuarios_mock.asignar_roles.assert_not_called()

    def test_auto_asignacion_de_roles_es_conflicto(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        """Fase 1.2: nadie modifica sus propios roles."""
        repositorio_usuarios_mock.buscar.return_value = crear_usuario_mock()
        repositorio_roles_mock.obtener_todos.return_value = [
            crear_rol_mock(codigo='GERENTE_GENERAL'),
        ]

        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)

        with pytest.raises(ConflictoEnAccionException, match='sus propios roles'):
            uc.ejecutar(
                rut='12345678-9',
                codigo_roles=['GERENTE_GENERAL'],
                usuario_ejecutor=crear_usuario_admin_mock(rut='12345678-9'),
                contexto=contexto,
            )

        repositorio_usuarios_mock.asignar_roles.assert_not_called()

    def test_techo_de_privilegios_bloquea_escalada(
        self, repositorio_usuarios_mock, repositorio_roles_mock,
        servicio_auditoria_mock, authorization_service_mock, contexto
    ):
        """Fase 1.1: sin ADMINISTRAR_ROLES no se asignan roles por encima de lo propio."""
        repositorio_usuarios_mock.buscar.return_value = crear_usuario_mock()
        repositorio_roles_mock.obtener_todos.return_value = [
            crear_rol_mock(codigo='GERENTE_GENERAL'),
        ]
        authorization_service_mock.usuario_puede_asignar_roles.return_value = False

        uc = _uc(repositorio_usuarios_mock, repositorio_roles_mock,
                 servicio_auditoria_mock, authorization_service_mock)

        with pytest.raises(UsuarioNoAutorizadoException, match='permisos superiores'):
            uc.ejecutar(
                rut='12345678-9',
                codigo_roles=['GERENTE_GENERAL'],
                usuario_ejecutor=crear_usuario_admin_mock(rut='11111111-1'),
                contexto=contexto,
            )

        repositorio_usuarios_mock.asignar_roles.assert_not_called()
