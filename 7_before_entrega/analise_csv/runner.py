# analise_csv/runner.py

import csv
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Dict, Any

from tqdm import tqdm

from .config import BASE_CSV, ROOT_CNPJ, OUTPUT_DIR
from .errors import ValidationError, ERROR_DEFS, make_error
from .helpers import parse_filename, clean_cnpj, fmt_cnpj, fmt_int, fmt_money
from .rules.part_rules import verificar_partes
from .rules.header_rules import validar_header
from .rules.row_rules import (
    ROW_RULES,
    regra_E015_linha_vazia
)
from .rules.tail_rules import validar_rodape


def audit_file(path: Path) -> tuple[Dict[str, Any], List[ValidationError]]:
    """
    Valida um arquivo CSV individual.

    Retorna:
      stats: {"lines": int, "valor": Decimal}
      erros: [ValidationError]
    """
    errors: List[ValidationError] = []
    stats: Dict[str, Any] = {"lines": 0, "valor": Decimal("0.00")}

    meta = parse_filename(path)
    filename = path.name

    if not meta:
        errors.append(
            make_error("E013", f"Nome inválido: {filename}", arquivo=filename)
        )
        return stats, errors

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        rows = list(reader)

    if not rows:
        errors.append(
            make_error("E012", "Arquivo vazio", arquivo=filename)
        )
        return stats, errors

    stats["lines"] = len(rows)

    header = rows[0]
    header[0] = header[0].lstrip("\ufeff")

    # Regras de HEADER (tipo A, partes, etc.)
    header_errors = validar_header(header, meta, filename)
    if header_errors:
        errors.extend(header_errors)

    # Verificação mínima de existência do rodapé E
    if len(rows) < 2:
        errors.append(
            make_error("E014", "Não existe registro final E", arquivo=filename)
        )
        return stats, errors

    detail_rows = rows[1:-1]
    end_row = rows[-1]
    end_row[0] = end_row[0].lstrip("\ufeff")

    soma_d = Decimal("0.00")

    # contexto compartilhado entre regras de linha (101, 102, 103, 109 etc.)
    contexto: Dict[str, Any] = {"meta": meta}

        # controle da sequência D2 e contagem de registros D
    expected_d2 = 1
    d_count = 0


    # ----------------------------------------------------------------------
    # Loop dos registros D (linhas de detalhe)
    # ----------------------------------------------------------------------
    for i, row in enumerate(detail_rows, start=2):

        empty_row_errors = regra_E015_linha_vazia(row, i, contexto)
        if empty_row_errors:
            errors.extend(empty_row_errors)
            continue

        row[0] = row[0].lstrip("\ufeff")


        if any(";" in col for col in row):
            errors.append(
                make_error(
                    "E007",
                    f"Linha {i}: coluna contém caractere ';' inadvertido",
                    arquivo=filename,
                )
            )

        # -------------------------
        # Validação da sequência D2
        # -------------------------
        from .helpers import get_dcol  # se já não estiver importado no topo

        d2_raw = get_dcol(row, 2)  # D2

        if not d2_raw or not d2_raw.strip().isdigit():
            errors.append(
                make_error(
                    "E016",
                    f"Linha {i}: D2 inválido ou não numérico ('{d2_raw}')",
                    arquivo=str(path),
                )
            )
        else:
            d2 = int(d2_raw.strip())
            if d2 != expected_d2:
                errors.append(
                    make_error(
                        "E017",
                        f"Linha {i}: sequência D2 esperada {expected_d2}, encontrada {d2}",
                        arquivo=str(path),
                    )
                )
                # re-sincroniza para continuar a checagem a partir do valor encontrado
                expected_d2 = d2 + 1
            else:
                expected_d2 += 1

            d_count += 1

        # Soma da coluna 14 (index 13)
        try:
            valor = Decimal(row[13].replace(",", "."))
            soma_d += valor
        except InvalidOperation:
            errors.append(
                make_error(
                    "E008",
                    f"Linha {i}: coluna 14 inválida ('{row[13]}')",
                    arquivo=filename,
                )
            )

        # Regras de NEGÓCIO (101, 102, 103, 104, 107, 108, 109, ...)
        for rule in ROW_RULES:
            rule_errors = rule(row, i, contexto)
            # garantir que arquivo esteja preenchido
            for e in rule_errors:
                if not e.arquivo:
                    e.arquivo = filename
            errors.extend(rule_errors)

    stats["valor"] = soma_d.quantize(Decimal("0.01"))

    # ----------------------------------------------------------------------
    # Regras de RODAPÉ (linha E)
    # ----------------------------------------------------------------------
    tail_errors = validar_rodape(end_row, stats["valor"], d_count, filename)
    if tail_errors:
        errors.extend(tail_errors)

    return stats, errors


def gerar_html_relatorio(
    cnpj_clean: str,
    protocolo: str,
    stats_por_ano: Dict[str, Dict[str, Any]],
    error_summary: Dict[str, int],
    total_files: int,
    total_lines: int,
    total_valor: Decimal,
) -> str:
    cnpj_fmt = fmt_cnpj(cnpj_clean)
    status = "APROVADO" if not error_summary else "COM ERROS"
    status_color = "#27ae60" if not error_summary else "#c0392b"

    saldo_fmt = fmt_money(total_valor)
    saldo_tag = (
        f"<span style='color:#c0392b;font-weight:bold'>{saldo_fmt}</span>"
        if total_valor < 0
        else saldo_fmt
    )

    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Relatório {cnpj_fmt} - {protocolo}</title>
<style>
body {{ font-family:Segoe UI, sans-serif; background:#ecf0f1; padding:20px }}
.container {{ background:white; padding:30px; border-radius:12px; }}
.kpi {{ display:grid; grid-template-columns:repeat(4,1fr); gap:20px }}
.card {{ background:#f8f9fa; padding:20px; border-radius:8px; text-align:center; border-bottom:4px solid #2c3e50 }}
.badge-ok {{ background:#27ae60; color:white; padding:4px 10px; border-radius:20px }}
.badge-err {{ background:#c0392b; color:white; padding:4px 10px; border-radius:20px }}
table {{ width:100%; border-collapse:collapse; margin-top:20px }}
th {{ background:#2c3e50; color:white; padding:8px }}
td {{ padding:8px; border-bottom:1px solid #ccc }}
table.resumo th {{ text-align: center; }}
table.resumo td {{ text-align: center; }}
table.resumo td.valor,
table.resumo td.arquivos,
table.resumo td.linhas {{ text-align: right; }}
table.erros-resumo th, table.erros-resumo td {{ text-align: center; }}
.page-break {{ page-break-before:always }}
</style>
</head>
<body>

<div class="container">

<h1>📊 Relatório Fiscal — {fmt_cnpj(cnpj_clean)} ({protocolo})</h1>

<div class="kpi">
  <div class="card"><h3>Arquivos</h3><div>{fmt_int(total_files)}</div></div>
  <div class="card"><h3>Registros</h3><div>{fmt_int(total_lines)}</div></div>
  <div class="card"><h3>Valor Total</h3><div>{saldo_tag}</div></div>
  <div class="card" style="border-bottom-color:{status_color}"><h3>Status</h3><div style="color:{status_color}">{status}</div></div>
</div>

<h2>Resumo por Ano</h2>
<table class="resumo">
<tr><th>Ano</th><th>Arquivos</th><th>Linhas</th><th>Valor</th><th>Situação</th></tr>
"""

    for ano, st in sorted(stats_por_ano.items()):
        valor_fmt = fmt_money(st["valor"])
        valor_html = (
            f"<span style='color:#c0392b;font-weight:bold'>{valor_fmt}</span>"
            if st["valor"] < 0
            else valor_fmt
        )
        badge = (
            "<span class='badge-ok'>OK</span>"
            if st["ok"]
            else "<span class='badge-err'>ERROS</span>"
        )

        html += f"""
 <tr>
   <td>{ano}</td>
   <td>{fmt_int(st["files"])}</td>
   <td>{fmt_int(st["lines"])}</td>
   <td>{valor_html}</td>
   <td>{badge}</td>
 </tr>
"""

    html += """
</table>
</div>

<div class="page-break"></div>

<div class="container">
<h1>📄 Resumo de Erros</h1>
"""

    if not error_summary:
        html += "<p>Não foram encontrados erros de validação.</p>"
    else:
        html += """
<table class="erros-resumo">
<tr><th>Código</th><th>Descrição</th><th>Ocorrências</th></tr>
"""
        from html import escape as html_escape

        for codigo, count in sorted(error_summary.items()):
            desc = ERROR_DEFS.get(codigo, "-")
            html += (
                f"<tr><td>{codigo}</td><td>{html_escape(desc)}</td><td>{count}</td></tr>"
            )

        html += "</table>"

    html += """
<p style="margin-top:20px;font-size:12px;color:#888">
Detalhamento linha a linha disponível no arquivo CSV de erros gerado para este CNPJ/protocolo.
</p>
</div>

</body>
</html>
"""
    return html


def processar_cnpj_protocolo(row: Dict[str, str]) -> None:
    """
    Processa um par CNPJ/protocolo (uma linha do base.csv).
    Gera HTML + CSV de erros com timestamp no nome.
    """
    cnpj_fmt = row["cnpj"]
    cnpj_clean = clean_cnpj(cnpj_fmt)
    protocolo = row["protocolo"]

    dir_csv = ROOT_CNPJ / cnpj_clean / protocolo / "csv_originais"

    erros: List[ValidationError] = []
    error_summary: Dict[str, int] = defaultdict(int)

    # timestamp único p/ este CNPJ/protocolo
    timestamp = datetime.now().strftime("%y%m%d%H%M%S")
    out_html = OUTPUT_DIR / f"{cnpj_clean}_{protocolo}_{timestamp}.html"
    out_csv = OUTPUT_DIR / f"{cnpj_clean}_{protocolo}_erros_{timestamp}.csv"

    # Diretório não encontrado
    if not dir_csv.exists():
        e = make_error(
            "P003",
            f"Diretório não encontrado: {dir_csv}",
            arquivo=str(dir_csv),
        )
        erros.append(e)
        error_summary[e.codigo] += 1

        stats_por_ano: Dict[str, Dict[str, Any]] = {}
        html = gerar_html_relatorio(
            cnpj_clean,
            protocolo,
            stats_por_ano,
            error_summary,
            0,
            0,
            Decimal("0.00"),
        )
        out_html.write_text(html, encoding="utf-8")
        with out_csv.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["arquivo", "codigo", "mensagem"])
            for err in erros:
                w.writerow([err.arquivo, err.codigo, err.mensagem])
        return

    arquivos = list(dir_csv.glob("*.csv"))
    if not arquivos:
        e = make_error(
            "P004",
            f"Sem arquivos em {dir_csv}",
            arquivo=str(dir_csv),
        )
        erros.append(e)
        error_summary[e.codigo] += 1

        stats_por_ano = {}
        html = gerar_html_relatorio(
            cnpj_clean,
            protocolo,
            stats_por_ano,
            error_summary,
            0,
            0,
            Decimal("0.00"),
        )
        out_html.write_text(html, encoding="utf-8")
        with out_csv.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["arquivo", "codigo", "mensagem"])
            for err in erros:
                w.writerow([err.arquivo, err.codigo, err.mensagem])
        return

    # Agrupar arquivos por YYYYMM para verificar partes
    grupos = defaultdict(list)
    for fpath in arquivos:
        meta = parse_filename(fpath)
        if meta:
            grupos[meta["yyyymm"]].append(fpath)

    # Regras de PARTES (P001, P002)
    for yyyymm, files in grupos.items():
        part_errs = verificar_partes(files)
        for e in part_errs:
            # se a própia regra não populou arquivo, usa tag [PARTES]
            if not e.arquivo:
                e.arquivo = f"[PARTES] {yyyymm}"
            erros.append(e)
            error_summary[e.codigo] += 1

    # Stats globais e por ano
    total_files = 0
    total_lines = 0
    total_valor = Decimal("0.00")
    stats_por_ano: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"files": 0, "lines": 0, "valor": Decimal("0.00"), "ok": True}
    )

    # Loop dos arquivos
    for fpath in tqdm(arquivos, desc=f"Arquivos {cnpj_clean}/{protocolo}"):
        meta = parse_filename(fpath)
        if not meta:
            e = make_error(
                "E013",
                f"Nome inválido: {fpath.name}",
                arquivo=str(fpath),
            )
            erros.append(e)
            error_summary[e.codigo] += 1
            continue

        stats, arq_errors = audit_file(fpath)

        year = meta["yyyymm"][:4]
        st = stats_por_ano[year]
        st["files"] += 1
        st["lines"] += stats["lines"]
        st["valor"] += stats["valor"]

        total_files += 1
        total_lines += stats["lines"]
        total_valor += stats["valor"]

        if arq_errors:
            st["ok"] = False
            for e in arq_errors:
                erros.append(e)
                error_summary[e.codigo] += 1

    # Gera HTML de resumo
    html = gerar_html_relatorio(
        cnpj_clean,
        protocolo,
        stats_por_ano,
        error_summary,
        total_files,
        total_lines,
        total_valor,
    )
    out_html.write_text(html, encoding="utf-8")

    # Gera CSV detalhado de erros
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["arquivo", "codigo", "mensagem"])
        for err in erros:
            w.writerow([err.arquivo, err.codigo, err.mensagem])


def main() -> None:
    linhas: List[Dict[str, str]] = []

    with BASE_CSV.open("r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        for r in reader:
            linhas.append(r)

    print(f"Foram detectadas {len(linhas)} linhas em {BASE_CSV}")

    for idx, row in enumerate(linhas, start=1):
        print(
            f"[{idx}/{len(linhas)}] CNPJ: {row['cnpj']} - PROTOCOLO: {row['protocolo']}"
        )
        print("-" * 60, "\n")
        processar_cnpj_protocolo(row)

    print("\n✅ Relatórios individuais prontos em:")
    print(f"📁 {OUTPUT_DIR.absolute()}")
