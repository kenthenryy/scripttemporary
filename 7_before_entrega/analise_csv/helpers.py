# analise_csv/helpers.py

import re
from decimal import Decimal
from pathlib import Path

FILE_RE = re.compile(
    r"^(?P<yyyymm>\d{6})_(?P<cnpj>\d+?)_(?P<p1>\d{2})(?P<p2>\d{2})\.csv$"
)


def parse_filename(path: Path) -> dict | None:
    m = FILE_RE.match(path.name)
    if not m:
        return None
    return {
        "yyyymm": m.group("yyyymm"),
        "cnpj": m.group("cnpj"),
        "part": int(m.group("p1")),
        "total_parts": int(m.group("p2")),
    }


def clean_cnpj(cnpj: str) -> str:
    return re.sub(r"\D", "", cnpj or "")


def fmt_cnpj(cnpj: str) -> str:
    c = clean_cnpj(cnpj)
    if len(c) != 14:
        return cnpj
    return f"{c[0:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:14]}"


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def fmt_money(v: Decimal) -> str:
    sinal = "-" if v < 0 else ""
    v_abs = abs(v)
    s = f"{v_abs:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {sinal}{s}"


def get_dcol(row, n, default=""):
    """
    Return the D-column value using 1-based indexing: D1 -> index 0.

    Accepts either:
      - a full CSV row where the first cell is the record type ('D', 'A', 'E')
      - or a data-only sequence (already without the leading type)

    Examples:
      get_dcol(['D','a','b','c'], 1) -> 'a'
      get_dcol(['a','b','c'], 1) -> 'a'

    Returns `default` when the requested column is missing.
    """
    if not row:
        return default

    # work on a sequence copy (avoid mutating original)
    try:
        seq = list(row)
    except Exception:
        return default


    idx = n - 1
    if idx < 0 or idx >= len(seq):
        return default

    return seq[idx]
