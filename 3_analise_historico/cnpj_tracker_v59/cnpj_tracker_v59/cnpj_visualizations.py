"""
CNPJ Tracker - Módulo de Visualizações
Versão 44 - Split por ano: Cria um gráfico para cada ano (baseado no nome do arquivo YYYYMM_...)
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import re
from collections import defaultdict
import numpy as np


def format_cnpj(cnpj_digits):
    """Formata CNPJ com pontuação"""
    if len(cnpj_digits) == 14:
        return f"{cnpj_digits[:2]}.{cnpj_digits[2:5]}.{cnpj_digits[5:8]}/{cnpj_digits[8:12]}-{cnpj_digits[12:14]}"
    return cnpj_digits


def extract_unique_errors(files_dict):
    """
    Extrai mensagens de erro únicas dos arquivos, deduplicando por código (primeiros 5 caracteres)
    
    Args:
        files_dict: Dicionário {filename: [lista de eventos]}
    
    Returns:
        list: Lista de mensagens de erro únicas (uma por código)
    """
    errors_by_code = {}  # {código: mensagem completa}
    
    for filename, events in files_dict.items():
        for event in events:
            if event.get('type') == 'response' and event.get('has_error'):
                msg = event.get('status_message', '').strip()
                if msg and len(msg) >= 5:
                    # Usar primeiros 5 caracteres como chave (ex: "C001 ", "E023 ")
                    code = msg[:5]
                    # Manter apenas a primeira mensagem de cada código
                    if code not in errors_by_code:
                        errors_by_code[code] = msg
    
    # Retornar mensagens ordenadas por código
    return [errors_by_code[code] for code in sorted(errors_by_code.keys())]


def extract_year_from_filename(filename):
    """Extrai ano do nome do arquivo (primeiros 4 dígitos de YYYYMM_...)
    
    Args:
        filename: Nome do arquivo no formato YYYYMM_CNPJ_XXYY.csv
    
    Returns:
        Ano como string (ex: "2021") ou None se não encontrar
    """
    match = re.match(r'^(\d{4})\d{2}_', filename)
    if match:
        return match.group(1)
    return None


def is_protocol_submission(historico):
    """Verifica se a linha é uma submissão de protocolo
    
    Lógica:
    - NÃO é "Resposta:" E tem indicadores de protocolo = PROTOCOLO
    - Tipos de protocolo: Descrição/Complemento/Reabertura/Motivo da Reabertura
    - Pode ter ou não arquivos CSV anexados
    """
    if not historico or pd.isna(historico):
        return False
    
    historico_str = str(historico)
    
    # É RESPOSTA? (NÃO é protocolo!)
    if 'Resposta:' in historico_str:
        return False
    
    # Verificar indicadores de protocolo
    protocol_indicators = [
        'Descrição da Solicitação:',
        'Complemento da Solicitação:',
        'Motivo da Reabertura:',
        'Anexos:'
    ]
    
    # Se tem qualquer indicador de protocolo = É PROTOCOLO
    for indicator in protocol_indicators:
        if indicator in historico_str:
            return True
    
    return False


def detect_response_status(historico):
    """
    Detecta status da RESPOSTA (não do protocolo!)
    Retorna: (has_error: bool, has_success: bool, error_type: str, error_message: str)
    
    REGRA SIMPLES:
    - Sucesso = APENAS "sem inconsistências formais encontradas"
    - Erro = QUALQUER outra mensagem
    """
    if not historico or pd.isna(historico):
        return False, False, None, None
    
    message_lower = str(historico).lower()
    
    # 1. Verificar sucesso explícito (ÚNICA condição de sucesso!)
    if 'sem inconsistências formais encontradas' in message_lower:
        return False, True, 'Sucesso', 'Sem inconsistências formais encontradas'
    
    # 2. QUALQUER outra mensagem é ERRO!
    # Tentar identificar o tipo de erro
    error_type = 'Erro'
    
    if re.search(r'e\d{3}', message_lower):
        error_type = 'Código de Erro'
    elif re.search(r'p\d{3}', message_lower):
        error_type = 'Código de Problema'
    elif re.search(r'c\d{3}', message_lower):
        error_type = 'Código de Inconsistência'
    elif 'inconsistente' in message_lower:
        error_type = 'Arquivo Inconsistente'
    elif 'falta' in message_lower:
        error_type = 'Arquivo Faltante'
    elif 'fora do prazo' in message_lower:
        error_type = 'Fora do Prazo'
    
    # Extrair mensagem de erro (primeiras linhas)
    error_message = str(historico).strip()[:200]
    
    return True, False, error_type, error_message


def get_file_first_date(file, files_dict):
    """Retorna a primeira data de submissão de um arquivo"""
    if file in files_dict and files_dict[file]:
        protocols = [sub for sub in files_dict[file] if sub['type'] == 'protocol']
        if protocols:
            return min(p['date'] for p in protocols)
    return pd.Timestamp.max


def create_matrix_mini_swimlanes(files_dict, protocols_info, cnpj_clean, mode="both"):
    """
    Matriz com Mini-Swimlanes - Sistema 5 Cores - SPLIT POR ANO
    
    NOVO NA V31: Retorna LISTA de figuras, uma para cada ano!
    NOVO NA V38: Adiciona visualização 'overview' com TODOS os anos juntos!
    
    PROTOCOLO (●):
    - 🔵 Azul = Sem resposta + Versão atual
    - 🔴 Vermelho = Erro + Sem protocolo posterior
    - 🟡 Amarelo = Erro + Com protocolo posterior
    - 🟠 Laranja = Sem resposta + Com protocolo posterior (obsoleto)
    - 🟢 Verde = Sucesso + Versão atual
    
    RESPOSTA:
    - ◆ Diamante verde = Sem inconsistência
    - ✖ X vermelho = Erro
    
    Returns:
        dict: {year: fig} - Dicionário com ano como chave e figura como valor
              Inclui chave 'overview' com visualização de TODOS os anos
    """
    
    # 1. AGRUPAR ARQUIVOS POR ANO
    files_by_year = defaultdict(list)
    for file in files_dict.keys():
        year = extract_year_from_filename(file)
        if year:
            files_by_year[year].append(file)
    
    # Se não conseguiu extrair ano de nenhum arquivo, retornar gráfico único
    if not files_by_year:
        return {'all': _create_single_year_visualization(files_dict, protocols_info, cnpj_clean, None, list(files_dict.keys()))}
    
    # 2. CRIAR VISUALIZAÇÕES (V43: 3 modos!)
    figures_by_year = {}
    
    # Modo 1: Overview (se 'overview' ou 'both')
    # V44: Overview usa MESMA função das visualizações por ano, mas com altura compacta!
    if mode in ['overview', 'both']:
        all_files_list = list(files_dict.keys())
        overview_fig = _create_single_year_visualization(files_dict, protocols_info, cnpj_clean, 'overview', all_files_list, compact=True)
        figures_by_year['overview'] = overview_fig
    
    # Modo 2: Anos (se 'years' ou 'both')
    if mode in ['years', 'both']:
        for year in sorted(files_by_year.keys()):
            year_files = files_by_year[year]
            
            # Filtrar files_dict para incluir apenas arquivos deste ano
            year_files_dict = {file: files_dict[file] for file in year_files if file in files_dict}
            
            # Criar visualização para este ano
            fig = _create_single_year_visualization(year_files_dict, protocols_info, cnpj_clean, year, year_files)
            figures_by_year[year] = fig
    
    # Extrair erros únicos para cada visualização
    errors_by_key = {}
    
    if mode in ['overview', 'both']:
        # Erros para overview (todos os arquivos)
        errors_by_key['overview'] = extract_unique_errors(files_dict)
    
    if mode in ['years', 'both']:
        # Erros para cada ano
        for year in sorted(files_by_year.keys()):
            year_files = files_by_year[year]
            year_files_dict = {file: files_dict[file] for file in year_files if file in files_dict}
            errors_by_key[year] = extract_unique_errors(year_files_dict)
    
    return figures_by_year, errors_by_key


def _create_single_year_visualization(files_dict, protocols_info, cnpj_clean, year, all_files, compact=False):
    """
    Cria visualização para um único ano (função auxiliar)
    
    Args:
        files_dict: Dicionário completo de arquivos (será filtrado internamente)
        protocols_info: Informações dos protocolos
        cnpj_clean: CNPJ formatado
        year: Ano sendo visualizado (string) ou None para todos
        all_files: Lista de arquivos a incluir
    
    Returns:
        Figura Plotly
    """
    
    # Ordenar arquivos por primeira data
    all_files_sorted = sorted(set(all_files), 
                              key=lambda f: get_file_first_date(f, files_dict), reverse=True)

    # DEBUG: Imprimir as datas
    for f in all_files_sorted[:5]:  # Primeiros 5
        print(f"{f}: {get_file_first_date(f, files_dict)}")
    
    # Filtrar protocolos que têm arquivos deste ano
    protocols_with_year_files = set()
    for file in all_files_sorted:
        for item in files_dict.get(file, []):
            protocols_with_year_files.add(item['protocol'])
    
    # Ordenar protocolos por data de início
    protocols_sorted = [(p, info) for p, info in protocols_info.items() 
                       if p in protocols_with_year_files]
    protocols_sorted = sorted(protocols_sorted, key=lambda x: x[1]['start_date'])
    
    fig = go.Figure()
    
    column_width = 0.8
    
    # Para cada protocolo
    for protocol_idx, (protocol_num, info) in enumerate(protocols_sorted):
        # Coletar submissões e respostas deste protocolo (apenas arquivos do ano)
        protocol_items = []
        for file in all_files_sorted:
            for item in files_dict.get(file, []):
                if item['protocol'] == protocol_num:
                    protocol_items.append({
                        'file': file,
                        'protocol': protocol_num,
                        'type': item['type'],
                        'date': item['date'],
                        'date_str': item['date_str'],
                        'has_error': item.get('has_error', False),
                        'has_success': item.get('has_success', False),
                        'status_type': item.get('status_type'),
                        'status_message': item.get('status_message'),
                        'is_valid': item.get('is_valid', False),
                        'has_posterior_protocol': item.get('has_posterior_protocol', False),
                        'has_response': item.get('has_response', False)
                    })
        
        if not protocol_items:
            continue
        
        # Calcular range temporal
        protocol_dates = [item['date'] for item in protocol_items]
        min_protocol_date = min(protocol_dates)
        max_protocol_date = max(protocol_dates)
        protocol_date_range = (max_protocol_date - min_protocol_date).total_seconds()
        
        if protocol_date_range == 0:
            protocol_date_range = 1
        
        # CALCULAR POSIÇÕES LOCAIS para este protocolo (não globais!)
        # Agrupar por DATA (dia), não datetime
        protocol_date_to_datetimes = defaultdict(list)
        for item in protocol_items:
            dt = item['date']
            date_only = dt.date()
            protocol_date_to_datetimes[date_only].append(dt)
        
        # Ordenar datetimes dentro de cada dia
        for date_only in protocol_date_to_datetimes:
            protocol_date_to_datetimes[date_only] = sorted(protocol_date_to_datetimes[date_only])
        
        unique_protocol_dates = sorted(protocol_date_to_datetimes.keys())
        
        # Calcular posições normalizadas [0, 1] para este protocolo
        local_date_positions = {}
        
        if len(unique_protocol_dates) == 1:
            # Todos no mesmo dia - posição inicial (esquerda)
            local_date_positions[unique_protocol_dates[0]] = 0.0
        else:
            # Calcular intervalos e comprimir
            intervals = []
            for i in range(len(unique_protocol_dates) - 1):
                delta_days = (unique_protocol_dates[i+1] - unique_protocol_dates[i]).days
                intervals.append(max(delta_days, 0.1))
            
            compressed = [np.sqrt(interval) for interval in intervals]
            total = sum(compressed)
            if total == 0:
                total = 1
            normalized = [c / total for c in compressed]
            
            local_date_positions[unique_protocol_dates[0]] = 0.0
            cumulative = 0.0
            for i, date in enumerate(unique_protocol_dates[1:]):
                cumulative += normalized[i]
                local_date_positions[date] = cumulative
        
        # Mapear datetime -> posição local [0, 1]
        # SEM offset intra-dia - todos os eventos do mesmo dia na MESMA coluna!
        local_time_positions = {}
        for date_only, dts in protocol_date_to_datetimes.items():
            base_pos = local_date_positions[date_only]
            for dt in dts:
                local_time_positions[dt] = base_pos  # Mesma posição para mesmo dia!
        
        # Desenhar caixa de fundo
        fig.add_shape(
            type="rect",
            x0=protocol_idx - column_width/2,
            x1=protocol_idx + column_width/2,
            y0=-0.5,
            y1=len(all_files_sorted) - 0.5,
            fillcolor='#f8f9fa',
            line=dict(width=1, color='#dee2e6'),
            layer='below'
        )
        
        # Label do protocolo no topo
        fig.add_annotation(
            x=protocol_idx,
            y=len(all_files_sorted) + 0.3,
            text=f"<b>{protocol_num}</b>",
            showarrow=False,
            font=dict(size=10, color='#212529'),
            yshift=0
        )
        
        # Datas horizontais embaixo
        fig.add_shape(
            type="line",
            x0=protocol_idx - column_width/2,
            x1=protocol_idx + column_width/2,
            y0=-1.2,
            y1=-1.2,
            line=dict(color='#212529', width=2),
            layer='above'
        )
        
        fig.add_annotation(
            x=protocol_idx - column_width/2,
            y=-1.2,
            text="◀",
            showarrow=False,
            font=dict(size=10, color='#212529'),
            xshift=-5
        )
        
        fig.add_annotation(
            x=protocol_idx + column_width/2,
            y=-1.2,
            text="▶",
            showarrow=False,
            font=dict(size=10, color='#212529'),
            xshift=5
        )
        
        fig.add_annotation(
            x=protocol_idx - column_width/2,
            y=-1.5,
            text=f"<sub>{min_protocol_date.strftime('%d/%m')}</sub>",
            showarrow=False,
            font=dict(size=14, color='#212529'),
            xanchor='left'
        )
        
        fig.add_annotation(
            x=protocol_idx + column_width/2,
            y=-1.5,
            text=f"<sub>{max_protocol_date.strftime('%d/%m')}</sub>",
            showarrow=False,
            font=dict(size=14, color='#212529'),
            xanchor='right'
        )
        
        # Agrupar itens por arquivo para calcular offsets verticais
        file_items_map = defaultdict(list)
        for item in protocol_items:
            file_items_map[item['file']].append(item)
        
        # Plotar itens (protocolos e respostas)
        for item in protocol_items:
            file_idx = all_files_sorted.index(item['file'])
            
            # Usar posição temporal LOCAL deste protocolo [0, 1]
            local_time_pos = local_time_positions.get(item['date'], 0.0)
            
            # Mapear para área do protocolo [protocol_idx - column_width/2, protocol_idx + column_width/2]
            x_position = protocol_idx - column_width/2 + local_time_pos * column_width
            
            # Pequeno offset X para respostas (evitar sobreposição)
            if item['type'] == 'response':
                x_position += 0.02  # Resposta: pequeno offset à direita
            
            # CLAMP: Garantir que NUNCA ultrapasse os limites do protocolo!
            x_min = protocol_idx - column_width/2 + 0.01  # Margem mínima
            x_max = protocol_idx + column_width/2 - 0.01  # Margem máxima
            x_position = max(x_min, min(x_position, x_max))
            
            # SEM offset vertical - todos na mesma linha Y!
            y_position = file_idx
            
            if item['type'] == 'protocol':
                # PROTOCOLO (●) - Sistema de 5 cores
                if not item['is_valid']:  # Não é a versão mais recente
                    if item['has_error']:
                        color = '#FFC107'  # Amarelo - Obsoleto com erro
                        status_label = 'PROTOCOLADO (Erro Obsoleto)'
                    else:
                        color = '#FF8C00'  # Laranja - Obsoleto sem resposta
                        status_label = 'PROTOCOLADO (Obsoleto Sem Resposta)'
                elif item['has_error']:
                    color = '#DC3545'  # Vermelho - Erro atual
                    status_label = 'PROTOCOLADO (Erro Atual)'
                elif item['has_success']:
                    color = '#28A745'  # Verde - OK
                    status_label = 'PROTOCOLADO (OK)'
                else:
                    color = '#007BFF'  # Azul - Sem resposta (versão atual)
                    status_label = 'PROTOCOLADO (Sem Resposta)'
                
                symbol = 'circle'
                size = 14
                
                hover_text = f"<b>{item['file']}</b><br>"
                hover_text += f"Protocolo: {item['protocol']}<br>"
                hover_text += f"Data: {item['date_str']}<br>"
                hover_text += f"Status: ● {status_label}"
                
            else:
                # RESPOSTA (◆ ou ✖)
                if item['has_error']:
                    color = '#DC3545'  # Vermelho
                    symbol = 'x'
                    size = 16
                    status_label = f"✖ ERRO: {item.get('status_type', 'Erro')}"
                elif item['has_success']:
                    color = '#28A745'  # Verde
                    symbol = 'diamond'  # ◆
                    size = 14
                    status_label = "◆ SEM INCONSISTÊNCIA"
                else:
                    continue  # Não plota resposta sem status
                
                hover_text = f"<b>{item['file']}</b><br>"
                hover_text += f"Protocolo: {item['protocol']}<br>"
                hover_text += f"Data: {item['date_str']}<br>"
                hover_text += f"Status: {status_label}"
                
                if item.get('status_message'):
                    hover_text += f"<br>Mensagem: {item['status_message'][:150]}"
            
            fig.add_trace(go.Scatter(
                x=[x_position],
                y=[y_position],
                mode='markers',
                marker=dict(size=size, color=color, symbol=symbol,
                           line=dict(width=2, color='white')),
                showlegend=False,
                hovertext=hover_text,
                hoverinfo='text'
            ))
    
    # Linhas separadoras entre protocolos
    for i in range(len(protocols_sorted) - 1):
        fig.add_shape(
            type="line",
            x0=i + 0.5, x1=i + 0.5,
            y0=-0.5, y1=len(all_files_sorted) - 0.5,
            line=dict(color="black", width=2)
        )
    
    # V44: Altura compacta para overview
    row_height = 20 if compact else 50
    total_height = max(400, len(all_files_sorted) * row_height + 150)
    
    # Título
    if year == 'overview':
        title_text = f"<b>VISÃO GERAL - CNPJ {format_cnpj(cnpj_clean)} - TODOS OS ANOS</b><br>"
    else:
        title_text = f"<b>Matriz com Mini-Swimlanes - CNPJ {format_cnpj(cnpj_clean)} - ANO {year}</b><br>"
    
    title_text += '<sub>PROTOCOLO: 🔵 Azul=Sem Resposta | 🔴 Vermelho=Erro Atual | 🟡 Amarelo=Erro Obsoleto | 🟠 Laranja=Obsoleto Sem Resposta | 🟢 Verde=OK</sub><br>' + \
                  '<sub>RESPOSTA: ◆ Verde=Sem Inconsistência | ✖ Vermelho=Erro</sub>'
    
    fig.update_layout(
        title=title_text,
        height=total_height,
        width=max(1600, len(protocols_sorted) * 300),
        xaxis=dict(
            title='<b>Protocolo</b>',
            tickmode='array',
            tickvals=list(range(len(protocols_sorted))),
            ticktext=['' for _ in protocols_sorted],
            showgrid=False,
            range=[-0.6, len(protocols_sorted) - 0.4],
            tickfont=dict(size=18),  # ← ADICIONE: tamanho dos números
        ),
        yaxis=dict(
            title='<b>Arquivo (ordem cronológica ↓)</b>',
            tickmode='array',
            tickvals=list(range(len(all_files_sorted))),
            ticktext=[f[:50] + '...' if len(f) > 50 else f for f in all_files_sorted],
            showgrid=True,
            gridcolor='#e9ecef',
            tickfont=dict(size=9),
            range=[-2, len(all_files_sorted) + 0.8]
        ),
        plot_bgcolor='white',
        hoverlabel=dict(bgcolor="white", font_size=11)
    )
    
    return fig


# Placeholder para outras visualizações (manter compatibilidade)
def create_matrix_visualization(files_dict, protocols_info, cnpj_clean):
    return create_matrix_mini_swimlanes(files_dict, protocols_info, cnpj_clean)

def create_swimlane_by_file(files_dict, protocols_info, cnpj_clean):
    return create_matrix_mini_swimlanes(files_dict, protocols_info, cnpj_clean)

def create_detailed_table(files_dict, protocols_info, cnpj_clean):
    # Criar tabela simples
    table_data = []
    for file in sorted(files_dict.keys(), key=lambda f: get_file_first_date(f, files_dict)):
        for item in sorted(files_dict[file], key=lambda x: x['date']):
            if item['type'] == 'protocol':
                table_data.append({
                    'Arquivo': file,
                    'Protocolo': item['protocol'],
                    'Tipo': 'Protocolo',
                    'Data': item['date_str'],
                    'Status': 'Protocolado'
                })
            else:
                status = '◆ OK' if item.get('has_success') else f"✖ {item.get('status_type', 'Erro')}"
                table_data.append({
                    'Arquivo': '',
                    'Protocolo': item['protocol'],
                    'Tipo': 'Resposta',
                    'Data': item['date_str'],
                    'Status': status
                })
    
    df = pd.DataFrame(table_data)
    
    fig = go.Figure(data=[go.Table(
        header=dict(values=list(df.columns),
                   fill_color='#007BFF',
                   font=dict(color='white', size=12),
                   align='left'),
        cells=dict(values=[df[col] for col in df.columns],
                  fill_color='white',
                  align='left',
                  font=dict(size=10))
    )])
    
    fig.update_layout(
        title=f'<b>Tabela Detalhada - CNPJ {format_cnpj(cnpj_clean)}</b>',
        height=max(400, len(df) * 30 + 100)
    )
    
    return fig


def _create_compact_overview_visualization(files_dict, protocols_info, cnpj_clean, years):
    """
    Cria visualização COMPACTA com TODOS os anos juntos (NOVO NA V38!)
    
    Args:
        files_dict: Dicionário com informações dos arquivos
        protocols_info: Informações dos protocolos
        cnpj_clean: CNPJ limpo (14 dígitos)
        years: Lista de anos (ex: ['2019', '2020', '2021'])
    
    Returns:
        fig: Figura Plotly com visualização compacta
    """
    
    # Ordenar TODOS os arquivos cronologicamente
    all_files_sorted = sorted(files_dict.keys(), key=lambda f: get_file_first_date(f, files_dict))
    
    # Criar figura
    fig = go.Figure()
    
    # Altura compacta por linha
    compact_row_height = 15  # pixels
    
    # Adicionar cada arquivo como uma linha
    for idx, file in enumerate(all_files_sorted):
        # Determinar cor baseada no status
        has_error = False
        has_success = False
        
        # Verificar se tem erro em algum protocolo
        for item in files_dict[file]:
            if item['type'] == 'protocol' and item.get('has_error'):
                has_error = True
                break
        
        # Verificar se tem sucesso em alguma resposta
        for item in files_dict[file]:
            if item['type'] == 'response' and item.get('has_success'):
                has_success = True
                break
        
        # Definir cor
        if has_error:
            color = '#DC3545'  # Vermelho
            status_text = 'Erro'
        elif has_success:
            color = '#28A745'  # Verde
            status_text = 'OK'
        else:
            color = '#007BFF'  # Azul (sem resposta)
            status_text = 'Sem Resposta'
        
        # Extrair ano do arquivo
        file_year = file[:4]
        
        # Hover text
        hover_text = f"<b>{file}</b><br>"
        hover_text += f"Ano: {file_year}<br>"
        hover_text += f"Status: {status_text}"
        
        # Adicionar marcador + texto
        fig.add_trace(go.Scatter(
            x=[0.1],  # Posição fixa à esquerda
            y=[idx],
            mode='markers+text',
            marker=dict(size=8, color=color),
            text=file,
            textposition='middle right',
            textfont=dict(size=8),
            showlegend=False,
            hovertext=hover_text,
            hoverinfo='text'
        ))
    
    # Calcular altura total
    total_height = max(600, len(all_files_sorted) * compact_row_height + 200)
    
    # Configurar layout
    year_range = f"{min(years)}-{max(years)}" if len(years) > 1 else years[0]
    
    fig.update_layout(
        title=dict(
            text=f"<b>VISÃO GERAL - CNPJ {format_cnpj(cnpj_clean)} - TODOS OS ANOS ({year_range})</b><br>" +
                 "<sub>🔴 Vermelho=Erro | 🟢 Verde=OK | 🔵 Azul=Sem Resposta</sub>",
            font=dict(size=16)
        ),
        height=total_height,
        width=1400,
        xaxis=dict(
            title="",
            showgrid=False,
            showticklabels=False,
            range=[0, 1]
        ),
        yaxis=dict(
            title="<b>Arquivos (ordem cronológica ↓)</b>",
            showgrid=True,
            gridcolor='#e9ecef',
            range=[-1, len(all_files_sorted)]
        ),
        plot_bgcolor='white',
        hovermode='closest',
        hoverlabel=dict(bgcolor="white", font_size=11)
    )
    
    return fig
