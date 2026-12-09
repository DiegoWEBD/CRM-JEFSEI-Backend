from unittest.mock import MagicMock

import pytest

from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.auth.authentication_service import AuthenticationService
from app.aplicacion.usuario.use_cases.eliminar_usuario import EliminarUsuarioUseCase
from app.aplicacion.usuario.use_cases.habilitar_usuario import HabilitarUsuarioUseCase
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from tests.factories.usuario_factory import crear_usuario_mock


@pytest.fixture
def repositorio_mock():
    return MagicMock(spec=RepositorioUsuarios)


@pytest.fixture
def auth_service_mock():
    return MagicMock(spec=AuthenticationService)


@pytest.fixture
def auditoria_mock():
    return MagicMock(spec=ServicioAuditoria)


@pytest.fixture
def contexto_mock():
    return ContextoPeticion(ip_origen='127.0.0.1', user_agent='pytest', id_peticion='test-1')


@pytest.mark.unit
class TestAutogestionDeCuenta:
    """Fase 1.2 — un usuario no deshabilita ni elimina su propia cuenta."""

    def test_deshabilitar_propia_cuenta_es_conflicto(
        self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock
    ):
        repositorio_mock.buscar.return_value = crear_usuario_mock()

        uc = HabilitarUsuarioUseCase(repositorio_mock, auth_service_mock, auditoria_mock)

        with pytest.raises(ConflictoEnAccionException, match='su propia cuenta'):
            uc.ejecutar(
                rut='12345678-9',
                habilitado=False,
                usuario_ejecutor_rut='12345678-9',
                usuario_ejecutor_nombre='Yo Mismo',
                contexto=contexto_mock,
            )

        repositorio_mock.marcar_habilitado.assert_not_called()

    def test_habilitar_propia_cuenta_si_es_permitido(
        self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock
    ):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_habilitado.return_value = True

        uc = HabilitarUsuarioUseCase(repositorio_mock, auth_service_mock, auditoria_mock)

        resultado = uc.ejecutar(
            rut='12345678-9',
            habilitado=True,
            usuario_ejecutor_rut='12345678-9',
            usuario_ejecutor_nombre='Yo Mismo',
            contexto=contexto_mock,
        )

        assert resultado is True

    def test_eliminar_propia_cuenta_es_conflicto(self, repositorio_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()

        uc = EliminarUsuarioUseCase(repositorio_mock)

        with pytest.raises(ConflictoEnAccionException, match='su propia cuenta'):
            uc.ejecutar(rut='12345678-9', usuario_ejecutor_rut='12345678-9')

        repositorio_mock.eliminar.assert_not_called()

    def test_eliminar_cuenta_ajena_si_es_permitido(self, repositorio_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()

        uc = EliminarUsuarioUseCase(repositorio_mock)

        uc.ejecutar(rut='12345678-9', usuario_ejecutor_rut='11111111-1')

        repositorio_mock.eliminar.assert_called_once_with('12345678-9')
