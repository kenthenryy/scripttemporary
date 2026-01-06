"""
CNPJ Tracker v18 - Response Parser
Simplified logic: File mentioned in response = check for "sem inconsistências", otherwise error
"""

import re
import pandas as pd


def parse_response_table(historico):
    """
    Parseia a tabela de resposta e retorna status de cada arquivo mencionado.
    
    REGRA SIMPLES:
    - Se arquivo aparece na resposta:
        - Contém "sem inconsistências" → Sucesso
        - Não contém "sem inconsistências" → Erro
    - Se arquivo NÃO aparece → Sem resposta (azul)
    
    Retorna: dict {filename: {'has_error': bool, 'has_success': bool, 'status_message': str}}
    """
    file_statuses = {}
    
    if not historico or pd.isna(historico):
        return file_statuses
    
    historico_str = str(historico)
    
    # Procurar por linhas que contenham arquivos .csv na tabela de resposta
    # Formato: "YYYYMM ANEXO valor filename.csv parte total YYYY-MM-DD HH:MM:SS Status text"
    pattern = r'(\d{6}_\d{14}_\d{4}\.csv)\s+\d+\s+\d+\s+[\d\-:\s]+(.+?)(?=\n\d{6}\s|\nAssinado|$)'
    
    matches = re.findall(pattern, historico_str, re.DOTALL)
    
    for filename, status_text in matches:
        status_text = status_text.strip()
        
        # Extrair apenas a parte relevante (remover código de erro isolado se houver)
        # Formato: "E007 Mensagem de erro" ou "Arquivo do CNPJ... sem inconsistências"
        clean_message = status_text
        
        # Se começa com código (E007, P001, etc), manter tudo
        # Se é mensagem longa, pegar apenas a parte do status
        if len(status_text) > 200:
            # Pegar apenas os primeiros 200 caracteres
            clean_message = status_text[:200] + '...'
        
        # REGRA SIMPLES: Contém "sem inconsistências" = Sucesso, caso contrário = Erro
        if 'sem inconsistências formais encontradas' in status_text.lower():
            file_statuses[filename] = {
                'has_error': False,
                'has_success': True,
                'status_message': 'Sem inconsistências formais encontradas'
            }
        else:
            # Qualquer outra coisa = ERRO - mostrar mensagem limpa
            file_statuses[filename] = {
                'has_error': True,
                'has_success': False,
                'status_message': clean_message
            }
    
    return file_statuses


# Teste
if __name__ == '__main__':
    test_text = """
202101 ANEXO -2067.49 202101_06108817000326_0303.csv 3 3 2025-12-01 14:49:29 Arquivo do CNPJ 06108817000326 sem inconsistências formais encontradas.
202101 ANEXO -14251.18 202101_06108817000326_0203.csv 2 3 2025-12-01 14:48:09 Arquivo do CNPJ 06108817000326 sem inconsistências formais encontradas.
202101 ANEXO 0.00 202101_06108817000326_0103.csv 1 3 2025-11-07 10:27:53 E007 Número inconsistente de colunas nas linhas do tipo 'D'.
Assinado eletronicamente
"""
    
    result = parse_response_table(test_text)
    print("📊 Resultados do Parser:\n")
    for filename, status in result.items():
        icon = '✅' if status['has_success'] else '❌'
        print(f"{icon} {filename}")
        print(f"   Mensagem: {status['status_message'][:80]}...")
        print()
