# analise_csv/rules/header_rules.py

from ..errors import make_error

def validar_header(header, meta, arquivo):
    """
    Regras E001, E002, E003, E014 (header + existência mínima)
    """
    errors = []

    # E001 – tipo A
    if header[0] != "A":
        errors.append(
            make_error("E001",
                f"Tipo do header inválido, esperado 'A', encontrado '{header[0]}'",
                arquivo
            )
        )

    # E002 / E003 – colunas 5 e 6 (parte e total)
    try:
        col_part = int(header[4])
        col_total = int(header[5])
        if col_part != meta["part"] or col_total != meta["total_parts"]:
            errors.append(
                make_error("E002",
                    f"Partes divergentes: header=({col_part}/{col_total}) "
                    f"name=({meta['part']}/{meta['total_parts']})",
                    arquivo
                )
            )
    except:
        errors.append(
            make_error("E003", "Erro ao interpretar colunas 5 e 6", arquivo)
        )

    return errors
