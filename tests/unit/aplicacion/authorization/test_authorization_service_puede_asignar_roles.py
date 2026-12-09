from unittest.mock import MagicMock

import pytest

from app.aplicacion.authorization.authorization_service import AuthorizationService
from tests.factories.usuario_factory import (
    crear_permiso_mock,
    crear_rol_mock,
    crear_usuario_mock,
)


def _servicio(roles_con_permisos):
    repositorio_roles = MagicMock()
    repositorio_roles.obtener_con_permisos.return_value = roles_con_permisos
    return AuthorizationService(
        authorization_repository=MagicMock(),
        repositorio_prospectos=MagicMock(),
        repositorio_usuarios=MagicMock(),
        repositorio_procesos_comerciales=MagicMock(),
        repositorio_solicitudes_cotizacion=MagicMock(),
        repositorio_roles=repositorio_roles,
    )


def _ejecutor(*codigos_permiso):
    permisos = [crear_permiso_mock(codigo=codigo) for codigo in codigos_permiso]
    return crear_usuario_mock(roles=[crear_rol_mock(permisos=permisos)])


@pytest.mark.unit
class TestUsuarioPuedeAsignarRoles:
    """Fase 1.1 — techo de privilegios al asignar roles."""

    def test_administrar_roles_permite_cualquier_rol(self):
        servicio = _servicio([
            crear_rol_mock(
                codigo='GERENTE_GENERAL',
                permisos=[crear_permiso_mock(codigo='ADMINISTRAR_USUARIOS')],
            ),
        ])

        resultado = servicio.usuario_puede_asignar_roles(
            _ejecutor('ADMINISTRAR_ROLES'), ['GERENTE_GENERAL']
        )

        assert resultado is True

    def test_permisos_subconjunto_estan_permitidos(self):
        servicio = _servicio([
            crear_rol_mock(
                codigo='EJECUTIVO_COMERCIAL',
                permisos=[crear_permiso_mock(codigo='VER_ALERTAS')],
            ),
        ])

        resultado = servicio.usuario_puede_asignar_roles(
            _ejecutor('VER_ALERTAS', 'VER_METRICAS'), ['EJECUTIVO_COMERCIAL']
        )

        assert resultado is True

    def test_permiso_ajeno_queda_bloqueado(self):
        servicio = _servicio([
            crear_rol_mock(
                codigo='GERENTE_GENERAL',
                permisos=[crear_permiso_mock(codigo='ADMINISTRAR_USUARIOS')],
            ),
        ])

        resultado = servicio.usuario_puede_asignar_roles(
            _ejecutor('VER_ALERTAS'), ['GERENTE_GENERAL']
        )

        assert resultado is False
