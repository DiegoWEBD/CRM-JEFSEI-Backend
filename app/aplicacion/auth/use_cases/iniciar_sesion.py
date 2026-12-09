from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.auth.authentication_service import AuthenticationService
from app.aplicacion.auth.dtos.iniciar_sesion_response_dto import IniciarSesionResponseDTO
from app.dominio.auditoria.eventos_auditoria import EventoAuditoria, ResultadoAuditoria
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.core.config import settings

# Hash bcrypt válido usado solo para consumir el mismo tiempo de verificación
# cuando el usuario no existe o no tiene contraseña (CWE-204: la existencia de
# la cuenta no debe filtrarse por diferencia de tiempos). No corresponde a
# ninguna contraseña real.
_HASH_FICTICIO = '$2b$12$LwtptXY3Cjuo1aQNuzLI9OITtL5bp59dgnXv.uptXZxHaJGOZygvK'


class IniciarSesionUseCase:

    def __init__(
        self,
        repositorio_usuarios: RepositorioUsuarios,
        authentication_service: AuthenticationService,
        servicio_auditoria: ServicioAuditoria,
    ):
        self.repositorio_usuarios = repositorio_usuarios
        self.authentication_service = authentication_service
        self.servicio_auditoria = servicio_auditoria

    def execute(self, rut: str, password: str, contexto: ContextoPeticion) -> IniciarSesionResponseDTO | None:
        usuario = self.repositorio_usuarios.buscar(rut)

        # Verificar SIEMPRE contra un hash (el real o uno ficticio) para que el
        # tiempo de respuesta no delate si la cuenta existe (CWE-204).
        hash_para_verificar = (
            usuario.password_hash
            if usuario is not None and usuario.password_hash is not None
            else _HASH_FICTICIO
        )
        password_valida = self.authentication_service.verificar_password(
            password, hash_para_verificar
        )

        credenciales_validas = (
            usuario is not None
            and usuario.password_hash is not None
            and usuario.habilitado
            and not usuario.eliminado
            and password_valida
        )

        if not usuario or not credenciales_validas:
            self.servicio_auditoria.registrar_autenticacion(
                evento=EventoAuditoria.LOGIN_FALLIDO,
                resultado=ResultadoAuditoria.FALLIDO,
                contexto=contexto,
                rut_usuario=rut,
                detalle='Credenciales inválidas',
            )
            return None

        # Crea sesión + access token + refresh token en una sola operación.
        # Los claims (nombre, roles y permisos) los arma el servicio a
        # partir del usuario: es el mismo camino que usa el refresh.
        access_token, refresh_token = self.authentication_service.crear_sesion_y_tokens(
            usuario=usuario,
            ip=contexto.ip_origen,
            user_agent=contexto.user_agent,
        )

        self.servicio_auditoria.registrar_autenticacion(
            evento=EventoAuditoria.LOGIN_EXITOSO,
            resultado=ResultadoAuditoria.EXITO,
            contexto=contexto,
            rut_usuario=usuario.rut,
            nombre_usuario=usuario.nombre,
        )

        return IniciarSesionResponseDTO(
            access_token=access_token,
            refresh_token=refresh_token,
            usuario=usuario,
            expire_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        )
