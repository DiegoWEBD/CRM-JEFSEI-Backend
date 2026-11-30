import pytest
from unittest.mock import MagicMock

from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.usuario.use_cases.forzar_cambio_password import (
    EVENTO_FORZAR_CAMBIO_PASSWORD,
    ForzarCambioPasswordUseCase,
)
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from tests.factories.usuario_factory import crear_usuario_mock

RUT = '12345678-9'


@pytest.fixture
def repositorio_mock():
    return MagicMock(spec=RepositorioUsuarios)


@pytest.fixture
def servicio_auditoria_mock():
    return MagicMock(spec=ServicioAuditoria)


@pytest.fixture
def contexto():
    return ContextoPeticion(ip_origen='127.0.0.1', user_agent='pytest', id_peticion='test-1')


@pytest.mark.unit
class TestForzarCambioPasswordUseCase:

    def test_forzar_cambio_exitoso(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_cambio_password_obligatorio.return_value = True
        ejecutor = crear_usuario_mock(rut='87654321-0', nombre='Admin')

        uc = ForzarCambioPasswordUseCase(repositorio_mock, servicio_auditoria_mock)
        resultado = uc.ejecutar(
            rut=RUT,
            obligatorio=True,
            usuario_ejecutor=ejecutor,
            contexto=contexto,
        )

        assert resultado is True
        repositorio_mock.marcar_cambio_password_obligatorio.assert_called_once_with(
            RUT, True
        )
        servicio_auditoria_mock.registrar_accion_negocio.assert_called_once()
        kwargs = servicio_auditoria_mock.registrar_accion_negocio.call_args.kwargs
        assert kwargs['evento'] == EVENTO_FORZAR_CAMBIO_PASSWORD
        assert kwargs['entidad_tipo'] == 'USUARIO'
        assert kwargs['entidad_id'] == RUT
        assert kwargs['rut_usuario'] == '87654321-0'
        assert 'Forzó el cambio de contraseña' in kwargs['detalle']

    def test_quitar_obligacion_exitoso(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_cambio_password_obligatorio.return_value = True

        uc = ForzarCambioPasswordUseCase(repositorio_mock, servicio_auditoria_mock)
        resultado = uc.ejecutar(
            rut=RUT,
            obligatorio=False,
            usuario_ejecutor=crear_usuario_mock(),
            contexto=contexto,
        )

        assert resultado is True
        repositorio_mock.marcar_cambio_password_obligatorio.assert_called_once_with(
            RUT, False
        )
        kwargs = servicio_auditoria_mock.registrar_accion_negocio.call_args.kwargs
        assert 'Quitó la obligación' in kwargs['detalle']

    def test_usuario_no_existe(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.buscar.return_value = None

        uc = ForzarCambioPasswordUseCase(repositorio_mock, servicio_auditoria_mock)

        with pytest.raises(RecursoNoEncontradoException, match='El usuario no existe'):
            uc.ejecutar(
                rut='99999999-9',
                obligatorio=True,
                usuario_ejecutor=crear_usuario_mock(),
                contexto=contexto,
            )

        repositorio_mock.marcar_cambio_password_obligatorio.assert_not_called()
        servicio_auditoria_mock.registrar_accion_negocio.assert_not_called()

    def test_usuario_eliminado_es_rechazado(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.buscar.return_value = crear_usuario_mock(eliminado=True)

        uc = ForzarCambioPasswordUseCase(repositorio_mock, servicio_auditoria_mock)

        with pytest.raises(RecursoNoEncontradoException):
            uc.ejecutar(
                rut=RUT,
                obligatorio=True,
                usuario_ejecutor=crear_usuario_mock(),
                contexto=contexto,
            )

    def test_fallo_de_repositorio_no_audita(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_cambio_password_obligatorio.return_value = False

        uc = ForzarCambioPasswordUseCase(repositorio_mock, servicio_auditoria_mock)
        resultado = uc.ejecutar(
            rut=RUT,
            obligatorio=True,
            usuario_ejecutor=crear_usuario_mock(),
            contexto=contexto,
        )

        assert resultado is False
        servicio_auditoria_mock.registrar_accion_negocio.assert_not_called()
