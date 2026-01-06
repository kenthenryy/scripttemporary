# analise_csv/rules/part_rules.py

from ..errors import make_error
from ..helpers import parse_filename

def verificar_partes(files):
    """
    Verifica partes P001, P002
    """
    errors = []
    parts = {}
    total_parts_ref = None

    for f in files:
        meta = parse_filename(f)
        if not meta:
            continue

        prt = meta["part"]
        tot = meta["total_parts"]
        parts[prt] = True

        if total_parts_ref is None:
            total_parts_ref = tot
        elif tot != total_parts_ref:
            errors.append(
                make_error("P001",
                    f"Conflito de qtd de partes: esperava {total_parts_ref}, achou {tot}",
                    arquivo=str(f)
                )
            )

    if total_parts_ref:
        faltando = [i for i in range(1, total_parts_ref+1) if i not in parts]
        if faltando:
            errors.append(
                make_error(
                    "P002",
                    f"Faltam partes: {faltando} (total esperado {total_parts_ref})"
                )
            )

    return errors
