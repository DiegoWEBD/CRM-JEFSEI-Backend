from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.dominio.archivo.archivo import Archivo
from app.dominio.archivo.repositorio_archivos import RepositorioArchivos
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.prospecto.repositorio_prospectos import RepositorioProspectos
from app.dominio.usuario.usuario import Usuario


class ObtenerArchivosProspectoUseCase:

    def __init__(
        self,
        repositorio_archivos: RepositorioArchivos,
        repositorio_prospectos: RepositorioProspectos,
        authorization_service: AuthorizationService,
    ):
        self.repositorio_archivos = repositorio_archivos
        self.repositorio_prospectos = repositorio_prospectos
        self.authorization_service = authorization_service

    def ejecutar(
        self,
        usuario: Usuario,
        id_prospecto: int,
        texto_busqueda: str | None,
        pagina: int,
        tamano_pagina: int,
    ) -> tuple[list[Archivo], int]:
        prospecto = self.repositorio_prospectos.buscar(id_prospecto)

        if prospecto is None:
            raise RecursoNoEncontradoException("No se encontró el prospecto")

        if not self.authorization_service.usuario_puede_ver_archivos_prospecto(usuario, id_prospecto):
            raise UsuarioNoAutorizadoException

        texto_busqueda_normalizado = texto_busqueda.strip() if texto_busqueda else None
        if not texto_busqueda_normalizado:
            texto_busqueda_normalizado = None

        return self.repositorio_archivos.listar_por_prospecto(
            id_prospecto=id_prospecto,
            texto_busqueda=texto_busqueda_normalizado,
            pagina=pagina,
            tamano_pagina=tamano_pagina,
        )
