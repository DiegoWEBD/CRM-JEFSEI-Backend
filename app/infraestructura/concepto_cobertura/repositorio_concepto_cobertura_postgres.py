from app.dominio.concepto_cobertura.concepto_cobertura import (
    ConceptoCobertura,
    ConceptoCoberturaProductoCompany,
)
from app.dominio.concepto_cobertura.repositorio_concepto_cobertura import (
    RepositorioConceptoCobertura,
)
from app.infraestructura.concepto_cobertura.adaptadores.dictrow_concepto_cobertura_adapter import (
    DictRowConceptoCoberturaAdapter,
)
from app.infraestructura.concepto_cobertura.adaptadores.dictrow_concepto_cobertura_producto_company_adapter import (
    DictRowConceptoCoberturaProductoCompanyAdapter,
)
from app.infraestructura.db.conexion import obtener_conexion


class RepositorioConceptoCoberturaPostgres(RepositorioConceptoCobertura):

    def obtener_conceptos(self) -> list[ConceptoCobertura]:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    '''
                    select id, nombre, orden, nota
                    from ConceptoCobertura
                    order by orden, id
                    '''
                )
                rows = cur.fetchall()
                return [DictRowConceptoCoberturaAdapter(row).to_concepto_cobertura() for row in rows]

    def obtener_por_producto_company(
        self, id_company_seguro: int, id_producto: int
    ) -> list[ConceptoCoberturaProductoCompany]:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    '''
                    select id_producto, id_company_seguro, id_concepto, valor, deducible
                    from ConceptoCoberturaProductoCompany
                    where id_company_seguro = %(id_company_seguro)s
                      and id_producto = %(id_producto)s
                    order by id_concepto
                    ''',
                    {
                        'id_company_seguro': id_company_seguro,
                        'id_producto': id_producto,
                    },
                )
                rows = cur.fetchall()
                return [
                    DictRowConceptoCoberturaProductoCompanyAdapter(row).to_concepto_cobertura_producto_company()
                    for row in rows
                ]

    def reemplazar_por_producto_company(
        self,
        id_company_seguro: int,
        id_producto: int,
        valores: list[tuple[int, str, str | None]],
    ) -> None:
        with obtener_conexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    '''
                    delete from ConceptoCoberturaProductoCompany
                    where id_company_seguro = %(id_company_seguro)s
                      and id_producto = %(id_producto)s
                    ''',
                    {
                        'id_company_seguro': id_company_seguro,
                        'id_producto': id_producto,
                    },
                )

                if valores:
                    cur.executemany(
                        '''
                        insert into ConceptoCoberturaProductoCompany
                            (id_producto, id_company_seguro, id_concepto, valor, deducible)
                        values
                            (%(id_producto)s, %(id_company_seguro)s, %(id_concepto)s, %(valor)s, %(deducible)s)
                        ''',
                        [
                            {
                                'id_producto': id_producto,
                                'id_company_seguro': id_company_seguro,
                                'id_concepto': id_concepto,
                                'valor': valor,
                                'deducible': deducible,
                            }
                            for (id_concepto, valor, deducible) in valores
                        ],
                    )
