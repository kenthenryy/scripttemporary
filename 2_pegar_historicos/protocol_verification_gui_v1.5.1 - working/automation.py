"""
Protocol Automation Module
Handles browser automation for protocol verification with Turnstile detection
"""

import time
import random
import shutil
import re
import csv
import pandas as pd
import threading
from pathlib import Path
from typing import Callable, Optional, List
from concurrent.futures import ThreadPoolExecutor, as_completed

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, 
    NoSuchElementException, 
    ElementClickInterceptedException,
    JavascriptException
)

# Try to import webdriver_manager
WEBDRIVER_MANAGER_AVAILABLE = False

# Global lock to prevent race conditions in WebDriver Manager
WEBDRIVER_MANAGER_LOCK = threading.Lock()
try:
    from webdriver_manager.chrome import ChromeDriverManager
    WEBDRIVER_MANAGER_AVAILABLE = True
except ImportError:
    pass


URL_CONSULT = "https://www2.agencianet.fazenda.df.gov.br/Atendimento/SAC#/Consultar"

# Turnstile retry constants
RELOAD_COOLDOWN_MIN = 4  # Minimum seconds between reloads
RELOAD_COOLDOWN_MAX = 6  # Maximum seconds between reloads
MAX_CAPTCHA_RETRIES = 5
CAPTCHA_CHECK_INTERVAL = 0.5
CAPTCHA_MAX_WAIT = 30  # Reduced from 60 - CAPTCHA usually resolves in ~6s

# Download constants
DOWNLOAD_TIMEOUT = 60  # Max 60 seconds per file
DOWNLOAD_CHECK_INTERVAL = 0.5  # Check every 0.5 seconds
PARALLEL_DOWNLOADS = 5  # Download 5 files at once

BASE_DIR = Path(__file__).parent.parent.parent.parent



class ProtocolAutomation:
    """Main automation class for protocol verification"""
    
    def __init__(
        self, 
        cnpj: str, 
        protocols: List[str],  # List of protocols for this CNPJ
        download_files: bool = True,
        export_history: bool = True,
        log_callback: Optional[Callable] = None,
        progress_callback: Optional[Callable] = None,  # Called after each protocol completes
        failed_protocol_callback: Optional[Callable] = None,  # Called when a protocol fails
        grid_position: tuple = (0, 0),  # (row, col) for 2x2 grid
        execution_timestamp: str = None  # Timestamp for this execution batch
    ):
        self.cnpj = cnpj
        self.protocols = protocols
        self.current_protocol = None  # Current protocol being processed
        self.download_files = download_files
        self.export_history = export_history
        self.log_callback = log_callback
        self.progress_callback = progress_callback
        self.failed_protocol_callback = failed_protocol_callback
        self.grid_position = grid_position
        self.execution_timestamp = execution_timestamp
        self.driver = None
        
        # Setup download directory (temporary, files will be moved to cnpj/ structure)
        if self.execution_timestamp:
            # Use temp folder inside execucoes for downloads
            # self.download_dir = Path("execucoes") / self.execution_timestamp / "_temp_downloads"


            execution_name_clean = self.execution_timestamp.rsplit("_", 1)[0]
            self.download_dir = BASE_DIR / "data" / "companies" / execution_name_clean / "execucoes" / self.execution_timestamp / "_temp_downloads"
            self.download_dir.mkdir(parents=True, exist_ok=True)

        else:
            # Fallback to ~/Downloads if no timestamp
            self.download_dir = Path.home() / "Downloads"
        
        # Turnstile retry state
        self.last_reload_ts = 0.0
        
        # Browser size (fixed)
        self.browser_width = 1256
        self.browser_height = 675
        
    def log(self, message: str, level: str = "INFO"):
        """Log message using callback or print"""
        if self.log_callback:
            self.log_callback(message, level)
        else:
            print(f"[{level}] {message}")
            
    def random_pause(self, a: float = 0.3, b: float = 0.8):
        """Random pause between actions - optimized to be faster"""
        time.sleep(random.uniform(a, b))
        
    def limpar_cnpj(self, cnpj: str) -> str:
        """Remove all non-numeric characters from CNPJ"""
        return ''.join(filter(str.isdigit, cnpj))
        
    def calcular_digitos_verificadores(self, cnpj12: str) -> str:
        """Calculate the two verification digits of a CNPJ with 12 digits"""
        pesos_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        pesos_2 = [6] + pesos_1

        def calc_dv(numeros: str, pesos: list) -> int:
            soma = sum(int(n) * p for n, p in zip(numeros, pesos))
            resto = soma % 11
            return 0 if resto < 2 else 11 - resto

        dv1 = calc_dv(cnpj12, pesos_1)
        dv2 = calc_dv(cnpj12 + str(dv1), pesos_2)

        return f"{dv1}{dv2}"
        
    def cnpj_filial_para_matriz(self, cnpj_filial: str) -> str:
        """Transform a branch CNPJ into the corresponding headquarters CNPJ"""
        cnpj = self.limpar_cnpj(cnpj_filial)
        if len(cnpj) != 14:
            raise ValueError(f"CNPJ inválido: {cnpj_filial}")

        raiz = cnpj[:8]
        cnpj_matriz_12 = raiz + "0001"
        dv = self.calcular_digitos_verificadores(cnpj_matriz_12)
        cnpj_matriz = cnpj_matriz_12 + dv

        return f"{cnpj_matriz[:2]}.{cnpj_matriz[2:5]}.{cnpj_matriz[5:8]}/{cnpj_matriz[8:12]}-{cnpj_matriz[12:]}"
    
    def _check_captcha_solved(self) -> bool:
        """Check if CAPTCHA is solved by getting Turnstile response token"""
        try:
            token = self.driver.execute_script("""
                if (window.turnstile && typeof window.turnstile.getResponse === 'function') {
                    return window.turnstile.getResponse();
                }
                return null;
            """)
            return bool(token and len(str(token)) > 10)
        except JavascriptException:
            return False
    
    def _wait_for_captcha_success(self, timeout: int = CAPTCHA_MAX_WAIT) -> bool:
        """Wait for CAPTCHA to be solved, checking efficiently"""
        self.log("⏳ Aguardando resolução do CAPTCHA...")
        self.log("   (Geralmente resolve automaticamente em 2-5 segundos)")
        
        start_time = time.time()
        check_count = 0
        
        while (time.time() - start_time) < timeout:
            check_count += 1
            
            if self._check_captcha_solved():
                elapsed = time.time() - start_time
                self.log(f"✅ CAPTCHA resolvido! (levou {elapsed:.1f}s, {check_count} verificações)")
                return True
            
            if check_count % 20 == 0:
                elapsed = time.time() - start_time
                self.log(f"   Ainda aguardando... ({elapsed:.0f}s decorridos)")
            
            time.sleep(CAPTCHA_CHECK_INTERVAL)
        
        self.log("❌ Timeout aguardando CAPTCHA", "WARNING")
        return False
    
    def _has_turnstile_error(self) -> bool:
        """Check for Turnstile error"""
        js = r"""
        try {
          var nodes = document.querySelectorAll("body *");
          for (var i=0;i<nodes.length;i++){
            var e = nodes[i];
            var cs = window.getComputedStyle(e);
            if (cs && (cs.display === 'none' || cs.visibility === 'hidden')) continue;
            var t = (e.innerText || "").trim().toLowerCase();
            if (t && t.includes("cloudflare") && t.includes("error")) return true;
            if (t && t.includes("having trouble")) return true;
          }
          return false;
        } catch(e){ return false; }
        """
        try:
            return bool(self.driver.execute_script(js))
        except JavascriptException:
            return False
    
    def _reload_page_with_cooldown(self):
        """Reload page with random cooldown (4-6 seconds)"""
        cooldown = random.uniform(RELOAD_COOLDOWN_MIN, RELOAD_COOLDOWN_MAX)
        self.log(f"🔄 Aguardando {cooldown:.1f}s antes de recarregar...")
        time.sleep(cooldown)
        self.log("Recarregando página...")
        self.driver.get(URL_CONSULT)
        self.last_reload_ts = time.time()
        time.sleep(2)  # Wait for page to start loading
        return True
    
    def _wait_for_results_page_ready(self, timeout: int = 120) -> bool:
        """Wait for results page to fully load (no 'carregando' modal, data populated)"""
        self.log("⏳ Aguardando página de resultados carregar completamente...")
        start_time = time.time()
        check_count = 0
        
        while (time.time() - start_time) < timeout:
            check_count += 1
            try:
                # Check if 'carregando' modal is NOT visible
                # Look for specific loading modal elements by ID
                loading_modals = self.driver.find_elements(By.CSS_SELECTOR, 
                    "#bloqueio-tela[aria-hidden='false'], #caixa-carregando[aria-hidden='false']")
                
                # These elements only exist when loading is active
                visible_loading = loading_modals
                
                if not visible_loading:
                    # Loading disappeared! Now check what happened:
                    
                    # 1. Check for error messages first - look for alert-danger div
                    error_alerts = self.driver.find_elements(By.CSS_SELECTOR, "div.alert-danger[aria-hidden='false']")
                    
                    if error_alerts:
                        # Found visible error alert
                        error_text = error_alerts[0].text if error_alerts else "erro desconhecido"
                        self.log(f"⚠️ Mensagem de erro detectada: {error_text}")
                        raise Exception(f"Protocolo não foi encontrado - {error_text}")
                    
                    # 2. Check if URL changed to /Resultado (success indicator)
                    current_url = self.driver.current_url
                    if "/Resultado" not in current_url:
                        # URL didn't change - still on /Consultar page
                        # This means page is ready but no navigation happened yet
                        # Continue waiting (give more time for Angular to navigate)
                        time.sleep(1.0)
                        continue
                    
                    # 3. URL changed to /Resultado! Now check if button exists
                    # This button only appears when protocol is found successfully
                    historico_button = self.driver.find_elements(By.XPATH, 
                        "//button[contains(text(), 'Histórico Completo') or contains(text(), 'historico completo')]")
                    
                    if historico_button:
                        elapsed = time.time() - start_time
                        self.log(f"✅ Página de resultados carregada! Botão 'Histórico Completo' encontrado (levou {elapsed:.1f}s)")
                        return True
                
                if check_count % 10 == 0:
                    elapsed = time.time() - start_time
                    self.log(f"   Ainda carregando... ({elapsed:.0f}s decorridos)")
                
            except Exception as e:
                # If it's a "not found" error, propagate it (don't ignore)
                if "não foi encontrado" in str(e).lower():
                    raise e
                # Ignore other errors during check
                pass
            
            time.sleep(1.0)  # Wait before next check (increased from 0.5s)
        
        self.log("⚠️ Timeout aguardando página de resultados", "WARNING")
        raise Exception("Timeout: Página de resultados não carregou no tempo esperado")
    
    def _verify_page_loaded(self, timeout=10):
        """Verify that the consultation page loaded correctly"""
        try:
            # Wait for page title or key element
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.title != "" and d.title is not None
            )
            
            # Check if we can find the protocol input field
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.ID, "Protocolo"))
            )
            
            self.log("✅ Página carregada com sucesso")
            return True
            
        except Exception as e:
            self.log(f"❌ Página não carregou corretamente: {str(e)}", "ERROR")
            return False
        
    def create_driver(self, max_retries=3):
        """Create and configure Chrome driver with automatic retry"""
        self.log("Iniciando navegador Chrome...")
        
        for attempt in range(1, max_retries + 1):
            try:
                if attempt > 1:
                    self.log(f"🔄 Tentativa {attempt}/{max_retries} de abrir navegador...", "WARNING")
                    time.sleep(2)  # Wait before retry
                
                opts = Options()
                opts.add_argument("--disable-blink-features=AutomationControlled")
                opts.add_experimental_option("excludeSwitches", ["enable-automation"])
                opts.add_experimental_option("useAutomationExtension", False)
                
                # Prevent certificate selection dialog
                opts.add_argument("--ignore-certificate-errors")
                opts.add_argument("--allow-insecure-localhost")
                opts.add_argument("--disable-client-side-phishing-detection")
                
                # Block automatic certificate selection
                prefs = {
                    "profile.default_content_setting_values.automatic_downloads": 1,
                    "profile.default_content_setting_values.client_certificates": 2,  # Block certificate requests
                }
                opts.add_experimental_option("prefs", prefs)
                
                # Always use system Chrome directly
                # WebDriver Manager causes issues with concurrent downloads and version mismatches
                self.driver = webdriver.Chrome(service=Service(), options=opts)
                
                # Create download directory and configure browser
                self.download_dir.mkdir(parents=True, exist_ok=True)
                self.driver.execute_cdp_cmd(
                    "Page.setDownloadBehavior",
                    {
                        "behavior": "allow",
                        "downloadPath": str(self.download_dir.resolve())
                    }
                )
                
                # Position browser in grid layout
                self._position_browser_in_grid()
                
                # Test if browser can load a page
                self.log("📡 Testando carregamento inicial...")
                self.driver.get(URL_CONSULT)
                time.sleep(2)
                
                # Verify page loaded correctly
                if not self._verify_page_loaded(timeout=10):
                    raise Exception("Browser abriu mas não conseguiu carregar a página")
                
                # Set browser title with CNPJ for easy identification
                try:
                    cnpj_display = self.cnpj.replace('.', '').replace('/', '').replace('-', '')
                    self.driver.execute_script(f"document.title = 'CNPJ: {cnpj_display} - ' + document.title;")
                except:
                    pass  # Not critical if title update fails
                
                self.log("✅ Navegador configurado e testado!")
                return  # Success! Exit retry loop
                
            except Exception as e:
                if attempt < max_retries:
                    self.log(f"⚠️ Falha ao abrir navegador (tentativa {attempt}/{max_retries}): {str(e)}", "WARNING")
                    # Clean up failed driver if it exists
                    try:
                        if hasattr(self, 'driver') and self.driver:
                            self.driver.quit()
                    except:
                        pass
                    continue  # Try again
                else:
                    # Final attempt failed
                    self.log(f"❌ Erro ao criar driver após {max_retries} tentativas: {str(e)}", "ERROR")
                    raise
        
    def _position_browser_in_grid(self):
        """Position browser window in grid layout with fixed size"""
        try:
            # Calculate position based on grid (row, col)
            row, col = self.grid_position
            x = col * self.browser_width
            y = row * self.browser_height
            
            # Set window size and position (no need to wait between)
            self.driver.set_window_size(self.browser_width, self.browser_height)
            self.driver.set_window_position(x, y)
            
            self.log(f"Browser posicionado em grid ({row},{col}): {x},{y} ({self.browser_width}x{self.browser_height})")
            
        except Exception as e:
            self.log(f"Aviso: Não foi possível posicionar browser: {str(e)}", "WARNING")
    
    def preencher_formulario_consulta(self):
        """Fill the consultation form with CAPTCHA verification"""
        self.log(f"Preenchendo formulário para protocolo {self.current_protocol}...")
        
        retry_count = 0
        while retry_count < MAX_CAPTCHA_RETRIES:
            try:
                self.log(f"📝 Tentativa {retry_count + 1}/{MAX_CAPTCHA_RETRIES}")
                
                self.log("Aguardando página carregar...")
                time.sleep(2)
                
                if self._has_turnstile_error():
                    self.log("⚠️ Erro do Cloudflare detectado!")
                    retry_count += 1
                    if retry_count < MAX_CAPTCHA_RETRIES:
                        time.sleep(random.uniform(2, 4))
                        self._reload_page_with_cooldown()
                        continue
                    else:
                        raise Exception("CAPTCHA com erro após múltiplas tentativas")
                
                if not self._wait_for_captcha_success():
                    self.log("⚠️ CAPTCHA não resolveu no tempo esperado")
                    retry_count += 1
                    if retry_count < MAX_CAPTCHA_RETRIES:
                        self._reload_page_with_cooldown()
                        continue
                    else:
                        raise Exception("CAPTCHA não resolveu após múltiplas tentativas")
                
                self.log("Preenchendo campo de protocolo...")
                input_field_protocolo = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.ID, "Protocolo"))
                )
                
                input_field_protocolo.clear()
                self.random_pause(0.2, 0.4)
                
                for char in self.current_protocol:
                    input_field_protocolo.send_keys(char)
                    time.sleep(random.uniform(0.03, 0.08))
                
                self.log("✅ Protocolo preenchido")
                self.random_pause(0.5, 1.0)
                
                self.log("Selecionando CNPJ...")
                
                # Wait for loading overlay to disappear
                try:
                    WebDriverWait(self.driver, 10).until(
                        EC.invisibility_of_element_located((By.ID, "bloqueio-tela"))
                    )
                except:
                    pass  # If element doesn't exist, that's fine
                
                radio_cnpj = self.driver.find_element(By.ID, "iCNPJ")
                self.driver.execute_script("arguments[0].scrollIntoView(true);", radio_cnpj)
                self.random_pause(0.3, 0.6)
                
                # Use JavaScript click to avoid interception
                self.driver.execute_script("arguments[0].click();", radio_cnpj)
                self.log("✅ CNPJ selecionado")
                self.random_pause(0.5, 1.0)
                
                # Use ORIGINAL CNPJ (not matriz)
                self.log(f"📝 Usando CNPJ original: {self.cnpj}")
                
                input_field_cnpj = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.ID, "NumeroCNPJ"))
                )
                
                input_field_cnpj.clear()
                self.random_pause(0.2, 0.4)
                
                # Fill with ORIGINAL CNPJ
                cnpj_limpo = self.limpar_cnpj(self.cnpj)
                for char in cnpj_limpo:
                    input_field_cnpj.send_keys(char)
                    time.sleep(random.uniform(0.03, 0.08))
                    
                self.log("✅ CNPJ preenchido (original)")
                self.random_pause(0.5, 1.0)
                
                # No need to check CAPTCHA again - it remains valid after initial resolution
                self.log("Clicando em Consultar...")
                btn_consultar = self.driver.find_element(By.ID, "btnConsultar")
                self.driver.execute_script("arguments[0].scrollIntoView(true);", btn_consultar)
                self.random_pause(0.3, 0.6)
                btn_consultar.click()
                
                self.log("Aguardando resultados...")
                
                # Wait for results page to fully load
                # This will:
                # 1. Wait for "carregando" to disappear
                # 2. Check if there's an error message
                # 3. Check if URL changed to /Resultado
                # 4. Check if "Histórico Completo" button exists
                self._wait_for_results_page_ready()
                self.log("✅ Formulário enviado com sucesso!")
                
                break
                
            except TimeoutException:
                if retry_count >= MAX_CAPTCHA_RETRIES - 1:
                    raise Exception(f"Timeout: Não foram encontrados resultados para o protocolo {self.current_protocol}")
                else:
                    self.log("⚠️ Timeout, tentando novamente...", "WARNING")
                    retry_count += 1
                    self._reload_page_with_cooldown()
                    
            except Exception as e:
                # Check if it's a "not found" error - if so, raise immediately (no retry)
                error_str = str(e).lower()
                is_not_found = ("não foi encontrado" in error_str or
                               "não encontrado" in error_str or
                               "nenhum resultado" in error_str or
                               "nenhum registro" in error_str or
                               "não localizado" in error_str)
                
                if is_not_found:
                    # Don't retry for "not found" errors - raise immediately for matriz fallback
                    self.log("⚠️ Erro 'não encontrado' detectado - não tentando novamente")
                    raise Exception(f"Protocolo não foi encontrado: {str(e)}")
                
                # For other errors (CAPTCHA, network, etc.), retry up to MAX_CAPTCHA_RETRIES
                if retry_count >= MAX_CAPTCHA_RETRIES - 1:
                    raise Exception(f"Erro ao preencher formulário: {str(e)}")
                else:
                    self.log(f"⚠️ Erro: {str(e)}, tentando novamente...", "WARNING")
                    retry_count += 1
                    self._reload_page_with_cooldown()
    
    def _wait_for_download_complete(self, filename: str, timeout: int = DOWNLOAD_TIMEOUT) -> bool:
        """Wait for file download to complete with smart detection"""
        filepath = self.download_dir / filename
        start_time = time.time()
        last_size = 0
        stable_count = 0
        
        while (time.time() - start_time) < timeout:
            # Check if .crdownload file exists (Chrome downloading)
            crdownload = self.download_dir / f"{filename}.crdownload"
            
            if filepath.exists() and not crdownload.exists():
                # File exists and no .crdownload - check if size is stable
                current_size = filepath.stat().st_size
                
                if current_size == last_size:
                    stable_count += 1
                    if stable_count >= 3:  # Size stable for 3 checks (1.5 seconds)
                        elapsed = time.time() - start_time
                        self.log(f"   ✅ Download completo: {filename} ({current_size} bytes, {elapsed:.1f}s)")
                        return True
                else:
                    stable_count = 0
                    last_size = current_size
            else:
                stable_count = 0
                last_size = 0
            
            time.sleep(DOWNLOAD_CHECK_INTERVAL)
        
        self.log(f"   ⚠️ Timeout aguardando download: {filename}", "WARNING")
        return False
            
    def download_and_move_file(self, anchor) -> bool:
        """Download a single file and move it to destination"""
        try:
            if not anchor.is_displayed():
                return False
                
            filename = anchor.text.strip().lstrip("- ").strip()
            if not filename:
                return False
            
            # Click to download
            self.driver.execute_script("arguments[0].scrollIntoView(true);", anchor)
            time.sleep(0.2)
            self.log(f"📥 Iniciando download: {filename}")
            self.driver.execute_script("arguments[0].click();", anchor)
            time.sleep(0.5)  # Small delay after click
            
            # Wait for download to complete
            if not self._wait_for_download_complete(filename):
                return False
            
            # Move file to destination
            filepath = self.download_dir / filename
            if not filepath.exists():
                self.log(f"   ❌ Arquivo não encontrado: {filename}", "WARNING")
                return False
            
            cnpj = self.limpar_cnpj(self.cnpj)
            
            # Create folder: execucoes/{name_timestamp}/cnpj/{cnpj}/{protocol}/
            if self.execution_timestamp:
                # dest_folder = Path("execucoes") / self.execution_timestamp / "cnpj" / cnpj / self.current_protocol


                execution_name_clean = self.execution_timestamp.rsplit("_", 1)[0]
                csv_originais = BASE_DIR / "data" / "companies" / execution_name_clean / "execucoes" / self.execution_timestamp / "csv_originais" / "cnpj" / cnpj / self.current_protocol
                logs = BASE_DIR / "data" / "companies" / execution_name_clean / "execucoes" / self.execution_timestamp / "logs" / "cnpj" / cnpj / self.current_protocol
                outros = BASE_DIR / "data" / "companies" / execution_name_clean / "execucoes" / self.execution_timestamp / "outros" / "cnpj" / cnpj / self.current_protocol
                
                
                csv_originais.mkdir(parents=True, exist_ok=True)
                logs.mkdir(parents=True, exist_ok=True)
                outros.mkdir(parents=True, exist_ok=True)


            else:
                # Fallback to old structure
                dest_folder = Path("cnpj") / cnpj / self.current_protocol
            
                dest_folder.mkdir(parents=True, exist_ok=True)
            
            ext = filepath.suffix.lower()
            if ext == ".csv":
                dest = csv_originais / "csv_originais" / filename
            elif ext == ".txt":
                dest = logs / "logs" / filename
            else:
                dest = outros / "outros" / filename
                
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(filepath), str(dest))
            self.log(f"   ✅ Movido: {dest.name}")
            return True
            
        except Exception as e:
            self.log(f"   ❌ Erro no download: {str(e)}", "ERROR")
            return False
        
    def next_page_if_exists(self):
        """Check if next page button exists and click it"""
        try:
            before = self.driver.find_element(By.CSS_SELECTOR, "ul.pagination li.active").text
            nxt = self.driver.find_element(By.LINK_TEXT, "Próximo")
            self.driver.execute_script("arguments[0].scrollIntoView(true);", nxt)
            self.random_pause(0.3, 0.6)
            nxt.click()
            
            WebDriverWait(self.driver, 10).until(
                lambda d: d.find_element(By.CSS_SELECTOR, "ul.pagination li.active").text != before
            )
            time.sleep(1)
            self.log("→ Próxima página")
            return True
        except (TimeoutException, NoSuchElementException):
            return False
            
    def search_for_attachments(self):
        """Search and download all attachments across all pages with parallel downloads"""
        self.log("🔍 Buscando anexos...")
        page_count = 1
        total_downloaded = 0
        total_failed = 0
        
        while True:
            self.log(f"📄 Página {page_count}...")
            anchors = self.driver.find_elements(By.CSS_SELECTOR, "a[ng-click*='execVizualizarAnexo']")
            
            if not anchors:
                self.log("   Nenhum anexo encontrado nesta página")
            else:
                self.log(f"   Encontrados {len(anchors)} anexo(s)")
                
                # Process in batches of PARALLEL_DOWNLOADS
                for i in range(0, len(anchors), PARALLEL_DOWNLOADS):
                    batch = anchors[i:i + PARALLEL_DOWNLOADS]
                    self.log(f"   Processando lote {i//PARALLEL_DOWNLOADS + 1} ({len(batch)} arquivo(s))...")
                    
                    # Download files in batch sequentially (browser limitation)
                    for anchor in batch:
                        if self.download_and_move_file(anchor):
                            total_downloaded += 1
                        else:
                            total_failed += 1
                    
                    # Small pause between batches
                    if i + PARALLEL_DOWNLOADS < len(anchors):
                        time.sleep(1)
                
            if not self.next_page_if_exists():
                break
                
            page_count += 1
        
        self.log(f"✅ Download concluído: {total_downloaded} sucesso, {total_failed} falhas, {page_count} página(s)")
        
    def abrir_historico_completo(self):
        """Open the complete history modal"""
        try:
            self.log("📋 Abrindo 'Histórico Completo'...")
            wait = WebDriverWait(self.driver, 20)
            botao = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(), 'Histórico Completo')]")
            ))
            
            self.driver.execute_script("arguments[0].scrollIntoView(true);", botao)
            self.random_pause(0.3, 0.6)
            botao.click()
            self.log("✅ Modal aberto")
            time.sleep(1)
            
            # Scroll to bottom of modal to ensure all content is loaded
            try:
                self.log("📜 Rolando até o final do histórico...")
                # Find the modal body
                modal_body = self.driver.find_element(By.CSS_SELECTOR, "div.modal.in div.modal-body")
                # Scroll to bottom using JavaScript
                self.driver.execute_script("""
                    var modalBody = arguments[0];
                    modalBody.scrollTop = modalBody.scrollHeight;
                """, modal_body)
                time.sleep(0.5)
                self.log("✅ Rolagem concluída")
            except Exception as e:
                self.log(f"⚠️ Não foi possível rolar modal: {str(e)}", "WARNING")
            
            return True
        except TimeoutException:
            self.log("❌ Botão 'Histórico Completo' não encontrado", "ERROR")
            return False
            
    def extrair_tabela_para_json(self):
        """Extract table data from the modal to JSON format"""
        modal = WebDriverWait(self.driver, 20).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "div.modal.in"))
        )
        
        tabela = WebDriverWait(self.driver, 20).until(
            EC.presence_of_element_located((
                By.XPATH,
                "//h4[contains(text(),'Histórico Completo do Atendimento')]/following::table[1]"
            ))
        )
        
        thead = tabela.find_element(By.TAG_NAME, "thead")
        ths = thead.find_elements(By.XPATH, "./tr/th")
        colunas = [th.text.strip().lower().replace(" ", "_") for th in ths if th.text.strip()]
        
        linhas_json = []
        trs = tabela.find_elements(By.XPATH, "./tbody/tr")
        if not trs:
            trs = tabela.find_elements(By.XPATH, "./tr")[1:]
            
        for tr in trs:
            tds = tr.find_elements(By.XPATH, "./td[not(contains(@class, 'ng-hide'))]")
            if not tds:
                continue
                
            linha = {}
            for i, td in enumerate(tds):
                nome_coluna = colunas[i] if i < len(colunas) else f"coluna_{i}"
                texto = td.text.strip()
                linha[nome_coluna] = texto
            linhas_json.append(linha)
            
        return linhas_json
        
    def get_historico(self):
        """Get complete history and return as DataFrame"""
        if not self.abrir_historico_completo():
            return None
            
        self.log("📊 Extraindo histórico...")
        tabela_json = self.extrair_tabela_para_json()
        df = pd.DataFrame(tabela_json)
        self.log(f"✅ {len(df)} registros extraídos")
        
        return df
        
    def save_historico_csv(self, df_historico):
        """Save history DataFrame to CSV file"""
        if df_historico is None or df_historico.empty:
            self.log("Nenhum dado de histórico", "WARNING")
            return
            
        cnpj = self.limpar_cnpj(self.cnpj)

        

        
        # Create folder: execucoes/{name_timestamp}/historico/
        if self.execution_timestamp:

            execution_name_clean = self.execution_timestamp.rsplit("_", 1)[0]
            # dest_folder = Path("execucoes") / self.execution_timestamp / "historico"
            dest_folder = BASE_DIR / "data" / "companies" / execution_name_clean / "execucoes" / self.execution_timestamp / "historico"

        else:
            # Fallback to old structure
            dest_folder = Path("historico")
        
        dest_folder.mkdir(parents=True, exist_ok=True)
        csv_path = dest_folder / f"historico_completo_{cnpj}_{self.current_protocol}.csv"
        
        df_historico.to_csv(
            csv_path, 
            index=False, 
            sep="|", 
            encoding="utf-8-sig", 
            quoting=csv.QUOTE_ALL
        )
        self.log(f"✅ Histórico salvo: {csv_path}")
        
    def run(self) -> bool:
        """Main execution flow - HISTORY FIRST, THEN DOWNLOADS"""
        original_cnpj = self.cnpj
        matriz_retry_attempted = False
        
        try:
            self.create_driver()  # Already loads URL_CONSULT and verifies
            
            # Fill form and submit
            try:
                self.preencher_formulario_consulta()
            except Exception as form_error:
                # Check if it's a "protocol not found" error
                error_str = str(form_error).lower()
                if ("timeout" in error_str or 
                    "não foram encontrados" in error_str or 
                    "não foi encontrado" in error_str or
                    "não encontrado" in error_str or
                    "nenhum resultado" in error_str or
                    "não localizado" in error_str):
                    self.log("⚠️ Protocolo não encontrado com CNPJ fornecido")
                    self.log("🔄 Convertendo para CNPJ matriz e tentando novamente...")
                    
                    # Calculate matriz CNPJ directly (no API call)
                    cnpj_limpo = self.limpar_cnpj(original_cnpj)
                    
                    # Check if already matriz
                    if cnpj_limpo[8:12] == "0001":
                        self.log("❌ CNPJ já é matriz, não é possível converter")
                        raise form_error
                    
                    # Convert to matriz
                    cnpj_matriz = self.cnpj_filial_para_matriz(original_cnpj)
                    self.log(f"✅ CNPJ Matriz calculado: {cnpj_matriz}")
                    self.log(f"🔄 Tentando novamente com CNPJ matriz...")
                    
                    self.cnpj = cnpj_matriz
                    matriz_retry_attempted = True
                    
                    # Reload page and retry
                    self.driver.get(URL_CONSULT)
                    time.sleep(2)
                    self.preencher_formulario_consulta()
                else:
                    raise form_error
            
            # ALWAYS open modal first (even if toggles are off)
            df_historico = self.get_historico()
            
            # Export history if enabled
            if self.export_history:
                self.save_historico_csv(df_historico)
            else:
                self.log("💾 Exportação de histórico desabilitada (toggle OFF)")
            
            # Keep modal open for inspection
            # (Modal "Histórico Completo" stays open)
            self.log("📝 Modal 'Histórico Completo' permanece aberto para inspeção")
            
            # Download attachments if enabled (AFTER history)
            if self.download_files:
                self.search_for_attachments()
            else:
                self.log("📥 Download de anexos desabilitado (toggle OFF)")
                
            self.log("🎉 Processo concluído!")
            self.log("⚠️ Navegador permanecerá aberto para inspeção")
            self.log("   Feche manualmente quando terminar")
            return True
            
        except Exception as e:
            self.log(f"❌ Erro: {str(e)}", "ERROR")
            self.log("⚠️ Navegador permanecerá aberto para debug")
            self.log("   Verifique o erro e feche manualmente")
            import traceback
            traceback.print_exc()
            return False
            
    def cleanup(self):
        """Cleanup resources - ONLY called manually, not on error"""
        if self.driver:
            try:
                self.log("Fechando navegador...")
                self.driver.quit()
            except Exception as e:
                self.log(f"Erro ao fechar: {str(e)}", "WARNING")

    def run_multiple_protocols(self) -> tuple:
        """
        Run automation for multiple protocols in tabs
        Returns: (success_count, fail_count)
        """
        success_count = 0
        fail_count = 0
        
        try:
            # Create browser once
            self.create_driver()
            self.log(f"🌐 Browser criado para CNPJ {self.cnpj}")
            self.log(f"📋 {len(self.protocols)} protocolo(s) para processar")
            self.log("")
            
            # Process each protocol in a tab
            for idx, protocol in enumerate(self.protocols):
                self.current_protocol = protocol
                
                if idx == 0:
                    # First protocol: use current tab
                    self.log(f"[Aba 1/{len(self.protocols)}] Protocolo: {protocol}")
                else:
                    # Subsequent protocols: open new tab
                    self.log(f"[Aba {idx+1}/{len(self.protocols)}] Abrindo nova aba para protocolo: {protocol}")
                    self._open_new_tab()
                
                # Process this protocol
                try:
                    success = self._process_single_protocol()
                    if success:
                        success_count += 1
                        self.log(f"✅ Protocolo {protocol} concluído com sucesso!")
                    else:
                        fail_count += 1
                        self.log(f"❌ Protocolo {protocol} falhou", "ERROR")
                        # Track failed protocol
                        if hasattr(self, 'failed_protocol_callback') and self.failed_protocol_callback:
                            try:
                                self.failed_protocol_callback(self.cnpj, protocol)
                            except:
                                pass
                except Exception as e:
                    fail_count += 1
                    self.log(f"❌ Erro no protocolo {protocol}: {str(e)}", "ERROR")
                    # Track failed protocol
                    if hasattr(self, 'failed_protocol_callback') and self.failed_protocol_callback:
                        try:
                            self.failed_protocol_callback(self.cnpj, protocol)
                        except:
                            pass
                
                # Update progress (call GUI callback if available)
                if hasattr(self, 'progress_callback') and self.progress_callback:
                    try:
                        self.progress_callback()
                    except:
                        pass
                
                self.log("")
            
            # Summary
            self.log(f"🎉 CNPJ {self.cnpj} concluído!")
            self.log(f"   Sucesso: {success_count}/{len(self.protocols)}")
            self.log(f"   Falhas: {fail_count}/{len(self.protocols)}")
            self.log(f"   {len(self.protocols)} aba(s) abertas no browser")
            self.log("⚠️ Navegador permanecerá aberto para inspeção")
            
            return (success_count, fail_count)
            
        except Exception as e:
            self.log(f"❌ Erro fatal no CNPJ {self.cnpj}: {str(e)}", "ERROR")
            import traceback
            traceback.print_exc()
            return (success_count, len(self.protocols) - success_count)

    def _open_new_tab(self):
        """Open a new tab in the current browser"""
        try:
            # Open new tab using JavaScript
            self.driver.execute_script("window.open('about:blank', '_blank');")
            
            # Switch to the new tab
            self.driver.switch_to.window(self.driver.window_handles[-1])
            
            self.log("✅ Nova aba aberta")
            
        except Exception as e:
            self.log(f"Erro ao abrir nova aba: {str(e)}", "ERROR")
            raise

    def _process_single_protocol(self) -> bool:
        """
        Process a single protocol in the current tab
        Returns: True if successful, False otherwise
        """
        original_cnpj = self.cnpj
        matriz_retry_attempted = False
        
        try:
            # Navigate to consultation page
            self.log(f"🌐 Acessando {URL_CONSULT}...")
            self.driver.get(URL_CONSULT)
            time.sleep(2)
            
            # Fill form and submit
            try:
                self.preencher_formulario_consulta()
            except Exception as form_error:
                # Check if it's a "protocol not found" error
                error_str = str(form_error).lower()
                if ("timeout" in error_str or 
                    "não foram encontrados" in error_str or 
                    "não foi encontrado" in error_str or
                    "não encontrado" in error_str or
                    "nenhum resultado" in error_str or
                    "não localizado" in error_str):
                    self.log("⚠️ Protocolo não encontrado com CNPJ fornecido")
                    self.log("🔄 Convertendo para CNPJ matriz e tentando novamente...")
                    
                    # Calculate matriz CNPJ directly (no API call)
                    cnpj_limpo = self.limpar_cnpj(original_cnpj)
                    
                    # Check if already matriz
                    if cnpj_limpo[8:12] == "0001":
                        self.log("❌ CNPJ já é matriz, não é possível converter")
                        raise form_error
                    
                    # Convert to matriz
                    cnpj_matriz = self.cnpj_filial_para_matriz(original_cnpj)
                    self.log(f"✅ CNPJ Matriz calculado: {cnpj_matriz}")
                    self.log(f"🔄 Tentando novamente com CNPJ matriz...")
                    
                    self.cnpj = cnpj_matriz
                    matriz_retry_attempted = True
                    
                    # Reload page and retry
                    self.driver.get(URL_CONSULT)
                    time.sleep(2)
                    self.preencher_formulario_consulta()
                else:
                    raise form_error
            
            # ALWAYS open modal first (even if toggles are off)
            df_historico = self.get_historico()
            
            # Export history if enabled
            if self.export_history:
                self.save_historico_csv(df_historico)
            else:
                self.log("💾 Exportação de histórico desabilitada (toggle OFF)")
            
            # Keep modal open for inspection
            # (Modal "Histórico Completo" stays open)
            self.log("📝 Modal 'Histórico Completo' permanece aberto para inspeção")
            
            # Download attachments if enabled (AFTER history)
            if self.download_files:
                self.search_for_attachments()
            else:
                self.log("📥 Download de anexos desabilitado (toggle OFF)")
            
            return True
            
        except Exception as e:
            self.log(f"❌ Erro: {str(e)}", "ERROR")
            import traceback
            traceback.print_exc()
            return False
        finally:
            # Restore original CNPJ if it was changed
            if matriz_retry_attempted:
                self.cnpj = original_cnpj
