from pydantic import BaseModel, field_validator


class HabilitarUsuarioRequest(BaseModel):
    habilitado: bool

    @field_validator('habilitado')
    @classmethod
    def validar_habilitado(cls, v: bool) -> bool:
        if not isinstance(v, bool):
            raise ValueError('habilitado debe ser un booleano')
        return v
