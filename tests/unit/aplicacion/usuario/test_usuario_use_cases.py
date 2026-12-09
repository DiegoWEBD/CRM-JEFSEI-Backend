"""Tests de los casos de uso de gestión de usuarios.

Decisiones D-B, D-C y D-1a: el alta no recibe roles ni contraseña, la
contraseña temporal la genera el sistema, y la edición de datos básicos
no toca contraseña, roles ni habilitado.
"""

from unittest.mock import MagicMock

import pytest

from app.aplicacion.usuario.use_cases.actualizar_usuario import ActualizarUsuarioUseCase
from app.aplicacion.usuario.use_cases.habilitar_usuario import HabilitarUsuarioUseCase
from app.aplicacion.usuario.use_cases.obtener_usuario import ObtenerUsuarioUseCase
from app.aplicacion.usuario.use_cases.obtener_usuarios import ObtenerUsuariosUseCase
from app.aplicacion.usuario.use_cases.registrar_usuario import RegistrarUsuarioUseCase
from app.aplicacion.usuario.use_cases.restablecer_password_temporal import RestablecerPasswordTemporalUseCase
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.recurso_ya_existe import RecursoYaExisteException
from app.dominio.usuario.generar_password_temporal import generar_password_temporal

from tests.factories.usuario_factory import crear_usuario_mock


@pytest.fixture
def repositorio_mock():
    return MagicMock()


@pytest.fixture
def auth_service_mock():
    mock = MagicMock()
    mock.hash_password.return_value = "hash-generado"
    return mock


@pytest.fixture
def auditoria_mock():
    return MagicMock()


@pytest.fixture
def contexto_mock():
    return MagicMock()


class TestGenerarPasswordTemporal:

    def test_cumple_politica(self):
        from app.dominio.usuario.validar_password import validar_fortaleza_password

        for _ in range(20):
            password = generar_password_temporal()
            validar_fortaleza_password(password)

    def test_longitud_minima(self):
        with pytest.raises(ValueError):
            generar_password_temporal(longitud=8)

    def test_incluye_mayuscula_minuscula_y_digito(self):
        for _ in range(20):
            password = generar_password_temporal()
            assert any(c.isupper() for c in password)
            assert any(c.islower() for c in password)
            assert any(c.isdigit() for c in password)


class TestRegistrarUsuarioUseCase:

    def test_registrar_exitoso(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = None
        repositorio_mock.existe_correo.return_value = False
        repositorio_mock.existe_telefono.return_value = False
        repositorio_mock.registrar.return_value = True

        uc = RegistrarUsuarioUseCase(repositorio_mock, auth_service_mock)

        registrado, contrasena_temporal = uc.ejecutar(
            rut="12345678-9",
            nombre="Juan Pérez",
            correo="juan@ejemplo.cl",
            telefono="+56912345678",
            id_sucursal=1,
            meta_mensual_uf=100,
            porcentaje_comision=10.0,
        )

        assert registrado is True
        assert contrasena_temporal
        assert auth_service_mock.hash_password.called

    def test_registrar_rut_duplicado(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()

        uc = RegistrarUsuarioUseCase(repositorio_mock, auth_service_mock)

        with pytest.raises(RecursoYaExisteException):
            uc.ejecutar(
                rut="12345678-9",
                nombre="Juan Pérez",
                correo="juan@ejemplo.cl",
                telefono="+56912345678",
                id_sucursal=1,
                meta_mensual_uf=100,
                porcentaje_comision=10.0,
            )

    def test_registrar_correo_duplicado(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = None
        repositorio_mock.existe_correo.return_value = True

        uc = RegistrarUsuarioUseCase(repositorio_mock, auth_service_mock)

        with pytest.raises(RecursoYaExisteException):
            uc.ejecutar(
                rut="12345678-9",
                nombre="Juan Pérez",
                correo="juan@ejemplo.cl",
                telefono="+56912345678",
                id_sucursal=1,
                meta_mensual_uf=100,
                porcentaje_comision=10.0,
            )

    def test_registrar_telefono_duplicado(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = None
        repositorio_mock.existe_correo.return_value = False
        repositorio_mock.existe_telefono.return_value = True

        uc = RegistrarUsuarioUseCase(repositorio_mock, auth_service_mock)

        with pytest.raises(RecursoYaExisteException):
            uc.ejecutar(
                rut="12345678-9",
                nombre="Juan Pérez",
                correo="juan@ejemplo.cl",
                telefono="+56912345678",
                id_sucursal=1,
                meta_mensual_uf=100,
                porcentaje_comision=10.0,
            )

    def test_registrar_sin_roles_es_valido(self, repositorio_mock, auth_service_mock):
        """D-B: el usuario se crea sin roles."""
        repositorio_mock.buscar.return_value = None
        repositorio_mock.existe_correo.return_value = False
        repositorio_mock.existe_telefono.return_value = False
        repositorio_mock.registrar.return_value = True

        uc = RegistrarUsuarioUseCase(repositorio_mock, auth_service_mock)

        registrado, _ = uc.ejecutar(
            rut="12345678-9",
            nombre="Juan Pérez",
            correo="juan@ejemplo.cl",
            telefono="+56912345678",
            id_sucursal=1,
            meta_mensual_uf=100,
            porcentaje_comision=10.0,
        )

        assert registrado is True

    def test_registrar_hashea_password_temporal(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = None
        repositorio_mock.existe_correo.return_value = False
        repositorio_mock.existe_telefono.return_value = False
        repositorio_mock.registrar.return_value = True

        uc = RegistrarUsuarioUseCase(repositorio_mock, auth_service_mock)

        uc.ejecutar(
            rut="12345678-9",
            nombre="Juan Pérez",
            correo="juan@ejemplo.cl",
            telefono="+56912345678",
            id_sucursal=1,
            meta_mensual_uf=100,
            porcentaje_comision=10.0,
        )

        # La contraseña temporal se genera, no se recibe. Se hashéa antes de persistir.
        assert auth_service_mock.hash_password.called
        repositorio_mock.registrar.assert_called_once()


class TestActualizarUsuarioUseCase:

    def test_actualizar_exitoso(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.existe_correo.return_value = False
        repositorio_mock.existe_telefono.return_value = False
        repositorio_mock.actualizar.return_value = True

        uc = ActualizarUsuarioUseCase(repositorio_mock, auth_service_mock)

        resultado = uc.ejecutar(
            rut="12345678-9",
            nombre="Juan Pérez",
            correo="juan@ejemplo.cl",
            telefono="+56912345678",
            id_sucursal=1,
            meta_mensual_uf=100,
            porcentaje_comision=10.0,
        )

        assert resultado is True

    def test_actualizar_usuario_no_encontrado(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = None

        uc = ActualizarUsuarioUseCase(repositorio_mock, auth_service_mock)

        with pytest.raises(RecursoNoEncontradoException):
            uc.ejecutar(
                rut="12345678-9",
                nombre="Juan Pérez",
                correo="juan@ejemplo.cl",
                telefono="+56912345678",
                id_sucursal=1,
                meta_mensual_uf=100,
                porcentaje_comision=10.0,
            )

    def test_actualizar_correo_duplicado(self, repositorio_mock, auth_service_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock(correo="otro@ejemplo.cl")
        repositorio_mock.existe_correo.return_value = True

        uc = ActualizarUsuarioUseCase(repositorio_mock, auth_service_mock)

        with pytest.raises(RecursoYaExisteException):
            uc.ejecutar(
                rut="12345678-9",
                nombre="Juan Pérez",
                correo="juan@ejemplo.cl",
                telefono="+56912345678",
                id_sucursal=1,
                meta_mensual_uf=100,
                porcentaje_comision=10.0,
            )

    def test_actualizar_no_toca_password_roles_ni_habilitado(self, repositorio_mock, auth_service_mock):
        """M-08: la edición de datos básicos no cambia contraseña, roles ni habilitado."""
        existente = crear_usuario_mock()
        repositorio_mock.buscar.return_value = existente
        repositorio_mock.existe_correo.return_value = False
        repositorio_mock.existe_telefono.return_value = False
        repositorio_mock.actualizar.return_value = True

        uc = ActualizarUsuarioUseCase(repositorio_mock, auth_service_mock)

        uc.ejecutar(
            rut="12345678-9",
            nombre="Juan Pérez",
            correo="juan@ejemplo.cl",
            telefono="+56912345678",
            id_sucursal=1,
            meta_mensual_uf=100,
            porcentaje_comision=10.0,
        )

        # No se hashéa nada, no se tocan roles y no se revocan sesiones
        assert not auth_service_mock.hash_password.called
        repositorio_mock.asignar_roles.assert_not_called()
        auth_service_mock.revocar_todas_las_sesiones_excepto.assert_not_called()


class TestRestablecerPasswordTemporalUseCase:

    def test_restablecer_exitoso(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.restablecer_password_temporal.return_value = True

        uc = RestablecerPasswordTemporalUseCase(
            repositorio_mock, auth_service_mock, auditoria_mock
        )

        ok, contrasena = uc.ejecutar(
            rut="12345678-9",
            usuario_ejecutor_rut="11111111-1",
            usuario_ejecutor_nombre="Admin",
            contexto=contexto_mock,
        )

        assert ok is True
        assert contrasena
        repositorio_mock.restablecer_password_temporal.assert_called_once()
        auth_service_mock.revocar_todas_las_sesiones.assert_called_once()

    def test_restablecer_usuario_no_encontrado(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = None

        uc = RestablecerPasswordTemporalUseCase(
            repositorio_mock, auth_service_mock, auditoria_mock
        )

        with pytest.raises(RecursoNoEncontradoException):
            uc.ejecutar(
                rut="12345678-9",
                usuario_ejecutor_rut="11111111-1",
                usuario_ejecutor_nombre="Admin",
                contexto=contexto_mock,
            )

    def test_restablecer_no_registra_password_en_auditoria(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.restablecer_password_temporal.return_value = True

        uc = RestablecerPasswordTemporalUseCase(
            repositorio_mock, auth_service_mock, auditoria_mock
        )

        ok, contrasena = uc.ejecutar(
            rut="12345678-9",
            usuario_ejecutor_rut="11111111-1",
            usuario_ejecutor_nombre="Admin",
            contexto=contexto_mock,
        )

        # La contraseña no debe aparecer en el detalle de auditoría
        detalle = auditoria_mock.registrar_accion_negocio.call_args.kwargs.get('detalle', '')
        assert contrasena not in detalle


class TestHabilitarUsuarioUseCase:

    def test_habilitar_exitoso(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_habilitado.return_value = True

        uc = HabilitarUsuarioUseCase(repositorio_mock, auth_service_mock, auditoria_mock)

        resultado = uc.ejecutar(
            rut="12345678-9",
            habilitado=True,
            usuario_ejecutor_rut="11111111-1",
            usuario_ejecutor_nombre="Admin",
            contexto=contexto_mock,
        )

        assert resultado is True
        repositorio_mock.marcar_habilitado.assert_called_once_with("12345678-9", True)

    def test_deshabilitar_revoca_sesiones(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_habilitado.return_value = True

        uc = HabilitarUsuarioUseCase(repositorio_mock, auth_service_mock, auditoria_mock)

        uc.ejecutar(
            rut="12345678-9",
            habilitado=False,
            usuario_ejecutor_rut="11111111-1",
            usuario_ejecutor_nombre="Admin",
            contexto=contexto_mock,
        )

        auth_service_mock.revocar_todas_las_sesiones.assert_called_once()

    def test_habilitar_no_revoca_sesiones(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = crear_usuario_mock()
        repositorio_mock.marcar_habilitado.return_value = True

        uc = HabilitarUsuarioUseCase(repositorio_mock, auth_service_mock, auditoria_mock)

        uc.ejecutar(
            rut="12345678-9",
            habilitado=True,
            usuario_ejecutor_rut="11111111-1",
            usuario_ejecutor_nombre="Admin",
            contexto=contexto_mock,
        )

        auth_service_mock.revocar_todas_las_sesiones.assert_not_called()

    def test_habilitar_usuario_no_encontrado(self, repositorio_mock, auth_service_mock, auditoria_mock, contexto_mock):
        repositorio_mock.buscar.return_value = None

        uc = HabilitarUsuarioUseCase(repositorio_mock, auth_service_mock, auditoria_mock)

        with pytest.raises(RecursoNoEncontradoException):
            uc.ejecutar(
                rut="12345678-9",
                habilitado=True,
                usuario_ejecutor_rut="11111111-1",
                usuario_ejecutor_nombre="Admin",
                contexto=contexto_mock,
            )
