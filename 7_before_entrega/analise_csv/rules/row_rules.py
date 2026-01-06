# analise_csv/rules/row_rules.py

import re
from typing import Callable, Dict, Any, List

from ..helpers import get_dcol
from ..errors import ValidationError, make_error


RowRule = Callable[[list[str], int, Dict[str, Any]], List[ValidationError]]


def regra_E005_tipo_invalido(row, linha, contexto) -> List[ValidationError]:
    """
    E005 - Linha D com tipo inválido (≠ 'D').
    Gera erro se o tipo for diferente de 'D'.
    """
    erros: List[ValidationError] = []

    tipo = get_dcol(row, 1)  # tipo é D1
    if tipo != "D":
        erros.append(
            make_error(
                "E005",
                f"Linha {linha}: esperado tipo 'D', encontrado '{tipo}'",
            )
        )

    return erros

def regra_E006_qtd_colunas(row, linha, contexto) -> List[ValidationError]:
    """
    E006 - Linha D com quantidade de colunas diferente de 17.
    Gera erro se a quantidade de colunas for diferente de 17.
    """
    erros: List[ValidationError] = []

    if len(row) != 17:
        erros.append(
            make_error(
                "E006",
                f"Linha {linha}: esperado 17 colunas, recebeu {len(row)}",
            )
        )

    return erros

def regra_E007_caractere_invalido(row, linha, contexto) -> List[ValidationError]:
    """
    E007 - Linha D contém caractere ';' em alguma coluna.
    Gera erro se alguma coluna contiver o caractere ';'.
    """
    erros: List[ValidationError] = []

    for idx, col in enumerate(row):
        if ";" in col:
            erros.append(
                make_error(
                    "E007",
                    f"Linha {linha}: coluna {idx + 1} contém caractere ';' inadvertido",
                )
            )

    return erros


def regra_E015_linha_vazia(row, linha, contexto) -> List[ValidationError]:
    """
    E015 - Linha D vazia.
    Gera erro se a linha estiver vazia.
    """
    erros: List[ValidationError] = []

    if not row or all(not col.strip() for col in row):
        erros.append(
            make_error(
                "E015",
                f"Linha {linha} vazia",
            )
        )

    return erros
# ------------------------------------------------------------------
# Regras de negócio 101, 102, 103, 104, 107, 108, 109
# ------------------------------------------------------------------



def regra_101_periodo_referencia(row, linha, contexto) -> List[ValidationError]:
    """
    101 - NFe/NFCe de saída com data de emissão fora do período de referência.
    Usa:
      - chave saída válida em contexto["chave_saida_valida"][linha]
      - meta['yyyymm'] (YYYYMM)
    """
    erros: List[ValidationError] = []

    meta = (contexto or {}).get("meta") or {}
    periodo_ref = meta.get("yyyymm")  # ex: '202201'
    ref_aamm = periodo_ref[-4:] if periodo_ref else None

    chave_saida_linha = get_dcol(row, 3)
    if not (chave_saida_linha and ref_aamm):
        return erros

    # AAMM da chave (posições 2:6)
    aamm_chave = chave_saida_linha[2:6]

    if aamm_chave != ref_aamm:
        erros.append(
            make_error(
                "101",
                (
                    f"Linha {linha}: período de emissão da chave de saida(AAMM={aamm_chave}) "
                    f"fora do período de referência (AAMM={ref_aamm}, meta.yyyymm={periodo_ref})"
                ),
            )
        )

    return erros

def regra_102_cnpj_emitente(row, linha, contexto) -> List[ValidationError]:
    """
    102 - NFe/NFCe de saída não emitida pelo requerente.
    Usa:
      - chave saída válida em contexto["chave_saida_valida"][linha]
      - meta['cnpj'] = CNPJ do requerente
    """
    erros: List[ValidationError] = []

    meta = (contexto or {}).get("meta") or {}
    cnpj_ref_raw = meta.get("cnpj") or ""
    cnpj_ref = re.sub(r"\D", "", str(cnpj_ref_raw))

    if not cnpj_ref:
        return erros

    chave_saida_linha = get_dcol(row, 3)
    if not chave_saida_linha:
        return erros

    cnpj_chave = chave_saida_linha[6:20]  # 14 dígitos do emissor
    if len(cnpj_chave) == 14 and cnpj_chave != cnpj_ref:
        erros.append(
            make_error(
                "102",
                (
                    f"Linha {linha}: CNPJ emissor da chave (D3={cnpj_chave}) "
                    f"diferente do CNPJ do requerente (meta.cnpj={cnpj_ref_raw})"
                ),
            )
        )

    return erros

def regra_103_chave_saida_valida(row, linha, contexto) -> List[ValidationError]:
    """
    103 - Chave de NFe/NFCe de saída inválida.
    Critérios:
      - D3 deve ter 44 dígitos numéricos
      - mod (modelo) = 55 ou 65
    Se for inválida, gera erro 103.
    Se for válida, guarda no contexto para outras regras (101, 102, 109).
    """
    erros: List[ValidationError] = []
    chave_saida = get_dcol(row, 3)  # D3

    if not chave_saida:
        return erros

    chave_limpa = chave_saida.strip()
    chave_valida = all(
        [
            bool(chave_limpa),
            len(chave_limpa) == 44,
            chave_limpa.isdigit(),
        ]
    )

    if not chave_valida:
        erros.append(
            make_error(
                "103",
                f"Linha {linha}: chave de saída inválida em D3 ('{chave_saida}')",
            )
        )
    else:
        # guarda no contexto para outras regras
        contexto.setdefault("chave_saida_valida", {})[linha] = chave_limpa

    return erros

def regra_104_chave_entrada_valida(row, linha, contexto) -> List[ValidationError]:
    """
    104 - Chave de NFe de entrada inválida (D9).
    """
    erros: List[ValidationError] = []
    chave_entrada = get_dcol(row, 9)  # D9

    if not chave_entrada:
        return erros

    chave_limpa = chave_entrada.strip()
    if chave_limpa and (len(chave_limpa) != 44 or not chave_limpa.isdigit()):
        erros.append(
            make_error(
                "104",
                f"Linha {linha}: chave de entrada inválida em D9 ('{chave_entrada}')",
            )
        )
    else:
        # pode ser útil para 109, 111, 110 etc.
        contexto.setdefault("chave_entrada_valida", {})[linha] = chave_limpa

    return erros

def regra_105_modelo_saida_invalido(row, linha, contexto) -> List[ValidationError]:
    
    """105 - Modelo de documento fiscal de saída inválido"""
    errors: List[ValidationError] = []
    chave_saida = get_dcol(row, 3)  # D3

    
    if chave_saida.strip()[20:22] not in ("55", "65"):
        errors.append(
            make_error(
                "105",
                f"Linha {linha}: Modelo de documento fiscal de saída inválido (mod={chave_saida.strip()[20:22]})",
            )
        )
        
    return errors

def regra_106_modelo_entrada_invalido(row, linha, contexto) -> List[ValidationError]:
    
    """106 - Modelo de documento fiscal de entrada inválido"""
    errors: List[ValidationError] = []
    chave_entrada = get_dcol(row, 9)  # D9

    
    if chave_entrada.strip() and chave_entrada.strip()[20:22] != "55":
        errors.append(
            make_error(
                "106",
                f"Linha {linha}: Modelo de documento fiscal de entrada inválido (mod={chave_entrada.strip()[20:22]})",
            )
        )
        
    return errors

def regra_107_num_item_saida(row, linha, contexto) -> List[ValidationError]:
    """
    107 - Número do item da NFe/NFCe de saída inválido (D4).
    """
    erros: List[ValidationError] = []
    num_item_saida = get_dcol(row, 4)

    if num_item_saida:
        n = num_item_saida.strip()
        if n and not n.isdigit():
            erros.append(
                make_error(
                    "107",
                    f"Linha {linha}: número de item de saída inválido em D4 ('{num_item_saida}')",
                )
            )

    return erros

def regra_108_num_item_entrada(row, linha, contexto) -> List[ValidationError]:
    """
    108 - Número do item da NFe de entrada inválido (D10).
    """
    erros: List[ValidationError] = []
    num_item_entrada = get_dcol(row, 10)

    if num_item_entrada:
        n = num_item_entrada.strip()
        if n and not n.isdigit():
            erros.append(
                make_error(
                    "108",
                    f"Linha {linha}: número de item de entrada inválido em D10 ('{num_item_entrada}')",
                )
            )

    return erros

def regra_109_data_entrada_posterior(row, linha, contexto) -> List[ValidationError]:
    """
    109 - Data de emissão da NFe de entrada posterior à data de emissão da NFe/NFCe de saída.
    Usa:
      - chave saída válida em contexto["chave_saida_valida"][linha]
      - chave entrada válida em contexto["chave_entrada_valida"][linha]
    Compara AAMM das chaves (posições 2:6).
    """
    erros: List[ValidationError] = []

    chave_saida_linha = get_dcol(row, 3)
    chave_entrada_linha = get_dcol(row, 9)

    if not (chave_saida_linha and chave_entrada_linha):
        return erros

    aamm_saida = chave_saida_linha[2:6]
    aamm_entrada = chave_entrada_linha[2:6]

    if aamm_entrada > aamm_saida:
        erros.append(
            make_error(
                "109",
                (
                    f"Linha {linha}: data de emissão da NFe de entrada (AAMM={aamm_entrada}) "
                    f"posterior à data de emissão da NFe/NFCe de saída (AAMM={aamm_saida})"
                ),
            )
        )

    return erros

def regra_110_emissor_entrada_proprio_requerente(row, linha, contexto) -> List[ValidationError]:
    """
    110 - NFe de entrada não emitida pelo próprio requerente.
    Usa:
      - chave entrada válida em contexto["chave_entrada_valida"][linha]
      - meta['cnpj'] = CNPJ do requerente
    """
    erros: List[ValidationError] = []

    meta = (contexto or {}).get("meta") or {}
    cnpj_ref_raw = meta.get("cnpj") or ""
    cnpj_ref = re.sub(r"\D", "", str(cnpj_ref_raw))

    if not cnpj_ref:
        return erros

    chave_entrada_linha = get_dcol(row, 9)
    if not chave_entrada_linha:
        return erros

    cnpj_chave = chave_entrada_linha[6:20]  # 14 dígitos do emissor
    if len(cnpj_chave) == 14 and cnpj_chave == cnpj_ref:
        erros.append(
            make_error(
                "110",
                (
                    f"Linha {linha}: CNPJ emissor da chave de entrada (D9={cnpj_chave}) "
                    f"iguakl do CNPJ do requerente (meta.cnpj={cnpj_ref_raw})"
                ),
            )
        )

    return erros

def regra_111_entrada_igual_saida(row, linha, contexto) -> List[ValidationError]:
    """
    111 - Chave de NFe de entrada igual à chave de NFe/NFCe de saída.
    Usa:
      - chave saída válida em contexto["chave_saida_valida"][linha]
      - chave entrada válida em contexto["chave_entrada_valida"][linha]
    """
    erros: List[ValidationError] = []

    chave_saida_linha = get_dcol(row, 3)
    chave_entrada_linha = get_dcol(row, 9)

    if not (chave_saida_linha and chave_entrada_linha):
        return erros

    if chave_entrada_linha == chave_saida_linha:
        erros.append(
            make_error(
                "111",
                f"Linha {linha}: chave de NFe de entrada (D9) igual à chave de NFe/NFCe de saída (D3)",
            )
        )

    return erros

def regra_112_periodo_LFE_ou_FED(row, linha, contexto) -> List[ValidationError]:
    """
    112 - Período do Livro Fiscal Eletrônico (LFE) ou Sistema Público de
    Escrituração Digital (SPED) informado inconsistente 
    Campo Relacionado: D15
    """
    
    periodo = get_dcol(row, 15)

    chave_entrada_linha = get_dcol(row, 9)
    aaaamm_saida = f"20{chave_entrada_linha[2:6]}"

    erros: List[ValidationError] = []



    if periodo and periodo != aaaamm_saida:
        erros.append(
            make_error(
                "112",
                f"Linha {linha}: período do LFE/SPED inconsistente (D15={periodo} vs periodo_ref={aaaamm_saida})",
            )
        )

    return erros

from decimal import Decimal, InvalidOperation
from ..helpers import get_dcol
from ..errors import make_error, ValidationError
from typing import List


from decimal import Decimal, InvalidOperation
from ..helpers import get_dcol
from ..errors import make_error, ValidationError
from typing import List


def regra_113_erro_calculo_BCST(row, linha, contexto) -> List[ValidationError]:
    """
    113 - Verificar diferença entre:
        valor de venda ao consumidor final (D7)
        e base de cálculo do ICMS-ST (D12)

    A diferença informada (D13) deve ser igual a (D7 - D12),
    admitindo tolerância máxima de 0,01.
    """
    errors: List[ValidationError] = []

    v_venda_raw = get_dcol(row, 7)   # D7
    bcst_raw    = get_dcol(row, 12)  # D12
    diff_raw    = get_dcol(row, 13)  # D13

    # Só verifica se todos existem (não gera erro por ausência aqui)
    if not (v_venda_raw and bcst_raw and diff_raw):
        return errors  # sem erro — não aplicamos 113 nesse caso

    try:
        valor_venda = Decimal(v_venda_raw.replace(",", "."))
        bcst = Decimal(bcst_raw.replace(",", "."))
        diff_informada = Decimal(diff_raw.replace(",", "."))
    except InvalidOperation:
        # Agora só gera erro se o valor for realmente inválido
        errors.append(
            make_error(
                "113",
                f"Linha {linha}: valores inválidos para cálculo "
                f"(D7='{v_venda_raw}', D12='{bcst_raw}', D13='{diff_raw}')"
            )
        )
        return errors

    # Calcula diferença real
    diff_calculada = (valor_venda - bcst).quantize(Decimal("0.01"))

    # Tolerância de 0,01
    tolerancia = abs(diff_calculada - diff_informada)

    if tolerancia > Decimal("0.01"):
        errors.append(
            make_error(
                "113",
                (
                    f"Linha {linha}: diferença informada (D13={diff_informada}) "
                    f"diverge da diferença correta (D7−D12={diff_calculada}) "
                    f"com tolerância de 0,01. Diferença absoluta={tolerancia}"
                )
            )
        )

    return errors

    # Converte para Decimal
    try:
        valor_venda = Decimal(v_venda_raw.replace(",", "."))
        bcst = Decimal(bcst_raw.replace(",", "."))
        diff_informada = Decimal(diff_raw.replace(",", "."))
    except InvalidOperation:
        errors.append(
            make_error(
                "113",
                f"Linha {linha}: valores inválidos para cálculo "
                f"(D7='{v_venda_raw}', D12='{bcst_raw}', D13='{diff_raw}')"
            )
        )
        return errors

    # Calcula diferença real
    diff_calculada = (valor_venda - bcst).quantize(Decimal("0.01"))
    diff_informada = diff_informada.quantize(Decimal("0.01"))

    # Compara com tolerância zero (regra é exata)
    if diff_calculada != diff_informada:
        errors.append(
            make_error(
                "113",
                (
                    f"Linha {linha}: diferença informada (D13={diff_informada}) "
                    f"não confere com o cálculo correto "
                    f"({valor_venda} - {bcst} = {diff_calculada})"
                )
            )
        )

    return errors

# Lista de regras de linha D a serem aplicadas em cadeia
ROW_RULES: list[RowRule] = [
    regra_E005_tipo_invalido,
    regra_E006_qtd_colunas,
    regra_101_periodo_referencia,
    regra_102_cnpj_emitente,
    regra_103_chave_saida_valida,
    regra_104_chave_entrada_valida,
    regra_105_modelo_saida_invalido,
    regra_106_modelo_entrada_invalido,
    regra_107_num_item_saida,
    regra_108_num_item_entrada,
    regra_109_data_entrada_posterior,
    regra_110_emissor_entrada_proprio_requerente,
    regra_111_entrada_igual_saida,
    regra_112_periodo_LFE_ou_FED,
    regra_113_erro_calculo_BCST,
    # aqui você pluga 105, 110, 111, 112, 113, 114 etc.
]
