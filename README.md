# 📊 Fechamento Diário - Processamento

Automação para envio diário de relatórios de processamento para o Seatalk via webhook.

## 📋 Descrição

Este projeto busca dados de uma planilha do Google Sheets e envia automaticamente um relatório formatado para o Seatalk todos os dias às **8:00 da manhã (horário de Brasília)**.

## 🎯 Funcionalidades

- ✅ Busca automática de dados do Google Sheets
- ✅ Cálculo automático de percentuais (Real / Meta × 100)
- ✅ Envio formatado para webhook do Seatalk
- ✅ Execução agendada via GitHub Actions (8h BRT)
- ✅ Possibilidade de execução manual

## 📊 Relatório Gerado

O relatório inclui:
- **Data** do processamento
- **Meta** e **Fechamento** do dia
- **Delta** e **% Delta Plan**
- **Turnos (T1, T2, T3)** com Meta, Real e % de cada turno
- Link para o relatório completo

### Exemplo:
```
📊 Fechamento Diário - Processamento

📅 Data: 29/05/2026

🎯 Meta: 410.113
✖️ Fechamento: 352.921

Delta: -57.192  |  % Delta Plan: -13,95%

       Meta           Real             %
T1     131.153      103.544      78.95%
T2     141.562      135.095      95.43%
T3     137.398      114.282      83.18%

📊 Acesse o relatório completo:
[link]
```

## 🔧 Configuração

### 1. Planilha Google Sheets

O script busca dados da aba **"Filtro"** nas seguintes células:

| Célula | Descrição |
|--------|-----------|
| A1 | Data |
| B2 | Meta (Plano) |
| C2 | Fechamento (Real) |
| B5 | Delta |
| C5 | % Delta Plan |
| B8:D8 | T1 - Turno, Meta, Real |
| B9:D9 | T2 - Turno, Meta, Real |
| B10:D10 | T3 - Turno, Meta, Real |

### 2. Secrets do GitHub

Configure o secret no repositório:

1. Vá em **Settings → Secrets and variables → Actions**
2. Clique em **New repository secret**
3. Nome: `GOOGLE_CREDENTIALS`
4. Valor: Cole o conteúdo completo do arquivo `credencial.json`
5. Salve

### 3. Webhook Seatalk

O webhook está configurado no arquivo `bootseatalk.py`:
```python
WEBHOOK_URL = "https://openapi.seatalk.io/webhook/group/Vegj9IjtTQmr1wUZr4Ky_Q"
```

## 📅 Agendamento

O relatório é enviado automaticamente todos os dias às **8:00 AM (horário de Brasília)** via GitHub Actions.

Para executar manualmente:
1. Vá em **Actions** no GitHub
2. Selecione **"Daily Processing Report"**
3. Clique em **"Run workflow"**

## 🛠️ Tecnologias

- Python 3.10
- gspread (Google Sheets API)
- google-auth
- requests
- GitHub Actions

## 📦 Instalação Local

```bash
# Clone o repositório
git clone <repo-url>

# Instale as dependências
pip install -r requirements.txt

# Configure o arquivo credencial.json
# (Coloque suas credenciais do Google)

# Execute o script
python bootseatalk.py
```

## 📄 Arquivos Principais

- `bootseatalk.py` - Script principal
- `.github/workflows/daily-report.yml` - Configuração do GitHub Actions
- `requirements.txt` - Dependências do projeto
- `credencial.json` - Credenciais do Google (não versionado)

## 🔒 Segurança

- ⚠️ Nunca commite o arquivo `credencial.json` no repositório
- ✅ Use GitHub Secrets para armazenar credenciais
- ✅ O workflow limpa automaticamente as credenciais após execução

## 📝 Licença

Este projeto é de uso interno.
