# analise_csv/errors.py

from dataclasses import dataclass

ERROR_DEFS = {
    # Erros estruturais / técnicos do arquivo
    "E001": "Header: tipo do primeiro registro diferente de 'A'",
    "E002": "Header: partes (colunas 5 e 6) divergentes do nome do arquivo",
    "E003": "Header: erro ao ler colunas 5 e 6",
    "E004": "Arquivo sem registro final do tipo 'E'",
    "E005": "Linha D com tipo inválido (≠ 'D')",
    "E006": "Linha D com quantidade de colunas diferente de 17",
    "E007": "Linha D contém caractere ';' em alguma coluna",
    "E008": "Linha D: valor inválido na coluna 14",
    "E009": "Linha final: tipo diferente de 'E'",
    "E010": "Valor final da linha E inválido",
    "E011": "Soma da coluna 14 divergente do total na linha E",
    "E012": "Arquivo vazio",
    "E013": "Nome de arquivo inválido",
    "E014": "Não existe registro final 'E'",
    "E015": "Linha D vazia",
    "E016": "Sequência D2 inválida (não numérico ou vazio)",
    "E017": "Quebra na sequência de D2 entre registros do tipo D",
    "E018": "Quantidade de registros D inválida na linha E",
    "E019": "Quantidade de registros D divergente da contagem real na linha E",


    # Erros de agrupamento / partes
    "P001": "Partes: conflito na quantidade total de partes",
    "P002": "Partes: partes faltando no conjunto",
    "P003": "Diretório de csv_originais não encontrado",
    "P004": "Nenhum arquivo CSV encontrado no diretório",

    # Erros do manual (101–114)
    "101": "NFe/NFCe de saída com data de emissão fora do período de referência informado no arquivo de requerimento (D3)",
    "102": "NFe/NFCe de saída não emitida pelo requerente (D3)",
    "103": "Chave de NFe/NFCe de saída inválida (D3)",
    "104": "Chave de NFe de entrada inválida (D9)",
    "105": "Modelo de documento fiscal de saída inválido (D3)",
    "106": "Modelo de documento fiscal de entrada inválido (D9)",
    "107": "Número do item da NFe/NFCe de saída inválido (D4)",
    "108": "Número do item da NFe de entrada inválido (D10)",
    "109": "Data de emissão da NFe de entrada posterior à data de emissão da NFe/NFCe de saída (D9)",
    "110": "Emissor da NFe de entrada é o próprio requerente (D9)",
    "111": "NFe de entrada é igual à NFe/NFCe de saída (D3, D9)",
    "112": "Período do LFE/SPED informado inconsistente (D15)",
    "113": "Erro no cálculo da diferença entre o valor de venda ao consumidor final e a base de cálculo do ICMS-ST do item (D13)",
    "114": "NFe/NFCe de saída informada mais de uma vez para o mesmo item (D3, D4)",
}


@dataclass
class ValidationError:
    codigo: str
    mensagem: str
    arquivo: str | None = None  # preenchido no runner


def make_error(codigo: str, mensagem: str, arquivo: str | None = None) -> ValidationError:
    return ValidationError(codigo=codigo, mensagem=mensagem, arquivo=arquivo)
