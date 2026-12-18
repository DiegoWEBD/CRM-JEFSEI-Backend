from psycopg.rows import DictRow

from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura


class DictRowOpcionCoberturaAdapter:

    def __init__(self, row: DictRow):
        self.row = row

    def to_opcion_cobertura(self) -> OpcionCobertura:
        return OpcionCobertura(
            id=self.row['id'],
            tipo_cobertura=self.row['tipo_cobertura'],
            tasa_afecta=self.row['tasa_afecta'],
            tasa_excenta=self.row['tasa_excenta'],
            tasa_politica=self.row['tasa_politica'],
            asistencia_afecta=self.row['asistencia_afecta'],
            asistencia_excenta=self.row['asistencia_excenta'],
            prima_afecta=self.row['prima_afecta'],
            prima_excenta=self.row['prima_excenta'],
            prima_neta=self.row['prima_neta'],
            prima_iva=self.row['prima_iva'],
            prima_bruta=self.row['prima_bruta'],
        )
