"""
Protocol Verification GUI Application v1.3.4
Automates protocol verification on Fazenda DF website
Supports both separate browsers and tabbed browsing modes
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import logging
from pathlib import Path
from datetime import datetime
import sys
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

from automation import ProtocolAutomation


class ProtocolGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Verificador de Protocolos - Fazenda DF")
        self.root.geometry("700x700")
        self.root.resizable(True, True)
        
        # Always on top
        self.root.attributes('-topmost', True)
        
        # Position at bottom-right of screen
        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = 700
        window_height = 700
        x = screen_width - window_width - 20
        y = screen_height - window_height - 60
        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")
        
        # Configure logging
        self.setup_logging()
        
        # Create UI
        self.create_widgets()
        
        # Automation instances
        self.automations = []
        self.is_running = False
        
    def setup_logging(self):
        """Setup logging configuration"""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        log_file = log_dir / f"gui_app_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
            handlers=[
                logging.FileHandler(log_file, encoding="utf-8"),
                logging.StreamHandler()
            ]
        )
        
    def create_widgets(self):
        """Create GUI widgets"""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        
        # Title
        title_label = ttk.Label(
            main_frame, 
            text="Verificador de Protocolos - Fazenda DF",
            font=("Arial", 14, "bold")
        )
        title_label.grid(row=0, column=0, pady=(0, 10), sticky=tk.W)
        
        # Instructions
        instructions = ttk.Label(
            main_frame,
            text="Digite um ou mais protocolos (um por linha):\nFormato: CNPJ | Protocolo  ou  CNPJ, Protocolo",
            font=("Arial", 9),
            foreground="gray"
        )
        instructions.grid(row=1, column=0, pady=(0, 5), sticky=tk.W)
        
        # Protocol list input
        protocol_frame = ttk.LabelFrame(main_frame, text="Lista de Protocolos", padding="5")
        protocol_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        protocol_frame.columnconfigure(0, weight=1)
        protocol_frame.rowconfigure(0, weight=1)
        
        self.protocol_text = scrolledtext.ScrolledText(
            protocol_frame,
            height=8,
            width=60,
            font=("Consolas", 10)
        )
        self.protocol_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        placeholder = "Exemplo:\n27289076000135 | 20251105-210382\n27289076000135 | 20251105-210383\n06108817000164 | 20251106-123456"
        self.protocol_text.insert("1.0", placeholder)
        self.protocol_text.config(foreground="gray")
        
        self.protocol_text.bind("<FocusIn>", self.on_protocol_focus_in)
        self.protocol_text.bind("<FocusOut>", self.on_protocol_focus_out)
        
        # Options frame
        options_frame = ttk.LabelFrame(main_frame, text="Opções", padding="10")
        options_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=10)
        
        # Download files toggle (DEFAULT: OFF)
        self.download_files_var = tk.BooleanVar(value=False)
        download_check = ttk.Checkbutton(
            options_frame,
            text="Baixar arquivos anexos",
            variable=self.download_files_var
        )
        download_check.grid(row=0, column=0, sticky=tk.W, pady=2)
        
        # Export history toggle (DEFAULT: ON)
        self.export_history_var = tk.BooleanVar(value=True)
        history_check = ttk.Checkbutton(
            options_frame,
            text="Exportar histórico completo para CSV",
            variable=self.export_history_var
        )
        history_check.grid(row=1, column=0, sticky=tk.W, pady=2)
        
        # Separate browsers toggle (DEFAULT: OFF - uses tabbed mode)
        self.separate_browsers_var = tk.BooleanVar(value=False)
        separate_browsers_check = ttk.Checkbutton(
            options_frame,
            text="Abrir em browsers separados (layout em grade)",
            variable=self.separate_browsers_var,
            command=self.on_browser_mode_change
        )
        separate_browsers_check.grid(row=2, column=0, sticky=tk.W, pady=2)
        
        # Simultaneous browsers input (only visible when separate browsers mode is ON)
        self.simultaneous_frame = ttk.Frame(options_frame)
        self.simultaneous_frame.grid(row=3, column=0, sticky=tk.W, pady=2, padx=(20, 0))
        
        ttk.Label(
            self.simultaneous_frame,
            text="Browsers simultâneos:",
            font=("Arial", 9)
        ).grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        
        self.simultaneous_var = tk.StringVar(value="8")
        self.simultaneous_entry = ttk.Entry(
            self.simultaneous_frame,
            textvariable=self.simultaneous_var,
            width=5,
            font=("Arial", 9)
        )
        self.simultaneous_entry.grid(row=0, column=1, sticky=tk.W)
        
        ttk.Label(
            self.simultaneous_frame,
            text="(padrão: 8)",
            font=("Arial", 8),
            foreground="gray"
        ).grid(row=0, column=2, sticky=tk.W, padx=(5, 0))
        
        # Initially hide simultaneous browsers input
        self.simultaneous_frame.grid_remove()
        
        # Execution name input (REQUIRED)
        execution_name_frame = ttk.LabelFrame(main_frame, text="Nome da Execução (obrigatório)", padding="10")
        execution_name_frame.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=10)
        
        ttk.Label(
            execution_name_frame,
            text="Digite um nome para identificar esta execução (ex: jornal, comper, fornecedor_abc):",
            font=("Arial", 9),
            foreground="gray"
        ).grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        
        self.execution_name_var = tk.StringVar()
        self.execution_name_entry = ttk.Entry(
            execution_name_frame,
            textvariable=self.execution_name_var,
            width=40,
            font=("Arial", 10)
        )
        self.execution_name_entry.grid(row=1, column=0, sticky=(tk.W, tk.E))
        execution_name_frame.columnconfigure(0, weight=1)
        
        # Execute button
        self.execute_button = ttk.Button(
            main_frame,
            text="Executar Verificação",
            command=self.execute_verification,
            style="Accent.TButton"
        )
        self.execute_button.grid(row=5, column=0, pady=10)
        
        # Progress bar (determinate mode for showing X/Total)
        self.progress_bar = ttk.Progressbar(
            main_frame,
            mode='determinate',
            length=300
        )
        self.progress_bar.grid(row=6, column=0, pady=5)
        self.progress_bar['value'] = 0
        
        # Status label
        self.status_label = ttk.Label(
            main_frame,
            text="Aguardando...",
            font=("Arial", 9)
        )
        self.status_label.grid(row=7, column=0, pady=2)
        
        # Status text area
        status_frame = ttk.LabelFrame(main_frame, text="Log de Execução", padding="5")
        status_frame.grid(row=8, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        status_frame.columnconfigure(0, weight=1)
        status_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(8, weight=1)
        
        self.status_text = scrolledtext.ScrolledText(
            status_frame,
            height=10,
            width=60,
            state='disabled',
            font=("Consolas", 9)
        )
        self.status_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
    def on_browser_mode_change(self):
        """Handle browser mode toggle change"""
        if self.separate_browsers_var.get():
            # Show simultaneous browsers input
            self.simultaneous_frame.grid()
            max_browsers = self.simultaneous_var.get()
            self.log_status(f"Modo: Browsers separados (até {max_browsers} simultâneos)")
        else:
            # Hide simultaneous browsers input
            self.simultaneous_frame.grid_remove()
            self.log_status("Modo: Abas agrupadas por CNPJ (1 browser por CNPJ)")
    
    def on_protocol_focus_in(self, event):
        """Clear placeholder on focus"""
        if self.protocol_text.get("1.0", "end-1c").startswith("Exemplo:"):
            self.protocol_text.delete("1.0", tk.END)
            self.protocol_text.config(foreground="black")
            
    def on_protocol_focus_out(self, event):
        """Restore placeholder if empty"""
        if not self.protocol_text.get("1.0", "end-1c").strip():
            placeholder = "Exemplo:\n27289076000135 | 20251105-210382\n27289076000135 | 20251105-210383\n06108817000164 | 20251106-123456"
            self.protocol_text.insert("1.0", placeholder)
            self.protocol_text.config(foreground="gray")
    
    def log_status(self, message: str, level: str = "INFO"):
        """Log message to status text area"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {level}: {message}\n"
        
        self.status_text.config(state='normal')
        self.status_text.insert(tk.END, log_message)
        self.status_text.see(tk.END)
        self.status_text.config(state='disabled')
        
        logging.info(message)
    
    def update_progress(self, increment=1):
        """Update progress bar and status label"""
        self.completed_protocols += increment
        progress_value = self.completed_protocols
        
        # Update progress bar
        self.root.after(0, lambda: self.progress_bar.config(value=progress_value))
        
        # Update status label
        self.root.after(0, lambda: self.status_label.config(
            text=f"Processando: {self.completed_protocols}/{self.total_protocols} protocolos"
        ))
        
    def _convert_to_matriz(self, cnpj: str) -> str:
        """Convert filial CNPJ to matriz CNPJ"""
        cnpj_limpo = ''.join(filter(str.isdigit, cnpj))
        if len(cnpj_limpo) != 14:
            return cnpj
        
        # Calculate matriz
        raiz = cnpj_limpo[:8]
        cnpj_matriz_12 = raiz + "0001"
        
        # Calculate verification digits
        pesos_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        pesos_2 = [6] + pesos_1
        
        def calc_dv(numeros: str, pesos: list) -> int:
            soma = sum(int(n) * p for n, p in zip(numeros, pesos))
            resto = soma % 11
            return 0 if resto < 2 else 11 - resto
        
        dv1 = calc_dv(cnpj_matriz_12, pesos_1)
        dv2 = calc_dv(cnpj_matriz_12 + str(dv1), pesos_2)
        
        cnpj_matriz = cnpj_matriz_12 + f"{dv1}{dv2}"
        return f"{cnpj_matriz[:2]}.{cnpj_matriz[2:5]}.{cnpj_matriz[5:8]}/{cnpj_matriz[8:12]}-{cnpj_matriz[12:]}"
    
    def parse_protocol_list(self) -> list:
        """Parse protocol list from text input"""
        text = self.protocol_text.get("1.0", "end-1c").strip()
        
        if not text or text.startswith("Exemplo:"):
            return []
        
        protocols = []
        lines = text.split('\n')
        
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            match = re.match(r'(\d+)\s*[|,]\s*(.+)', line)
            if match:
                cnpj = match.group(1).strip()
                protocol = match.group(2).strip()
                protocols.append((cnpj, protocol))
            else:
                self.log_status(f"Linha {line_num} ignorada (formato inválido): {line}", "WARNING")
        
        return protocols
        
    def validate_inputs(self) -> bool:
        """Validate user inputs"""
        # Validate execution name
        execution_name = self.execution_name_var.get().strip()
        if not execution_name:
            messagebox.showerror(
                "Erro de Validação",
                "Por favor, insira um nome para a execução.\n\n"
                "Exemplo: jornal, comper, fornecedor_abc"
            )
            self.execution_name_entry.focus()
            return False
        
        # Validate protocols
        protocols = self.parse_protocol_list()
        
        if not protocols:
            messagebox.showerror(
                "Erro de Validação",
                "Por favor, insira pelo menos um protocolo válido.\n\n"
                "Formato: CNPJ | Protocolo\n"
                "Exemplo: 27289076000135 | 20251105-210382"
            )
            return False
        
        self.log_status(f"✅ Nome da execução: {execution_name}")
        self.log_status(f"✅ {len(protocols)} protocolo(s) válido(s) encontrado(s)")
        return True
        
    def execute_verification(self):
        """Execute the protocol verification in a separate thread"""
        if self.is_running:
            messagebox.showwarning("Aviso", "Uma verificação já está em andamento.")
            return
            
        if not self.validate_inputs():
            return
            
        # Clear status
        self.status_text.config(state='normal')
        self.status_text.delete(1.0, tk.END)
        self.status_text.config(state='disabled')
        
        self.status_label.config(text="Processando...")
        self.progress_bar['value'] = 0
        self.is_running = True
        self.execute_button.config(state='disabled')
        
        # Initialize progress tracking
        self.total_protocols = 0
        self.completed_protocols = 0
        
        thread = threading.Thread(target=self.run_batch_automation, daemon=True)
        thread.start()
        
    def run_batch_automation(self):
        """Run automation grouped by CNPJ or separate browsers"""
        try:
            protocols = self.parse_protocol_list()
            download_files = self.download_files_var.get()
            export_history = self.export_history_var.get()
            separate_browsers = self.separate_browsers_var.get()
            
            total = len(protocols)
            self.total_protocols = total
            self.completed_protocols = 0
            
            # Track failed protocols
            self.failed_protocols = []  # List of (cnpj, protocol) tuples
            
            # Generate execution folder name: {name}_{timestamp}
            execution_name = self.execution_name_var.get().strip()
            # Sanitize name: replace spaces with underscores, keep only alphanumeric and underscores
            execution_name_clean = ''.join(c if c.isalnum() or c == '_' else '_' for c in execution_name)
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            self.execution_timestamp = f"{execution_name_clean}_{timestamp}"
            
            # Setup progress bar
            self.root.after(0, lambda: self.progress_bar.config(maximum=total))
            
            # Check browser mode
            if separate_browsers:
                # SEPARATE BROWSERS MODE (v1.0.6 behavior)
                # Each protocol gets its own browser in grid layout
                self.log_status(f"🚀 Modo: Browsers separados (layout em grade)")
                self.log_status(f"🚀 Iniciando: {total} protocolo(s)")
                self.log_status(f"   Download anexos: {'ON' if download_files else 'OFF'}")
                self.log_status(f"   Exportar histórico: {'ON' if export_history else 'OFF'}")
                self.log_status("")
                
                completed = 0
                failed = 0
                
                # Process up to 4 protocols in parallel (grid layout)
                results = self.run_parallel_separate_browsers(protocols, download_files, export_history)
                
                for success_count, fail_count in results:
                    completed += success_count
                    failed += fail_count
            else:
                # TABBED MODE (v1.1.3 behavior - default)
                # Group protocols by ORIGINAL CNPJ (filial or matriz)
                # Each CNPJ gets its own browser, even if they have the same matriz
                # Conversion to matriz only happens INSIDE browser if protocol lookup fails
                cnpj_groups = defaultdict(list)
                for cnpj, protocol in protocols:
                    cnpj_groups[cnpj].append(protocol)
                
                num_cnpjs = len(cnpj_groups)
                self.log_status(f"🚀 Modo: Abas agrupadas por CNPJ")
                self.log_status(f"🚀 Iniciando: {total} protocolo(s) em {num_cnpjs} CNPJ(s)")
                self.log_status(f"   Download anexos: {'ON' if download_files else 'OFF'}")
                self.log_status(f"   Exportar histórico: {'ON' if export_history else 'OFF'}")
                self.log_status("")
                
                for cnpj, protos in cnpj_groups.items():
                    self.log_status(f"   CNPJ {cnpj}: {len(protos)} protocolo(s)")
                self.log_status("")
                
                completed = 0
                failed = 0
                
                # Process ALL CNPJs in parallel (1 browser per CNPJ)
                cnpj_list = list(cnpj_groups.items())
                
                self.log_status(f"🚀 Abrindo {num_cnpjs} browser(s) simultaneamente...")
                self.log_status("")
                
                self.root.after(0, lambda: self.status_label.config(
                    text=f"Processando {num_cnpjs} CNPJ(s) em paralelo..."
                ))
                
                # Run all CNPJs in parallel
                results = self.run_parallel_cnpj_batch(cnpj_list, download_files, export_history)
                
                for success_count, fail_count in results:
                    completed += success_count
                    failed += fail_count
            
            self.log_status(f"🎉 Processamento completo!")
            self.log_status(f"   Total: {total} | Sucesso: {completed} | Falhas: {failed}")
            self.log_status("")
            
            # Show failed protocols summary if any
            if self.failed_protocols:
                self.log_status("" + "="*60)
                self.log_status("❌ PROTOCOLOS FALHADOS (copie para reprocessar):")
                self.log_status("="*60)
                for cnpj, protocol in self.failed_protocols:
                    self.log_status(f"{cnpj} | {protocol}")
                self.log_status("="*60)
                self.log_status("")
            
            self.root.after(0, lambda: self.status_label.config(
                text=f"Concluído: {completed}/{total} sucesso, {failed} falhas"
            ))
            
            if failed == 0:
                self.root.after(0, lambda: messagebox.showinfo(
                    "Sucesso",
                    f"Todos os {total} protocolos foram processados com sucesso!"
                ))
            else:
                self.root.after(0, lambda: messagebox.showwarning(
                    "Concluído com Erros",
                    f"Processados: {completed}/{total}\nFalhas: {failed}\n\nVerifique o log para detalhes."
                ))
                
        except Exception as e:
            error_msg = f"Erro durante execução: {str(e)}"
            self.log_status(error_msg, "ERROR")
            logging.exception("Erro durante automação")
            self.root.after(0, lambda: messagebox.showerror("Erro", error_msg))
            
        finally:
            self.root.after(0, lambda: self.execute_button.config(state='normal'))
            self.root.after(0, lambda: self.status_label.config(text="Aguardando..."))
            self.is_running = False
            
            self.log_status("💡 Navegadores permanecem abertos para inspeção")
            self.log_status("   Feche as janelas do Chrome manualmente quando terminar")
    
    def run_parallel_cnpj_batch(self, batch_cnpjs: list, download_files: bool, export_history: bool) -> list:
        """Run a batch of CNPJs in parallel (1 browser per CNPJ)"""
        results = []
        
        with ThreadPoolExecutor(max_workers=len(batch_cnpjs)) as executor:
            futures = {}
            
            for idx, (cnpj, protocols_list) in enumerate(batch_cnpjs):
                # Grid: 4 columns x 2 rows (8 slots)
                # After 8 browsers, overlay on top (modulo 2 for rows)
                row = (idx // 4) % 2
                col = idx % 4
                
                self.log_status(f"   [{idx+1}] CNPJ: {cnpj} ({len(protocols_list)} protocolos) → Grid ({row},{col})")
                
                future = executor.submit(
                    self.run_single_cnpj,
                    cnpj, protocols_list, download_files, export_history, row, col
                )
                futures[future] = cnpj
            
            for future in as_completed(futures):
                cnpj = futures[future]
                try:
                    success_count, fail_count = future.result()
                    results.append((success_count, fail_count))
                    self.log_status(f"   ✅ CNPJ {cnpj}: {success_count} sucesso, {fail_count} falhas")
                except Exception as e:
                    self.log_status(f"   ❌ CNPJ {cnpj}: {str(e)}", "ERROR")
                    results.append((0, 1))
        
        return results
    
    def run_parallel_separate_browsers(self, protocols: list, download_files: bool, export_history: bool) -> list:
        """Run protocols in separate browsers with grid layout"""
        results = []
        
        # Get max parallel from GUI input (default: 8)
        try:
            max_parallel = int(self.simultaneous_var.get())
            if max_parallel < 1:
                max_parallel = 8
        except:
            max_parallel = 8
        
        self.log_status(f"🔢 Máximo de browsers simultâneos: {max_parallel}")
        
        # Split into batches
        for batch_start in range(0, len(protocols), max_parallel):
            batch = protocols[batch_start:batch_start + max_parallel]
            
            with ThreadPoolExecutor(max_workers=len(batch)) as executor:
                futures = {}
                
                for idx, (cnpj, protocol) in enumerate(batch):
                    # Grid: 4 columns x 2 rows (8 slots), then overlay
                    row = (idx // 4) % 2
                    col = idx % 4
                    
                    self.log_status(f"   [{batch_start + idx + 1}] CNPJ: {cnpj} | Protocolo: {protocol} → Grid ({row},{col})")
                    
                    future = executor.submit(
                        self.run_single_protocol_separate,
                        cnpj, protocol, download_files, export_history, row, col
                    )
                    futures[future] = (cnpj, protocol)
                
                for future in as_completed(futures):
                    cnpj, protocol = futures[future]
                    try:
                        success = future.result()
                        if success:
                            results.append((1, 0))
                            self.log_status(f"   ✅ CNPJ {cnpj} | Protocolo {protocol}: sucesso")
                        else:
                            results.append((0, 1))
                            self.log_status(f"   ❌ CNPJ {cnpj} | Protocolo {protocol}: falha", "ERROR")
                    except Exception as e:
                        self.log_status(f"   ❌ CNPJ {cnpj} | Protocolo {protocol}: {str(e)}", "ERROR")
                        results.append((0, 1))
        
        return results
    
    def run_single_protocol_separate(self, cnpj: str, protocol: str, download_files: bool, 
                                    export_history: bool, grid_row: int, grid_col: int) -> bool:
        """Run automation for a single protocol in separate browser"""
        try:
            automation = ProtocolAutomation(
                cnpj=cnpj,
                protocols=[protocol],  # Single protocol
                download_files=download_files,
                export_history=export_history,
                log_callback=lambda msg, level="INFO": self.log_status(f"[{cnpj[-4:]}] {msg}", level),
                progress_callback=lambda: self.update_progress(1),
                failed_protocol_callback=lambda c, p: self.failed_protocols.append((c, p)),
                grid_position=(grid_row, grid_col),
                execution_timestamp=getattr(self, 'execution_timestamp', None)
            )
            
            success_count, fail_count = automation.run_multiple_protocols()
            return success_count > 0
            
        except Exception as e:
            self.log_status(f"[{cnpj[-4:]}] Erro: {str(e)}", "ERROR")
            return False
    
    def run_single_cnpj(self, cnpj: str, protocols_list: list, download_files: bool, 
                       export_history: bool, grid_row: int, grid_col: int) -> tuple:
        """Run automation for a single CNPJ with multiple protocols in tabs"""
        try:
            automation = ProtocolAutomation(
                cnpj=cnpj,
                protocols=protocols_list,
                download_files=download_files,
                export_history=export_history,
                log_callback=lambda msg, level="INFO": self.log_status(f"[{cnpj[-4:]}] {msg}", level),
                progress_callback=lambda: self.update_progress(1),
                failed_protocol_callback=lambda c, p: self.failed_protocols.append((c, p)),
                grid_position=(grid_row, grid_col),
                execution_timestamp=getattr(self, 'execution_timestamp', None)
            )
            
            success_count, fail_count = automation.run_multiple_protocols()
            return (success_count, fail_count)
            
        except Exception as e:
            self.log_status(f"[{cnpj[-4:]}] Erro: {str(e)}", "ERROR")
            return (0, len(protocols_list))


def main():
    """Main entry point"""
    root = tk.Tk()
    app = ProtocolGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
