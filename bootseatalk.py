import gspread
import requests
import base64
from google.oauth2.service_account import Credentials
from playwright.sync_api import sync_playwright
from matplotlib.colors import LinearSegmentedColormap, to_hex

SPREADSHEET_ID = "11oHwzOLnFnATg_s0vv1xsSXIWhrHK_dq0l2EboI5q6Q"
SHEET_NAME = "Filtro"
SHEET_NAME_HEATMAP = "Consolidado"
HEATMAP_RANGE = "D1:H25"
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


def get_heatmap_data():
    """Busca dados hora a hora na aba Consolidado (range D1:H25)"""
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
        creds = Credentials.from_service_account_file(CRED_FILE, scopes=scopes)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(SPREADSHEET_ID).worksheet(SHEET_NAME_HEATMAP)
        range_data = sheet.range(HEATMAP_RANGE)
        rows = []
        for i in range(0, len(range_data), 5):
            row = [cell.value for cell in range_data[i:i + 5]]
            rows.append(row)
        return rows
    except Exception as e:
        print(f"❌ Erro ao buscar dados do heatmap: {e}")
        return []


def build_report(rows):
    """Constrói o relatório formatado"""
    if not rows or len(rows) < 10:
        return "❌ Sem dados suficientes na planilha."

    data = rows[0][0] if len(rows[0]) > 0 else "-"
    target_value = rows[1][1] if len(rows[1]) > 1 else "-"
    fechamento_value = rows[1][2] if len(rows[1]) > 2 else "-"
    delata_value = rows[4][1] if len(rows) > 4 and len(rows[4]) > 1 else "-"
    percent_delta_plan = rows[4][2] if len(rows) > 4 and len(rows[4]) > 2 else "-"

    t1_turno = rows[7][1] if len(rows) > 7 and len(rows[7]) > 1 else "T1"
    t1_meta = rows[7][2] if len(rows) > 7 and len(rows[7]) > 2 else "-"
    t1_real = rows[7][3] if len(rows) > 7 and len(rows[7]) > 3 else "-"
    try:
        t1_meta_float = float(str(t1_meta).replace(".", "").replace(",", "."))
        t1_real_float = float(str(t1_real).replace(".", "").replace(",", "."))
        t1_percent = f"{(t1_real_float / t1_meta_float * 100):.2f}%"
    except:
        t1_percent = "-"

    t2_turno = rows[8][1] if len(rows) > 8 and len(rows[8]) > 1 else "T2"
    t2_meta = rows[8][2] if len(rows) > 8 and len(rows[8]) > 2 else "-"
    t2_real = rows[8][3] if len(rows) > 8 and len(rows[8]) > 3 else "-"
    try:
        t2_meta_float = float(str(t2_meta).replace(".", "").replace(",", "."))
        t2_real_float = float(str(t2_real).replace(".", "").replace(",", "."))
        t2_percent = f"{(t2_real_float / t2_meta_float * 100):.2f}%"
    except:
        t2_percent = "-"

    t3_turno = rows[9][1] if len(rows) > 9 and len(rows[9]) > 1 else "T3"
    t3_meta = rows[9][2] if len(rows) > 9 and len(rows[9]) > 2 else "-"
    t3_real = rows[9][3] if len(rows) > 9 and len(rows[9]) > 3 else "-"
    try:
        t3_meta_float = float(str(t3_meta).replace(".", "").replace(",", "."))
        t3_real_float = float(str(t3_real).replace(".", "").replace(",", "."))
        t3_percent = f"{(t3_real_float / t3_meta_float * 100):.2f}%"
    except:
        t3_percent = "-"

    try:
        total_meta = t1_meta_float + t2_meta_float + t3_meta_float
        total_real = t1_real_float + t2_real_float + t3_real_float
        total_percent = f"{(total_real / total_meta * 100):.2f}%"
        total_meta_str = f"{total_meta:,.0f}".replace(",", ".")
        total_real_str = f"{total_real:,.0f}".replace(",", ".")
    except:
        total_meta_str = "-"
        total_real_str = "-"
        total_percent = "-"

    turno_ofensor = ""
    try:
        t1_float = float(str(t1_percent).replace(",", ".").replace("%", "").strip())
        t2_float = float(str(t2_percent).replace(",", ".").replace("%", "").strip())
        t3_float = float(str(t3_percent).replace(",", ".").replace("%", "").strip())

        min_value = min(t1_float, t2_float, t3_float)
        if t1_float == min_value:
            turno_ofensor = "T1"
        elif t2_float == min_value:
            turno_ofensor = "T2"
        else:
            turno_ofensor = "T3"
    except:
        pass

    emoji = get_emoji(fechamento_value, target_value)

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

    tos_list = []
    if turno_ofensor and len(rows) > 9:
        for i in range(9, len(rows)):
            if len(rows[i]) >= 2:
                turno_col = rows[i][0].strip()
                to_col = rows[i][1].strip()
                if turno_col == turno_ofensor and to_col:
                    tos_list.append(to_col)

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

    if turno_ofensor and tos_list:
        lines.append("Turno    TO´S Not Respected")
        lines.append("─" * 20)
        for to in tos_list:
            lines.append(f"{turno_ofensor}       {to}")
        lines.append("")

    if mentions:
        lines.append("")
        fyi_line = "fyi <mention-tag target='seatalk://user?email=hikaro.almeida@shopee.com' /> <mention-tag target='seatalk://user?email=thaian.braga@shopee.com' /> " + " ".join(mentions)
        lines.append(fyi_line)

    lines.append("")
    lines.append("📊 Acesse o relatório completo:")
    lines.append("https://docs.google.com/spreadsheets/d/1cAVEqN-zkPA1h0KiB8mrn98OxuKRwpawOCcv6K9E3ag/edit?gid=894016051#gid=894016051")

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


def send_image_to_seatalk(image_bytes):
    """Envia imagem para o Seatalk via webhook"""
    try:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        payload = {"tag": "image", "image_base64": {"content": b64}}
        response = requests.post(WEBHOOK_URL, json=payload)
        response.raise_for_status()
        print("✅ Heatmap enviado com sucesso para o Seatalk!")
    except requests.exceptions.RequestException as e:
        print(f"❌ Erro ao enviar heatmap para Seatalk: {e}")


def _to_number_br(raw):
    """Converte número no formato PT-BR (ponto = milhar, vírgula = decimal)"""
    raw = (raw or "").strip()
    if not raw or raw == "-":
        return None
    raw = raw.replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Tabela hora a hora — cores suaves de fundo (verde = dentro da meta,
# vermelho = fora) + coluna final "Status" com um selo ✅ / ❌.
# ---------------------------------------------------------------------------

_HEATMAP_OK = LinearSegmentedColormap.from_list(
    "dentro_do_target", ["#EAF7E9", "#B7E4B0"]
)
_HEATMAP_FORA = LinearSegmentedColormap.from_list(
    "fora_do_target", ["#FDECEA", "#F5B3AC"]
)
COR_BRANCO = "#FFFFFF"


def _cor_para_percent(percent):
    """Real vs Meta: >=100% é bom (verde suave), <100% é ruim (vermelho suave)"""
    if percent is None:
        return COR_BRANCO
    if percent < 100:
        t = (100 - percent) / 100
        t = min(max(t, 0.0), 1.0)
        return to_hex(_HEATMAP_FORA(t))
    else:
        t = (percent - 100) / 100
        t = min(max(t, 0.0), 1.0)
        return to_hex(_HEATMAP_OK(t))

_TEMPLATE_HTML = """<html>
<head>
<style>
* {{ box-sizing: border-box; }}
body {{
    margin: 0;
    font-family: 'Segoe UI', Roboto, Arial, sans-serif;
    background: transparent;
}}
#card {{
    display: inline-block;
    background: #ffffff;
    border-radius: 18px;
    box-shadow: 0 10px 30px rgba(31, 56, 100, 0.15);
    padding: 28px 34px 32px 34px;
}}
h2 {{
    margin: 0 0 22px 0;
    color: #1F3864;
    font-size: 21px;
    font-weight: 700;
    display: flex;
    align-items: center;
    gap: 12px;
    letter-spacing: 0.2px;
    white-space: nowrap;
}}
h2::before {{
    content: "";
    width: 7px;
    height: 26px;
    background: linear-gradient(180deg, #FF8A3D, #EE4D2D);
    border-radius: 4px;
    display: inline-block;
    flex-shrink: 0;
}}
table {{
    border-collapse: separate;
    border-spacing: 0;
    border-radius: 14px;
    overflow: hidden;
    font-size: 13.5px;
    box-shadow: 0 0 0 1px #ECEEF2;
    width: 100%;
}}
thead th {{
    background: linear-gradient(135deg, #1F3864 0%, #2E5090 100%);
    color: #ffffff;
    padding: 10px 16px;
    font-weight: 600;
    text-transform: uppercase;
    font-size: 11px;
    letter-spacing: 0.6px;
    text-align: center;
    white-space: nowrap;
}}
tbody td {{
    padding: 10px 18px;
    text-align: center;
    color: #33414F;
    font-weight: 500;
    border-bottom: 1px solid #EFF1F4;
    white-space: nowrap;
}}
tbody tr:nth-child(even) td {{
    background-color: #FAFBFD;
}}
tbody tr:last-child td {{
    border-bottom: none;
}}
.turno-col {{
    font-weight: 700;
    color: #1F3864;
    background: #F6F8FB !important;
}}
.real-col {{
    font-weight: 600;
}}
.percent-col {{
    font-weight: 700;
}}
.status-col {{
    font-size: 17px;
}}
</style>
</head>
<body>
<div id="card">
<h2>Fechamento Diário - Processamento Capacidade Packing</h2>
<table>
<thead>
<tr>
<th>HR</th>
<th>Slot</th>
<th>Turno</th>
<th>Meta</th>
<th>Real</th>
<th>%</th>
<th>Status</th>
</tr>
</thead>
<tbody>
{linhas}
</tbody>
</table>
</div>
</body>
</html>"""


def gerar_html_heatmap(heatmap_rows):
    """Monta o card hora a hora a partir do range D1:H25 (HR, Slot, Turno, Meta, Real).
    Sem cores de fundo — a última coluna mostra ✅ (dentro da meta) ou ❌ (fora da meta)."""
    if len(heatmap_rows) < 2:
        return None, 0

    dados = heatmap_rows[1:]

    linhas = []
    for row in dados:
        hr = row[0] if len(row) > 0 else ""
        slot = row[1] if len(row) > 1 else ""
        turno = row[2] if len(row) > 2 else ""
        meta_txt = row[3] if len(row) > 3 else ""
        real_txt = row[4] if len(row) > 4 else ""

        meta_val = _to_number_br(meta_txt)
        real_val = _to_number_br(real_txt)

        if meta_val is not None and real_val is not None and meta_val != 0:
            percent = (real_val / meta_val) * 100
            percent_txt = f"{percent:.0f}%"
            cor = _cor_para_percent(percent)
            status_txt = "✅" if percent >= 100 else "❌"
        else:
            percent_txt = "-"
            cor = COR_BRANCO
            status_txt = "-"

        linha = (
            f"<tr>"
            f'<td class="turno-col">{hr}</td>'
            f"<td>{slot}</td>"
            f"<td>{turno}</td>"
            f"<td>{meta_txt}</td>"
            f'<td class="real-col" style="background:{cor}">{real_txt}</td>'
            f'<td class="percent-col" style="background:{cor}">{percent_txt}</td>'
            f'<td class="status-col">{status_txt}</td>'
            f"</tr>"
        )
        linhas.append(linha)

    html = _TEMPLATE_HTML.format(linhas="".join(linhas))
    return html, len(dados)


def renderizar_html_para_png(html, num_linhas, largura=820):
    """Renderiza o HTML em PNG. A altura do viewport é calculada dinamicamente
    a partir do número de linhas da tabela, para a imagem nunca sair cortada
    ou pequena demais."""
    # ~40px por linha da tabela + espaço para cabeçalho/título/padding
    altura_estimada = 220 + (num_linhas * 40)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": largura, "height": altura_estimada},
            device_scale_factor=3,  # resolução mais alta -> imagem mais nítida/maior
        )
        page.set_content(html)
        elemento = page.query_selector("#card")
        imagem_bytes = elemento.screenshot()
        browser.close()
    return imagem_bytes


def gerar_imagem_heatmap():
    heatmap_rows = get_heatmap_data()
    html, num_linhas = gerar_html_heatmap(heatmap_rows)
    if html is None:
        return None
    return renderizar_html_para_png(html, num_linhas)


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

        print("\n🔄 Gerando imagem do heatmap...")
        imagem = gerar_imagem_heatmap()
        if imagem:
            send_image_to_seatalk(imagem)
            print("✅ Heatmap visual enviado!")
        else:
            print("⚠️ Não foi possível gerar o heatmap.")
    else:
        print("❌ Nenhum dado encontrado na planilha.")