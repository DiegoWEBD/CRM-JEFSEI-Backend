from abc import ABC, abstractmethod
from app.dominio.usuario.usuario import Usuario

class RepositorioUsuarios(ABC):

    @abstractmethod
    def buscar(self, rut: str) -> Usuario | None:
        pass

    @abstractmethod
    def existe_correo(self, correo: str) -> bool:
        pass

    @abstractmethod
    def existe_telefono(self, telefono: str) -> bool:
        pass

    @abstractmethod
    def obtener_todos(self) -> list[Usuario]:
        pass

    @abstractmethod
    def obtener_paginados(
        self,
        texto_busqueda: str | None,
        pagina: int,
        tamano_pagina: int,
    ) -> tuple[list[Usuario], int]:
        pass

    @abstractmethod
    def registrar(self, usuario: Usuario) -> bool:
        pass

    @abstractmethod
    def actualizar(self, usuario: Usuario) -> bool:
        pass

    @abstractmethod
    def actualizar_nombre(self, rut: str, nombre: str) -> bool:
        pass

    @abstractmethod
    def registrar_cambio_password(self, rut: str, password_hash: str) -> bool:
        pass

    @abstractmethod
    def restablecer_password_temporal(self, rut: str, password_hash: str) -> bool:
        """Fija una contraseña temporal y marca el cambio como obligatorio.

        A diferencia de registrar_cambio_password, aquí NO se limpia la
        obligación de cambio: el usuario debe cambiarla en su próximo
        inicio de sesión (decisión D-C).
        """
        pass

    @abstractmethod
    def marcar_cambio_password_obligatorio(self, rut: str, obligatorio: bool) -> bool:
        pass

    @abstractmethod
    def marcar_habilitado(self, rut: str, habilitado: bool) -> bool:
        """Habilita o deshabilita el acceso de un usuario."""
        pass

    @abstractmethod
    def asignar_roles(self, rut: str, codigo_roles: list[str]) -> bool:
        pass

    @abstractmethod
    def eliminar(self, rut: str) -> bool:
        pass

    @abstractmethod
    def usuario_tiene_permiso(self, usuario: Usuario, codigo_permiso: str) -> bool:
        pass