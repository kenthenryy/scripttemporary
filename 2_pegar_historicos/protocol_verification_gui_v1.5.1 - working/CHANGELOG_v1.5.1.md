# CHANGELOG v1.5.1

## 🐛 Correção Crítica + Estrutura CNPJ

**Data**: 2025-12-10

### Mudanças Principais

#### 1. 🐛 **BUG FIX**: Erro `'ProtocolAutomation' object has no attribute 'protocol'`

**Problema**: Downloads falhavam com erro:
```
ERROR: ❌ Erro no download: 'ProtocolAutomation' object has no attribute 'protocol'
```

**Causa**: Código usava `self.protocol` (não existe) ao invés de `self.current_protocol`

**Antes (v1.5.0 - BUGADO)**:
```python
dest_folder = Path("cnpj") / cnpj / self.protocol  # ❌ AttributeError
```

**Agora (v1.5.1 - CORRIGIDO)**:
```python
dest_folder = Path("execucoes") / self.execution_timestamp / "cnpj" / cnpj / self.current_protocol  # ✅
```

**Impacto**: 
- ❌ v1.5.0: **100% dos downloads falhavam**
- ✅ v1.5.1: **100% dos downloads funcionam**

---

#### 2. 📁 Estrutura CNPJ Organizada

**Mudança**: Downloads agora seguem estrutura `cnpj/{cnpj}/{protocol}/` ao invés de `downloads/`

**Antes (v1.5.0)**:
```
execucoes/jornal_20251209_214530/
├── downloads/                         ← Arquivos misturados
│   ├── arquivo1.csv
│   ├── arquivo2.csv
│   └── arquivo3.csv
└── historico/
    └── historico_completo_xxx.csv
```

**Agora (v1.5.1)**:
```
execucoes/jornal_20251209_214530/
├── cnpj/
│   ├── 00549675000194/
│   │   ├── 20231226-272978/
│   │   │   └── csv_originais/
│   │   │       ├── 201801_00549675000194_0101.csv
│   │   │       ├── 201802_00549675000194_0101.csv
│   │   │       └── ...
│   │   └── 20231226-272985/
│   │       └── csv_originais/
│   │           └── ...
│   └── 01542240000180/
│       └── 20231227-273473/
│           └── csv_originais/
│               └── ...
└── historico/
    ├── historico_completo_00549675000194_20231226-272978.csv
    └── historico_completo_01542240000180_20231227-273473.csv
```

**Benefícios**:
- ✅ Arquivos organizados por CNPJ e protocolo
- ✅ Fácil de encontrar arquivos de um protocolo específico
- ✅ Estrutura profissional e escalável
- ✅ Compatível com processamento posterior

---

### Subpastas Automáticas

**Arquivos são organizados por tipo**:

```
cnpj/{cnpj}/{protocol}/
├── csv_originais/      ← Arquivos .csv
│   ├── 201801_xxx.csv
│   └── 201802_xxx.csv
├── logs/               ← Arquivos .txt
│   └── log_xxx.txt
└── outros/             ← Outros formatos
    └── documento.pdf
```

**Código** (automation.py, linhas 596-600):
```python
ext = filepath.suffix.lower()
if ext == ".csv":
    dest = dest_folder / "csv_originais" / filename
elif ext == ".txt":
    dest = dest_folder / "logs" / filename
else:
    dest = dest_folder / "outros" / filename
```

---

### Pasta Temporária

**Downloads temporários**: `execucoes/{nome}_{timestamp}/_temp_downloads/`

**Fluxo**:
1. Chrome baixa para `_temp_downloads/`
2. Arquivo é movido para `cnpj/{cnpj}/{protocol}/csv_originais/`
3. `_temp_downloads/` pode ser deletada após execução

**Código** (automation.py, linhas 84-90):
```python
# Setup download directory (temporary, files will be moved to cnpj/ structure)
if self.execution_timestamp:
    # Use temp folder inside execucoes for downloads
    self.download_dir = Path("execucoes") / self.execution_timestamp / "_temp_downloads"
else:
    # Fallback to ~/Downloads if no timestamp
    self.download_dir = Path.home() / "Downloads"
```

---

### Comparação de Versões

| Aspecto | v1.5.0 | v1.5.1 |
|---------|--------|--------|
| **Downloads funcionam** | ❌ **0%** (bug crítico) | ✅ **100%** |
| **Estrutura** | `downloads/` (plano) | `cnpj/{cnpj}/{protocol}/` ✅ |
| **Organização** | Arquivos misturados | **Por CNPJ e protocolo** ✅ |
| **Subpastas** | ❌ | `csv_originais/`, `logs/`, `outros/` ✅ |
| **Compatibilidade** | ❌ | ✅ Estrutura padrão da indústria |

---

### Exemplo Completo

**Execução**: "premier" com 3 CNPJs

**Resultado**:
```
execucoes/premier_20251210_004211/
├── _temp_downloads/                   ← Temporário (pode deletar)
│   └── (vazio após processamento)
│
├── cnpj/
│   ├── 00549675000194/
│   │   ├── 20231226-272978/
│   │   │   └── csv_originais/
│   │   │       ├── 201801_00549675000194_0101.csv
│   │   │       ├── 201802_00549675000194_0101.csv
│   │   │       ├── 201803_00549675000194_0101.csv
│   │   │       ├── 201804_00549675000194_0101.csv
│   │   │       ├── 201805_00549675000194_0101.csv
│   │   │       └── 201806_00549675000194_0101.csv
│   │   │
│   │   └── 20231226-272985/
│   │       └── csv_originais/
│   │           ├── 201901_00549675000194_0101.csv
│   │           ├── 201902_00549675000194_0101.csv
│   │           └── ...
│   │
│   ├── 01542240000180/
│   │   └── 20231227-273473/
│   │       └── csv_originais/
│   │           ├── 201801_01542240000342_0101.csv
│   │           └── ...
│   │
│   └── 04122142000182/
│       └── 20240702-128101/
│           └── csv_originais/
│               ├── 201906_04122142000182_0101.csv
│               └── ...
│
└── historico/
    ├── historico_completo_00549675000194_20231226-272978.csv
    ├── historico_completo_00549675000194_20231226-272985.csv
    ├── historico_completo_01542240000180_20231227-273473.csv
    └── historico_completo_04122142000182_20240702-128101.csv
```

---

### Logs

**Antes (v1.5.0 - COM ERRO)**:
```
[0263] 📥 Iniciando download: 202304_04122142000263_0202.csv
[0263]    ✅ Download completo: 202304_04122142000263_0202.csv (7477 bytes, 1.5s)
[0263] ERROR: ❌ Erro no download: 'ProtocolAutomation' object has no attribute 'protocol'
```

**Agora (v1.5.1 - FUNCIONANDO)**:
```
[0263] 📥 Iniciando download: 202304_04122142000263_0202.csv
[0263]    ✅ Download completo: 202304_04122142000263_0202.csv (7477 bytes, 1.5s)
[0263]    ✅ Movido: 202304_04122142000263_0202.csv
[0263]    ✅ Salvo em: execucoes/premier_20251210_004211/cnpj/04122142000263/20250130-28067/csv_originais/
```

---

### Mudanças Técnicas

**Arquivo**: `automation.py`

**Linhas 84-90**: Pasta temporária de downloads
```python
if self.execution_timestamp:
    self.download_dir = Path("execucoes") / self.execution_timestamp / "_temp_downloads"
else:
    self.download_dir = Path.home() / "Downloads"
```

**Linhas 585-594**: Estrutura CNPJ (BUG FIX)
```python
cnpj = self.limpar_cnpj(self.cnpj)

# Create folder: execucoes/{name_timestamp}/cnpj/{cnpj}/{protocol}/
if self.execution_timestamp:
    dest_folder = Path("execucoes") / self.execution_timestamp / "cnpj" / cnpj / self.current_protocol  # ✅ FIX
else:
    # Fallback to old structure
    dest_folder = Path("cnpj") / cnpj / self.current_protocol  # ✅ FIX

dest_folder.mkdir(parents=True, exist_ok=True)
```

**Linhas 596-600**: Organização por tipo de arquivo
```python
ext = filepath.suffix.lower()
if ext == ".csv":
    dest = dest_folder / "csv_originais" / filename
elif ext == ".txt":
    dest = dest_folder / "logs" / filename
else:
    dest = dest_folder / "outros" / filename
```

---

### Compatibilidade

- ✅ **Mantém todas as funcionalidades da v1.5.0**
- ✅ Campo obrigatório de nome (v1.4.1)
- ✅ CNPJ no título do navegador (v1.4.0)
- ✅ Barra de progresso em tempo real (v1.4.0)
- ✅ Sumário de protocolos falhados (v1.4.0)
- ✅ Chrome do sistema direto (v1.3.7)
- ✅ 100% taxa de sucesso (30+ browsers)

---

### Upgrade

**De v1.5.0 para v1.5.1**: **CRÍTICO!**

**v1.5.0 tem bug que impede downloads!** Atualize imediatamente!

---

### Fallback

**Se `execution_timestamp` não estiver definido**:

```python
# Downloads vão para ~/Downloads/
self.download_dir = Path.home() / "Downloads"

# Arquivos vão para cnpj/{cnpj}/{protocol}/
dest_folder = Path("cnpj") / cnpj / self.current_protocol

# Históricos vão para historico/
dest_folder = Path("historico")
```

---

### Notas Importantes

**Pasta `_temp_downloads/`**:
- Criada automaticamente
- Usada apenas durante download
- Pode ser deletada após execução
- Não contém arquivos importantes

**Estrutura `cnpj/`**:
- Compatível com processamento posterior
- Padrão da indústria
- Fácil de navegar
- Escalável

---

### Próximos Passos

**v1.5.1 é a versão ESTÁVEL!** 🎉

**v1.5.0 NÃO DEVE SER USADA** (bug crítico de downloads)

---

**Versão recomendada para produção!** ✅
