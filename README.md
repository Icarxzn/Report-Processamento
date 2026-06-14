# 📊 Fechamento Diário - Processamento

Automação para envio diário de relatórios de processamento para o Seatalk via webhook.

## 📋 Descrição

Este projeto busca dados de uma planilha do Google Sheets e envia automaticamente um relatório formatado para o Seatalk **todos os dias às 8:00 da manhã** (horário de Brasília - UTC-3).

## 🎯 Funcionalidades

- ✅ Busca automática de dados do Google Sheets
- ✅ Cálculo automático de percentuais (Real / Meta × 100)
- ✅ Identificação do turno ofensor (menor desempenho)
- ✅ Listagem automática dos TO's não respeitados por turno
- ✅ Envio formatado para webhook do Seatalk
- ✅ **Execução automática todos os dias às 8:00 AM** (horário de Brasília)
- ✅ Possibilidade de execução manual via GitHub Actions

## 📊 Relatório Gerado

O relatório inclui:
- **Data** do processamento
- **Meta** e **Fechamento** do dia
- **Delta** e **% Delta Plan**
- **Turnos (T1, T2, T3)** com Meta, Real e % de cada turno
- Link para o relatório completo

### Exemplo:
```
📊 Fechamento Diário - Processamento Capacidade Packing

📅 Data: 29/05/2026

🎯 Meta: 410.113
✖️ Fechamento: 352.921

Delta: -57.192  |  % Delta Plan: -13,95%

           Meta           Real             %
T1     131.153      103.544      78.95%
T2     141.562      135.095      95.43%
T3     137.398      114.282      83.18%

Turno    TO´S Not Respected
────────────────────────────
T1       TO-123
T1       TO-456

📊 Acesse o relatório completo:
[link]
```

## 🔧 Configuração

### 1. Planilha Google Sheets

O script busca dados da aba **"Filtro"** nas seguintes células:

| Célula | Descrição |
|--------|-----------|
| A1 | Data do processamento |
| B2 | Meta (Plano) |
| C2 | Fechamento (Real) |
| B5 | Delta |
| C5 | % Delta Plan |
| B8:D8 | T1 - Turno, Meta, Real |
| B9:D9 | T2 - Turno, Meta, Real |
| B10:D10 | T3 - Turno, Meta, Real |
| A10+ | Lista de Turnos e TO's não respeitados |

**Nota**: Os percentuais de cada turno são calculados automaticamente (Real / Meta × 100).

### 2. Secrets do GitHub

Configure os secrets necessários no repositório:

1. Acesse **Settings → Secrets and variables → Actions**
2. Clique em **New repository secret**
3. Crie o secret:
   - **Nome**: `GOOGLE_CREDENTIALS`
   - **Valor**: Cole o conteúdo completo do arquivo `credencial.json` (credenciais da service account do Google)
4. Clique em **Add secret**

**Importante**: O arquivo `credencial.json` nunca deve ser commitado no repositório por questões de segurança.

### 3. Webhook Seatalk

O webhook está configurado no arquivo `bootseatalk.py`:
```python
WEBHOOK_URL = "https://openapi.seatalk.io/webhook/group/Vegj9IjtTQmr1wUZr4Ky_Q"
```

## 📅 Agendamento

⏰ **O relatório é enviado automaticamente todos os dias às 8:00 AM (horário de Brasília - UTC-3)**

A automação é executada via GitHub Actions através do arquivo `.github/workflows/daily-report.yml` que utiliza um cron job configurado para:
- **Horário**: 8:00 AM BRT (11:00 UTC)
- **Frequência**: Todos os dias da semana
- **Execução**: Automática (não requer intervenção manual)

### Execução Manual

Você também pode executar o relatório manualmente quando necessário:

1. Acesse a aba **Actions** no repositório GitHub
2. Selecione o workflow **"Daily Processing Report"**
3. Clique em **"Run workflow"** → **"Run workflow"**
4. O relatório será processado e enviado imediatamente

## 🛠️ Tecnologias

- **Python 3.10**
- **gspread** - Integração com Google Sheets API
- **google-auth** - Autenticação Google
- **requests** - Envio de requisições HTTP
- **GitHub Actions** - Automação e agendamento (cron)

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

- ⚠️ **NUNCA** commite o arquivo `credencial.json` no repositório
- ✅ Use **GitHub Secrets** para armazenar credenciais sensíveis
- ✅ O workflow limpa automaticamente as credenciais após cada execução
- ✅ O arquivo `credencial.json` está incluído no `.gitignore`

## ⚙️ Como Funciona

1. **GitHub Actions** aciona o workflow automaticamente às 8:00 AM (BRT) todos os dias
2. O script Python **conecta** à planilha Google Sheets usando as credenciais
3. **Busca** os dados de processamento da aba "Filtro"
4. **Calcula** percentuais e identifica o turno ofensor
5. **Formata** a mensagem com emojis e formatação clara
6. **Envia** o relatório para o webhook do Seatalk
7. **Limpa** as credenciais temporárias do ambiente

## 📊 Relatório Completo

🔗 Link permanente: [Acesse aqui a planilha completa](https://docs.google.com/spreadsheets/d/1cAVEqN-zkPA1h0KiB8mrn98OxuKRwpawOCcv6K9E3ag/edit?gid=894016051#gid=894016051)

## 📝 Licença

Este projeto é de uso interno.
