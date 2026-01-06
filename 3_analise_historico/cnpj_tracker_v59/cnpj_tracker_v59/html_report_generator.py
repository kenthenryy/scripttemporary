"""
HTML Report Generator with Hierarchical Tabs
Generates a single HTML file with CNPJ tabs and year sub-tabs
"""

import html

def generate_combined_html_report(cnpj_data_list, output_path, empty_protocols_list=None):
    """
    Generate a single HTML file with all visualizations organized by tabs
    
    Args:
        cnpj_data_list: List of dicts with keys:
            - 'cnpj': CNPJ number
            - 'figures_by_year': Dict of {year: plotly_figure}
        output_path: Path to save the HTML file
    """
    
    # Start HTML with Bootstrap for tabs
    html_parts = ['''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Relatório CNPJ - Visualizações Interativas</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: white;
            margin: 0;
            padding: 0;
        }
        
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        
        .header p {
            opacity: 0.9;
            font-size: 14px;
        }
        
        /* Main tabs (CNPJs) */
        .tabs-main {
            display: flex;
            background: #f8f9fa;
            border-bottom: 2px solid #dee2e6;
            overflow-x: auto;
            white-space: nowrap;
        }
        
        .tab-main {
            padding: 15px 25px;
            cursor: pointer;
            border: none;
            background: transparent;
            font-size: 14px;
            font-weight: 500;
            color: #495057;
            transition: all 0.3s;
            border-bottom: 3px solid transparent;
        }
        
        .tab-main:hover {
            background: #e9ecef;
        }
        
        .tab-main.active {
            color: #667eea;
            border-bottom-color: #667eea;
            background: white;
        }
        
        /* Sub tabs (Years) */
        .tabs-sub {
            display: flex;
            background: white;
            border-bottom: 1px solid #dee2e6;
            padding: 10px 20px;
            gap: 10px;
            flex-wrap: wrap;
        }
        
        .tab-sub {
            padding: 8px 16px;
            cursor: pointer;
            border: 1px solid #dee2e6;
            background: white;
            font-size: 13px;
            color: #495057;
            border-radius: 4px;
            transition: all 0.3s;
        }
        
        .tab-sub:hover {
            background: #f8f9fa;
            border-color: #667eea;
        }
        
        .tab-sub.active {
            background: #667eea;
            color: white;
            border-color: #667eea;
        }
        
        /* Content */
        .content-main {
            display: none;
        }
        
        .content-main.active {
            display: block;
        }
        
        .content-sub {
            display: none;
            padding: 20px;
        }
        
        .content-sub.active {
            display: block;
        }
        
        .visualization {
            width: 100%;
            min-height: 600px;
            overflow-x: auto;
        }
        
        .visualization > div {
            width: 100% !important;
        }
        
        .plotly {
            width: 100% !important;
        }
        
        .no-data {
            text-align: center;
            padding: 60px 20px;
            color: #6c757d;
        }
        
        .last-msg-section {
            padding: 20px;
            border-top: 1px solid #dee2e6;
            background: #fdfdfd;
        }

        .last-msg-section h2 {
            font-size: 18px;
            margin-bottom: 10px;
            color: #343a40;
        }

        .last-msg-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
        }

        .last-msg-table th,
        .last-msg-table td {
            border: 1px solid #dee2e6;
            padding: 6px 8px;
            text-align: left;
            vertical-align: top;
        }

        .last-msg-table th {
            background: #f1f3f5;
            font-weight: 600;
        }

        .last-msg-table tr.highlight-row {
            background: #fff3cd;
        }

        .last-msg-table tr.highlight-row td {
            border-color: #ffeeba;
        }

        .footer {
            text-align: center;
            padding: 20px;
            color: #6c757d;
            font-size: 12px;
            border-top: 1px solid #dee2e6;
        }
    </style>
</head>
<body>
    <div class="header">
            <h1>📊 Relatório CNPJ - Visualizações Interativas</h1>
            <p>Navegue pelas abas para explorar as visualizações de cada CNPJ</p>
        </div>
        
        <!-- Main tabs (CNPJs) -->
        <div class="tabs-main" id="mainTabs">
''']
    
    # Add CNPJ tabs
    for idx, cnpj_data in enumerate(cnpj_data_list):
        cnpj = cnpj_data['cnpj']
        formatted_cnpj = format_cnpj(cnpj)
        active_class = 'active' if idx == 0 else ''
        html_parts.append(f'''
            <button class="tab-main {active_class}" onclick="showCNPJ('{cnpj}')">
                {formatted_cnpj}
            </button>
''')
    
    html_parts.append('''
        </div>
        
        <!-- Content for each CNPJ -->
        <div id="mainContent">
''')
    
    # Add content for each CNPJ
    for idx, cnpj_data in enumerate(cnpj_data_list):
        cnpj = cnpj_data['cnpj']
        figures_by_year = cnpj_data['figures_by_year']
        active_class = 'active' if idx == 0 else ''
        
        html_parts.append(f'''
            <div class="content-main {active_class}" id="cnpj-{cnpj}">
                <!-- Sub tabs (Years) -->
                <div class="tabs-sub" id="subTabs-{cnpj}">
''')
        
        # Add year tabs (overview first, then years)
        years_sorted = sorted(figures_by_year.keys(), key=lambda x: (x != 'overview', x))
        for year_idx, year in enumerate(years_sorted):
            year_active = 'active' if year_idx == 0 else ''
            year_label = 'VISÃO GERAL' if year == 'overview' else f'ANO {year}'
            html_parts.append(f'''
                    <button class="tab-sub {year_active}" onclick="showYear('{cnpj}', '{year}')">
                        {year_label}
                    </button>
''')
        
        html_parts.append('''
                </div>
                
                <!-- Year content -->
''')
        
        # Add visualizations for each year (overview first)
        years_sorted_items = sorted(figures_by_year.items(), key=lambda x: (x[0] != 'overview', x[0]))
        for year_idx, (year, fig) in enumerate(years_sorted_items):
            year_active = 'active' if year_idx == 0 else ''
            
            # Convert Plotly figure to HTML div
            # Disable all interactions except hover
            fig_html = fig.to_html(
                include_plotlyjs='cdn' if idx == 0 and year_idx == 0 else False,
                div_id=f'plot-{cnpj}-{year}',
                config={
                    'displayModeBar': False,  # Hide toolbar
                    'staticPlot': False,  # Disable all interactions
                    'displaylogo': False  # Hide Plotly logo
                }
            )
            
            html_parts.append(f'''
                <div class="content-sub {year_active}" id="year-{cnpj}-{year}">
                    <div class="visualization">
                        {fig_html}
                    </div>
                </div>
''')
        

         # ➕ NOVO BLOCO: tabela de últimas mensagens por protocolo
        protocols_info = cnpj_data.get('protocols_info', {}) or {}
        if protocols_info:
            table_rows_html = []

            for protocolo, info in sorted(protocols_info.items(), key=lambda x: x[0]):
                ultima_data = info.get('ultima_data_msg', '')
                dias = info.get('dias_desde_ultima_msg', '')
                nome = info.get('nome_ultima_msg', '')
                msg = info.get('mensagem_ultima_msg', '')
                is_resposta = info.get('ultima_msg_resposta_sistema', False)
                marcar = info.get('marcar_para_verificacao', False)

                # Escapar HTML para não quebrar a página
                nome_html = html.escape(str(nome))
                msg_html = html.escape(str(msg)).replace('\n', '<br>')

                highlight_class = 'highlight-row' if marcar else ''

                table_rows_html.append(f'''
                    <tr class="{highlight_class}">
                        <td>{html.escape(str(protocolo))}</td>
                        <td>{html.escape(str(ultima_data))}</td>
                        <td>{html.escape(str(dias))}</td>
                        <td>{nome_html}</td>
                        <td>{'Sim' if is_resposta else 'Não'}</td>
                        <td>{'Sim' if marcar else 'Não'}</td>
                        <td>{msg_html}</td>
                    </tr>
                ''')

            table_html = '''
                <div class="last-msg-section">
                    <h2>📨 Últimas mensagens por protocolo</h2>
                    <p style="font-size: 12px; color: #6c757d; margin-bottom: 8px;">
                        Linhas destacadas indicam protocolos marcados para verificação.
                    </p>
                    <table class="last-msg-table">
                        <thead>
                            <tr>
                                <th>Protocolo</th>
                                <th>Última data</th>
                                <th>Dias desde última msg</th>
                                <th>Nome</th>
                                <th>Última msg é resposta?</th>
                                <th>Marcar p/ verificação?</th>
                                <th>Mensagem</th>
                            </tr>
                        </thead>
                        <tbody>
                            {rows}
                        </tbody>
                    </table>
                </div>
            '''.format(rows=''.join(table_rows_html))

            html_parts.append(table_html)

        html_parts.append('''
            </div>
''')
    
    # Close main content and add footer
    html_parts.append('''
        </div>
        
    <div class="footer">
        <p>Gerado pelo CNPJ Tracker v58 | © 2024</p>
    </div>
    
    <script>
        function showCNPJ(cnpj) {
            // Hide all main content
            document.querySelectorAll('.content-main').forEach(el => {
                el.classList.remove('active');
            });
            
            // Remove active from all main tabs
            document.querySelectorAll('.tab-main').forEach(el => {
                el.classList.remove('active');
            });
            
            // Show selected CNPJ content
            document.getElementById('cnpj-' + cnpj).classList.add('active');
            
            // Activate clicked tab
            event.target.classList.add('active');
            
            // Show first year by default
            const firstYearTab = document.querySelector('#subTabs-' + cnpj + ' .tab-sub');
            if (firstYearTab) {
                firstYearTab.click();
            }
        }
        
        function showYear(cnpj, year) {
            // Hide all year content for this CNPJ
            document.querySelectorAll('#cnpj-' + cnpj + ' .content-sub').forEach(el => {
                el.classList.remove('active');
            });
            
            // Remove active from all year tabs for this CNPJ
            document.querySelectorAll('#subTabs-' + cnpj + ' .tab-sub').forEach(el => {
                el.classList.remove('active');
            });
            
            // Show selected year content
            document.getElementById('year-' + cnpj + '-' + year).classList.add('active');
            
            // Activate clicked tab
            event.target.classList.add('active');
        }
    </script>
</body>
</html>
''')
    
    # Write to file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(''.join(html_parts))
    
    print(f'✅ HTML combinado gerado: {output_path}')


def format_cnpj(cnpj):
    """Format CNPJ with dots and slashes"""
    if len(cnpj) != 14:
        return cnpj
    return f'{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}'
