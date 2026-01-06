"""
HTML to PNG Converter - Para sistemas sem Kaleido
Converte arquivos HTML salvos em imagens PNG usando Playwright
Compatível com Jupyter (asyncio)
"""

import os
import tempfile


def convert_html_to_png_playwright(html_path, png_path, width=1400, height=1000):
    """
    Converte arquivo HTML em PNG usando Playwright
    Compatível com Jupyter (usa nest_asyncio)
    
    Args:
        html_path: Caminho do arquivo HTML
        png_path: Caminho para salvar PNG
        width: Largura da imagem
        height: Altura da imagem
    """
    try:
        # Permitir nested event loops (para Jupyter)
        try:
            import nest_asyncio
            nest_asyncio.apply()
        except ImportError:
            pass
        
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={'width': width, 'height': height})
            page.goto(f'file://{os.path.abspath(html_path)}')
            page.wait_for_load_state('networkidle')
            page.screenshot(path=png_path, full_page=False)
            browser.close()
            
        return True
    except ImportError as e:
        print(f"ImportError: {e}")
        return False
    except Exception as e:
        print(f"Erro ao converter HTML→PNG com Playwright: {e}")
        return False


def convert_html_to_png_selenium(html_path, png_path, width=1400, height=1000):
    """
    Converte arquivo HTML em PNG usando Selenium
    
    Args:
        html_path: Caminho do arquivo HTML
        png_path: Caminho para salvar PNG
        width: Largura da imagem
        height: Altura da imagem
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument(f'--window-size={width},{height}')
        
        driver = webdriver.Chrome(options=options)
        driver.get(f'file://{os.path.abspath(html_path)}')
        driver.save_screenshot(png_path)
        driver.quit()
        
        return True
    except ImportError:
        return False
    except Exception as e:
        print(f"Erro ao converter HTML→PNG com Selenium: {e}")
        return False


def convert_plotly_figure_to_png(fig, png_path, width=1400, height=1000):
    """
    Converte figura Plotly em PNG
    
    Tenta 3 métodos na ordem:
    1. Kaleido (mais rápido)
    2. Salvar HTML temporário → Playwright
    3. Salvar HTML temporário → Selenium
    
    Args:
        fig: Figura Plotly
        png_path: Caminho para salvar PNG
        width: Largura da imagem
        height: Altura da imagem
        
    Returns:
        bool: True se sucesso, False se falhou
    """
    # Método 1: Tentar Kaleido
    try:
        fig.write_image(png_path, width=width, height=height, scale=2)
        return True
    except Exception:
        pass
    
    # Método 2 e 3: Salvar HTML temporário e converter
    with tempfile.NamedTemporaryFile(suffix='.html', delete=False, mode='w') as tmp:
        tmp_html = tmp.name
        fig.write_html(tmp_html)
    
    try:
        # Método 2: Playwright
        if convert_html_to_png_playwright(tmp_html, png_path, width, height):
            return True
        
        # Método 3: Selenium
        if convert_html_to_png_selenium(tmp_html, png_path, width, height):
            return True
        
        return False
    finally:
        # Limpar arquivo temporário
        try:
            os.unlink(tmp_html)
        except:
            pass


def install_playwright_chromium():
    """
    Instala Playwright e Chromium
    """
    import subprocess
    
    print("📦 Instalando Playwright...")
    subprocess.run(['pip', 'install', 'playwright', 'nest-asyncio'], check=True)
    
    print("📦 Instalando Chromium...")
    subprocess.run(['playwright', 'install', 'chromium'], check=True)
    
    print("✅ Playwright instalado!")


if __name__ == '__main__':
    print("""
    HTML to PNG Converter
    
    Para instalar dependências:
    
    Opção 1 (Playwright - RECOMENDADO):
        pip install playwright nest-asyncio
        playwright install chromium
    
    Opção 2 (Selenium):
        pip install selenium
        # Instalar chromedriver manualmente
    """)
