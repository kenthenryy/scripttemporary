"""
CNPJ Tracker - Módulo de Geração de Relatório PDF
Versão 38 - Layout profissional com divisórias, espaçamento e hierarquia visual
"""

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, Table, TableStyle, Preformatted, HRFlowable
from reportlab.lib import colors
from datetime import datetime
import tempfile
import os
import re
import pandas as pd
from collections import defaultdict

# Importar conversor HTML→PNG
try:
    from html_to_png_converter import convert_plotly_figure_to_png
    HAS_HTML_CONVERTER = True
except ImportError:
    HAS_HTML_CONVERTER = False


def format_cnpj(cnpj_digits):
    """Formata CNPJ com pontuação"""
    if len(cnpj_digits) == 14:
        return f"{cnpj_digits[:2]}.{cnpj_digits[2:5]}.{cnpj_digits[5:8]}/{cnpj_digits[8:12]}-{cnpj_digits[12:14]}"
    return cnpj_digits


def extract_date_from_protocol(protocol_num):
    """Extrai data do número do protocolo (formato: YYYYMMDD-XXXXXX)
    
    Returns:
        tuple: (year, month) ou (None, None) se não conseguir extrair
    """
    match = re.match(r'^(\d{4})(\d{2})\d{2}-\d+$', protocol_num)
    if match:
        year = match.group(1)
        month = match.group(2)
        return (year, month)
    return (None, None)


def add_page_number(canvas, doc):
    """Adiciona número de página no rodapé"""
    canvas.saveState()
    canvas.setFont('Helvetica', 9)
    canvas.setFillColor(colors.HexColor('#7F8C8D'))
    page_num = canvas.getPageNumber()
    text = f"Página {page_num}"
    canvas.drawRightString(A4[0] - 1.5*cm, 1*cm, text)
    canvas.restoreState()


def create_divider(width=1, color='#34495E', spaceBefore=0.5, spaceAfter=0.5):
    """Cria uma linha divisória horizontal"""
    return HRFlowable(
        width="100%",
        thickness=width,
        color=colors.HexColor(color),
        spaceBefore=spaceBefore*cm,
        spaceAfter=spaceAfter*cm,
        hAlign='CENTER',
        vAlign='BOTTOM',
        dash=None
    )


def generate_combined_pdf_report(cnpj_data_list, output_path, empty_protocols_info=None):
    """
    Gera relatório PDF combinado com múltiplos CNPJs - Layout Profissional
    
    Args:
        cnpj_data_list: Lista de dicts, cada um com:
            {
                'cnpj': str,
                'figures_by_year': dict {year: plotly_figure},
                'errors_by_key': dict {year: [lista de erros]} (opcional),
                'protocols_info': dict
            }
        output_path: Caminho do PDF de saída
    """
    
    # Cores profissionais
    COLOR_PRIMARY = colors.HexColor('#2C3E50')
    COLOR_SECONDARY = colors.HexColor('#34495E')
    COLOR_ACCENT = colors.HexColor('#7F8C8D')
    COLOR_BG_LIGHT = colors.HexColor('#F8F9FA')
    COLOR_DIVIDER = colors.HexColor('#BDC3C7')
    
    # Criar documento PDF em A4 RETRATO (portrait) com rodapé
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=1.5*cm,
        leftMargin=1.5*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    # Estilos profissionais
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=COLOR_PRIMARY,
        spaceAfter=10,
        spaceBefore=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'Subtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=COLOR_SECONDARY,
        spaceAfter=20,
        spaceBefore=5,
        alignment=TA_CENTER,
        fontName='Helvetica'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=COLOR_PRIMARY,
        spaceAfter=6,
        spaceBefore=10,
        fontName='Helvetica-Bold',
        borderWidth=0,
        borderPadding=8,
        borderColor=COLOR_DIVIDER,
        borderRadius=0,
        backColor=COLOR_BG_LIGHT
    )
    
    subheading_style = ParagraphStyle(
        'SubHeading',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=COLOR_SECONDARY,
        spaceAfter=8,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    code_style = ParagraphStyle(
        'CodeStyle',
        parent=styles['Code'],
        fontSize=8,
        fontName='Courier',
        leftIndent=15,
        spaceAfter=4,
        textColor=COLOR_SECONDARY,
        backColor=COLOR_BG_LIGHT,
        borderWidth=0.5,
        borderColor=COLOR_DIVIDER,
        borderPadding=8
    )
    
    # Elementos do PDF
    story = []
    
    # ==================== CAPA PROFISSIONAL ====================
    story.append(Spacer(1, 3*cm))
    story.append(Paragraph("RELATÓRIO DE ANÁLISE DE PROTOCOLOS", title_style))
    story.append(Spacer(1, 0.3*cm))
    
    # Linha divisória decorativa
    story.append(create_divider(width=2, color='#2C3E50', spaceBefore=0, spaceAfter=0))
    
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("Sistema CNPJ Tracker", subtitle_style))
    story.append(PageBreak())
    
    # ==================== SEÇÕES POR CNPJ ====================
    
    temp_image_paths = []
    
    for cnpj_idx, cnpj_data in enumerate(cnpj_data_list, 1):
        cnpj_clean = cnpj_data['cnpj']
        figures_by_year = cnpj_data['figures_by_year']
        protocols_info = cnpj_data['protocols_info']
        errors_by_key = cnpj_data.get('errors_by_key', {})  # Opcional
        
        # Divisória antes de cada CNPJ (exceto o primeiro)
        if cnpj_idx > 1:
            story.append(create_divider(width=1, color='#34495E', spaceBefore=1, spaceAfter=1))
        
        # Agrupar protocolos por ano DOS ARQUIVOS (não por ano do protocolo)
        # Um protocolo pode aparecer em múltiplos anos se tiver arquivos de anos diferentes
        protocols_by_year = defaultdict(set)  # Usar set para evitar duplicatas
        files_dict = cnpj_data.get('files_dict', {})
        
        # files_dict structure: {file_name: [events]}
        # file_name format: yyymm_cnpj_xxxx.csv
        for file_name, events in files_dict.items():
            # Extrair ano do nome do arquivo (primeiros 4 caracteres)
            file_year = file_name[:4]  # '2019' de '201901_09477652000439_0101.csv'
            
            # Extrair protocolos dos eventos deste arquivo
            for event in events:
                protocol_num = event.get('protocol')
                if protocol_num:
                    protocols_by_year[file_year].add(protocol_num)
        
        # Converter sets para listas ordenadas
        protocols_by_year = {year: sorted(list(protocols)) for year, protocols in protocols_by_year.items()}
        
        # ========== PÁGINAS DE VISUALIZAÇÃO POR ANO ==========
        # Separar 'overview' dos anos individuais
        years_to_plot = [y for y in sorted(figures_by_year.keys()) if y != 'overview']
        
        # Se existe overview, adicionar primeiro
        if 'overview' in figures_by_year:
            fig = figures_by_year['overview']
            
            # Título da página com fundo
            story.append(Paragraph(f"CNPJ {format_cnpj(cnpj_clean)} - VISÃO GERAL (TODOS OS ANOS)", heading_style))
            story.append(Spacer(1, 0.2*cm))
            
            # ========== LISTA DE PROTOCOLOS (compacta) - TODOS OS PROTOCOLOS ==========
            if protocols_by_year:  # Se houver algum protocolo
                story.append(Paragraph("<b>Protocolos:</b>", subheading_style))
                story.append(Spacer(1, 0.1*cm))
                
                # Mostrar TODOS os protocolos (de todos os anos)
                all_protocols = []
                for y in sorted(protocols_by_year.keys()):
                    all_protocols.extend(protocols_by_year[y])
                
                protocol_data = [[f"{cnpj_clean}|{p}"] for p in sorted(all_protocols)]
                
                protocol_table = Table(protocol_data, colWidths=[18*cm])
                protocol_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), COLOR_BG_LIGHT),
                    ('TEXTCOLOR', (0, 0), (-1, -1), COLOR_SECONDARY),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
                    ('FONTSIZE', (0, 0), (-1, -1), 7),  # Menor
                    ('GRID', (0, 0), (-1, -1), 0.5, COLOR_DIVIDER),
                    ('TOPPADDING', (0, 0), (-1, -1), 2),  # Menor
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 2),  # Menor
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ]))
                
                story.append(protocol_table)
            
            story.append(Spacer(1, 0.2*cm))
            
            # Converter figura Plotly em imagem PNG
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
                temp_image_paths.append(tmp_path)
                
                # Tentar converter com HTML→PNG se Kaleido falhar
                if HAS_HTML_CONVERTER:
                    success = convert_plotly_figure_to_png(fig, tmp_path, width=1400, height=1000)
                    if not success:
                        raise ValueError("Falha ao converter figura em PNG. Instale Playwright: pip install playwright && playwright install chromium")
                else:
                    fig.write_image(tmp_path, width=1400, height=1000, scale=2)
                
                # Imagem com borda (altura reduzida para caber com lista de protocolos)
                img = Image(tmp_path, width=18*cm, height=11*cm)
                
                # Criar tabela para adicionar borda à imagem
                img_table = Table([[img]], colWidths=[18*cm], rowHeights=[11*cm])
                img_table.setStyle(TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('BOX', (0, 0), (-1, -1), 1, COLOR_DIVIDER),
                    ('TOPPADDING', (0, 0), (-1, -1), 5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                    ('LEFTPADDING', (0, 0), (-1, -1), 5),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 5),
                ]))
                
                story.append(img_table)
                
                # Adicionar lista de erros únicos (se houver)
                if 'overview' in errors_by_key and errors_by_key['overview']:
                    story.append(Spacer(1, 0.2*cm))
                    story.append(Paragraph("<b>Erros Únicos encontrados:</b>", subheading_style))
                    story.append(Spacer(1, 0.1*cm))
                    
                    # Criar lista de erros
                    error_items = []
                    for idx, error in enumerate(errors_by_key['overview'], 1):
                        error_items.append([f"{idx}.", error[:300]])  # Limitar a 300 caracteres
                    
                    error_table = Table(error_items, colWidths=[0.8*cm, 17*cm])
                    error_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#FFF3CD')),
                        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#856404')),
                        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 0), (-1, -1), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#FFC107')),
                        ('TOPPADDING', (0, 0), (-1, -1), 2),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                        ('LEFTPADDING', (0, 0), (-1, -1), 4),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                    ]))
                    
                    story.append(error_table)
                
                story.append(Spacer(1, 0.5*cm))
                story.append(PageBreak())
        
        # Agora adicionar visualizações por ano
        for year_idx, year in enumerate(years_to_plot, 1):
            fig = figures_by_year[year]
            
            # Título da página com fundo
            story.append(Paragraph(f"CNPJ {format_cnpj(cnpj_clean)} - ANO {year}", heading_style))
            story.append(Spacer(1, 0.2*cm))
            
            # ========== LISTA DE PROTOCOLOS DESTE ANO (compacta) ==========
            if year in protocols_by_year and protocols_by_year[year]:
                story.append(Paragraph("<b>Protocolos:</b>", subheading_style))
                story.append(Spacer(1, 0.1*cm))
                
                # Mostrar APENAS protocolos que têm arquivos deste ano específico
                protocol_data = [[f"{cnpj_clean}|{p}"] for p in protocols_by_year[year]]
                
                protocol_table = Table(protocol_data, colWidths=[18*cm])
                protocol_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), COLOR_BG_LIGHT),
                    ('TEXTCOLOR', (0, 0), (-1, -1), COLOR_SECONDARY),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
                    ('FONTSIZE', (0, 0), (-1, -1), 7),
                    ('GRID', (0, 0), (-1, -1), 0.5, COLOR_DIVIDER),
                    ('TOPPADDING', (0, 0), (-1, -1), 2),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ]))
                
                story.append(protocol_table)
                story.append(Spacer(1, 0.2*cm))
            
            # Converter figura Plotly em imagem PNG
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
                temp_image_paths.append(tmp_path)
                
                # Tentar converter com HTML→PNG se Kaleido falhar
                if HAS_HTML_CONVERTER:
                    success = convert_plotly_figure_to_png(fig, tmp_path, width=1400, height=750)
                    if not success:
                        raise ValueError("Falha ao converter figura em PNG. Instale Playwright: pip install playwright && playwright install chromium")
                else:
                    fig.write_image(tmp_path, width=1400, height=750, scale=2)
                
                # Imagem com borda (altura reduzida)
                img = Image(tmp_path, width=18*cm, height=11*cm)
                
                # Criar tabela para adicionar borda à imagem
                img_table = Table([[img]], colWidths=[18*cm], rowHeights=[11*cm])
                img_table.setStyle(TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('BOX', (0, 0), (-1, -1), 1, COLOR_DIVIDER),
                    ('TOPPADDING', (0, 0), (-1, -1), 5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                    ('LEFTPADDING', (0, 0), (-1, -1), 5),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 5),
                ]))
                
                story.append(img_table)
                
                # Adicionar lista de erros únicos (se houver)
                if year in errors_by_key and errors_by_key[year]:
                    story.append(Spacer(1, 0.2*cm))
                    story.append(Paragraph("<b>Erros Únicos encontrados:</b>", subheading_style))
                    story.append(Spacer(1, 0.1*cm))
                    
                    # Criar lista de erros
                    error_items = []
                    for idx, error in enumerate(errors_by_key[year], 1):
                        error_items.append([f"{idx}.", error[:300]])  # Limitar a 300 caracteres
                    
                    error_table = Table(error_items, colWidths=[0.8*cm, 17*cm])
                    error_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#FFF3CD')),
                        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#856404')),
                        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 0), (-1, -1), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#FFC107')),
                        ('TOPPADDING', (0, 0), (-1, -1), 2),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                        ('LEFTPADDING', (0, 0), (-1, -1), 4),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                    ]))
                    
                    story.append(error_table)
            
            # Divisória fina após cada visualização
            if year_idx < len(years_to_plot):
                story.append(Spacer(1, 0.5*cm))
            
            story.append(PageBreak())
    
    # ========== SEÇÃO DE PROTOCOLOS VAZIOS (NO FINAL) ==========
    if empty_protocols_info:
        # Adicionar divisória antes da seção
        story.append(create_divider(width=2, color='#E67E22', spaceBefore=1, spaceAfter=1))
        
        # Título da seção
        empty_heading_style = ParagraphStyle(
            'EmptyHeading',
            parent=heading_style,
            textColor=colors.HexColor('#E67E22'),
            fontSize=14,
            spaceAfter=0.3*cm
        )
        story.append(Paragraph("⚠️ PROTOCOLOS SEM ARQUIVOS CSV", empty_heading_style))
        story.append(Spacer(1, 0.3*cm))
        
        # Agrupar por CNPJ e criar tabela
        for cnpj_clean, empty_protocols in sorted(empty_protocols_info.items()):
            if not empty_protocols:
                continue
            
            # Subtítulo com CNPJ
            story.append(Paragraph(f"<b>CNPJ {format_cnpj(cnpj_clean)}</b>", subheading_style))
            story.append(Spacer(1, 0.1*cm))
            
            # Criar tabela simples: CNPJ|Protocolo
            empty_data = [[f"{cnpj_clean}|{protocol}"] for protocol in sorted(empty_protocols.keys())]
            
            empty_table = Table(empty_data, colWidths=[18*cm])
            empty_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#FFF3CD')),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#856404')),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
                ('FONTSIZE', (0, 0), (-1, -1), 7),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E67E22')),
                ('TOPPADDING', (0, 0), (-1, -1), 2),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ]))
            
            story.append(empty_table)
            story.append(Spacer(1, 0.5*cm))
    
    # Construir PDF com rodapé
    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    
    # Limpar arquivos temporários
    for tmp_path in temp_image_paths:
        try:
            os.unlink(tmp_path)
        except:
            pass
    
    return output_path


def generate_pdf_report(figures_by_year, files_dict, protocols_info, cnpj_clean, output_path, processing_summary=None):
    """
    Wrapper para compatibilidade com versões anteriores
    Gera PDF para um único CNPJ
    """
    cnpj_data_list = [{
        'cnpj': cnpj_clean,
        'figures_by_year': figures_by_year,
        'protocols_info': protocols_info
    }]
    
    return generate_combined_pdf_report(cnpj_data_list, output_path)
