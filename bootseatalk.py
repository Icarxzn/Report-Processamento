import gspread
import requests
from google.oauth2.service_account import Credentials

# Configurações
SPREADSHEET_ID = "11oHwzOLnFnATg_s0vv1xsSXIWhrHK_dq0l2EboI5q6Q"
SHEET_NAME = "Filtro"
WEBHOOK_URL = "https://openapi.seatalk.io/webhook/group/O7JKKe30TayPXcH_a1Z09Q"
CRED_FILE = "credencial.json"
REPORT_LINK = "https://docs.google.com/spreadsheets/d/1cAVEqN-zkPA1h0KiB8mrn98OxuKRwpawOCcv6K9E3ag/edit?gid=894016051#gid=894016051"

def get_emoji(value, target):
    """Retorna emoji baseado na comparação com o target"""
    try:
        val = float(str(value).replace(",", ".").replace("%", "").strip())
        tgt = float(str(target).replace(",", ".").replace("%", "").strip())
        return "✔️" if val >= tgt else "✖️"
    except:
        return "✖️"

def get_sheet_data():
    """Busca dados da planilha do Google Sheets"""
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
        creds = Credentials.from_service_account_file(CRED_FILE, scopes=scopes)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(SPREADSHEET_ID).worksheet(SHEET_NAME)
        return sheet.get_all_values()
    except Exception as e:
        print(f"❌ Erro ao buscar dados da planilha: {e}")
        return []

def build_report(rows):
    """Constrói o relatório formatado"""
    if not rows or len(rows) < 10:
        return "❌ Sem dados suficientes na planilha."
    
    # Busca valores das células
    data = rows[0][0] if len(rows[0]) > 0 else "-"  # A1
    target_value = rows[1][1] if len(rows[1]) > 1 else "-"  # B2 (Plano)
    fechamento_value = rows[1][2] if len(rows[1]) > 2 else "-"  # C2 (Real)
    delata_value = rows[4][1] if len(rows) > 4 and len(rows[4]) > 1 else "-"  # B5 (Delta)
    percent_delta_plan = rows[4][2] if len(rows) > 4 and len(rows[4]) > 2 else "-"  # C5 (% Delta Plan)
    
    # T1 - Turno, Meta, Real, % (linha 8 = índice 7, colunas B=1, C=2, D=3, E=4)
    t1_turno = rows[7][1] if len(rows) > 7 and len(rows[7]) > 1 else "T1"  # B8
    t1_meta = rows[7][2] if len(rows) > 7 and len(rows[7]) > 2 else "-"  # C8
    t1_real = rows[7][3] if len(rows) > 7 and len(rows[7]) > 3 else "-"  # D8
    # Calcula o percentual: Real / Meta * 100
    try:
        t1_meta_float = float(str(t1_meta).replace(".", "").replace(",", "."))
        t1_real_float = float(str(t1_real).replace(".", "").replace(",", "."))
        t1_percent = f"{(t1_real_float / t1_meta_float * 100):.2f}%"
    except:
        t1_percent = "-"
    
    # T2 - Turno, Meta, Real, % (linha 9 = índice 8)
    t2_turno = rows[8][1] if len(rows) > 8 and len(rows[8]) > 1 else "T2"  # B9
    t2_meta = rows[8][2] if len(rows) > 8 and len(rows[8]) > 2 else "-"  # C9
    t2_real = rows[8][3] if len(rows) > 8 and len(rows[8]) > 3 else "-"  # D9
    # Calcula o percentual: Real / Meta * 100
    try:
        t2_meta_float = float(str(t2_meta).replace(".", "").replace(",", "."))
        t2_real_float = float(str(t2_real).replace(".", "").replace(",", "."))
        t2_percent = f"{(t2_real_float / t2_meta_float * 100):.2f}%"
    except:
        t2_percent = "-"
    
    # T3 - Turno, Meta, Real, % (linha 10 = índice 9)
    t3_turno = rows[9][1] if len(rows) > 9 and len(rows[9]) > 1 else "T3"  # B10
    t3_meta = rows[9][2] if len(rows) > 9 and len(rows[9]) > 2 else "-"  # C10
    t3_real = rows[9][3] if len(rows) > 9 and len(rows[9]) > 3 else "-"  # D10
    # Calcula o percentual: Real / Meta * 100
    try:
        t3_meta_float = float(str(t3_meta).replace(".", "").replace(",", "."))
        t3_real_float = float(str(t3_real).replace(".", "").replace(",", "."))
        t3_percent = f"{(t3_real_float / t3_meta_float * 100):.2f}%"
    except:
        t3_percent = "-"
    
    # Calcula totais
    try:
        total_meta = t1_meta_float + t2_meta_float + t3_meta_float
        total_real = t1_real_float + t2_real_float + t3_real_float
        total_percent = f"{(total_real / total_meta * 100):.2f}%"
        # Formata os totais com separador de milhar
        total_meta_str = f"{total_meta:,.0f}".replace(",", ".")
        total_real_str = f"{total_real:,.0f}".replace(",", ".")
    except:
        total_meta_str = "-"
        total_real_str = "-"
        total_percent = "-"
    
    # Determina o turno ofensor (maior valor de %)
    turno_ofensor = ""
    try:
        t1_float = float(str(t1_percent).replace(",", ".").replace("%", "").strip())
        t2_float = float(str(t2_percent).replace(",", ".").replace("%", "").strip())
        t3_float = float(str(t3_percent).replace(",", ".").replace("%", "").strip())
        
        # Turno ofensor é o que tem MENOR percentual (pior desempenho)
        min_value = min(t1_float, t2_float, t3_float)
        if t1_float == min_value:
            turno_ofensor = "T1"
        elif t2_float == min_value:
            turno_ofensor = "T2"
        else:
            turno_ofensor = "T3"
    except:
        pass
    
    # Determina emoji
    emoji = get_emoji(fechamento_value, target_value)
    
    # Identifica turnos fora do target (abaixo de 100%)
    turnos_fora_target = []
    try:
        if t1_float < 100:
            turnos_fora_target.append("T1")
        if t2_float < 100:
            turnos_fora_target.append("T2")
        if t3_float < 100:
            turnos_fora_target.append("T3")
    except:
        pass
    
    # Monta as menções baseadas nos turnos fora do target
    mentions = []
    if "T1" in turnos_fora_target:
        mentions.extend([
            "<mention-tag target='seatalk://user?email=caio.flor@shopee.com' />",
            "<mention-tag target='seatalk://user?email=gustavo.motta@shopee.com' />"
        ])
    if "T2" in turnos_fora_target:
        mentions.extend([
            "<mention-tag target='seatalk://user?email=gabriel.apereira@shopee.com' />",
            "<mention-tag target='seatalk://user?email=laudenor.junior@shopee.com' />"
        ])
    if "T3" in turnos_fora_target:
        mentions.extend([
            "<mention-tag target='seatalk://user?email=pedro.duarte@shopee.com' />",
            "<mention-tag target='seatalk://user?email=alexandro.silva@shopee.com' />"
        ])
    
    # Busca TO's do turno ofensor (a partir da linha 10)
    tos_list = []
    if turno_ofensor and len(rows) > 9:
        for i in range(9, len(rows)):
            if len(rows[i]) >= 2:
                turno_col = rows[i][0].strip()
                to_col = rows[i][1].strip()
                if turno_col == turno_ofensor and to_col:
                    tos_list.append(to_col)
    
    # Monta o relatório
    lines = [
        "📊 Fechamento Diário - Processamento Capacidade Packing",
        "",
        f"📅 Data: {data}",
        "",
        f"🎯 Meta: {target_value}",
        f"{emoji} Fechamento: {fechamento_value}",
        "",
        f"Delta: {delata_value}  |  % Delta Plan: {percent_delta_plan}",
        "",
        "           Meta           Real             %",
        f"T1     {t1_meta}      {t1_real}      {t1_percent}",
        f"T2     {t2_meta}      {t2_real}      {t2_percent}",
        f"T3     {t3_meta}      {t3_real}      {t3_percent}",
        "",
    ]
    
    # Adiciona TO's se houver
    if turno_ofensor and tos_list:
        lines.append("Turno    TO´S Not Respected")
        lines.append("─" * 20)
        for to in tos_list:
            lines.append(f"{turno_ofensor}       {to}")
        lines.append("")
    
    # Adiciona menções SOMENTE se houver turnos fora do target
    if mentions:
        lines.append("")
        fyi_line = "fyi <mention-tag target='seatalk://user?email=hikaro.almeida@shopee.com' /> <mention-tag target='seatalk://user?email=thaian.braga@shopee.com' /> " + " ".join(mentions)
        lines.append(fyi_line)
    
    lines.append("")
    lines.append("📊 Acesse o relatório completo:")
    lines.append("https://docs.google.com/spreadsheets/d/1WcrqSIEuXBUXxxOI6VklIF1x_Kl1OXPi18TEj1cs_aQ/edit?gid=2113883777#gid=2113883777")

    return "\n".join(lines)

def send_to_seatalk(message):
    """Envia mensagem para o Seatalk via webhook"""
    try:
        payload = {"tag": "text", "text": {"content": message}}
        response = requests.post(WEBHOOK_URL, json=payload)
        response.raise_for_status()
        print("✅ Mensagem enviada com sucesso para o Seatalk!")
    except requests.exceptions.RequestException as e:
        print(f"❌ Erro ao enviar para Seatalk: {e}")

if __name__ == "__main__":
    print("🔄 Buscando dados da planilha...")
    rows = get_sheet_data()
    
    if rows:
        print(f"✅ {len(rows)} linhas encontradas\n")
        report = build_report(rows)
        print("=" * 60)
        print(report)
        print("=" * 60)
        print("\n🔄 Enviando para o Seatalk...")
        send_to_seatalk(report)
    else:
        print("❌ Nenhum dado encontrado na planilha.")
