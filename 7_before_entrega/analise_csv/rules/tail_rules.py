# analise_csv/rules/tail_rules.py
from decimal import Decimal, InvalidOperation
from ..errors import make_error

def validar_rodape(end_row, soma_d, d_count, arquivo):
    """
    Regras E009, E010, E011
    """
    errors = []

    # E009 – tipo E
    if end_row[0] != "E":
        errors.append(make_error("E009", "Última linha deveria ser tipo E", arquivo))

    # E010 / E011 – total
    try:
        total_e = Decimal(end_row[-1].replace(",", "."))
        if total_e.quantize(Decimal("0.01")) != soma_d.quantize(Decimal("0.01")):
            errors.append(
                make_error(
                    "E011",
                    f"Soma divergente: D={soma_d} vs E={total_e}",
                    arquivo,
                )
            )
    except InvalidOperation:
        errors.append(make_error("E010", "Valor final da linha E inválido", arquivo))

    # ----------------------------------------
    # Verificação da quantidade de registros D
    # informada na linha E (por ex. coluna 2)
    # ----------------------------------------
    if len(end_row) > 1:
        qtd_d_raw = end_row[1]  # ajuste o índice se for outra coluna
        try:
            qtd_d_e = int(qtd_d_raw)
        except (TypeError, ValueError):
            errors.append(
                make_error(
                    "E018",
                    f"Quantidade de registros D inválida na linha E ('{qtd_d_raw}')",
                    arquivo,
                )
            )
        else:
            if qtd_d_e != d_count:
                errors.append(
                    make_error(
                        "E019",
                        f"Quantidade de registros D na linha E ({qtd_d_e}) "
                        f"diferente da contagem de registros D ({d_count})",
                        arquivo,
                    )
                )

    return errors
