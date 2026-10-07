import os
import sys
import json
import base64
from collections import defaultdict
from datetime import datetime, timedelta

import gspread
import requests
from google.oauth2.service_account import Credentials
from playwright.sync_api import sync_playwright

SPREADSHEET_ID = "11oHwzOLnFnATg_s0vv1xsSXIWhrHK_dq0l2EboI5q6Q"
SHEET_NAME = "Filtro"
WEBHOOK_URL = os.environ.get("SEATALK_WEBHOOK_URL", "https://openapi.seatalk.io/webhook/group/O7JKKe30TayPXcH_a1Z09Q")
REPORT_LINK = "https://docs.google.com/spreadsheets/d/1cAVEqN-zkPA1h0KiB8mrn98OxuKRwpawOCcv6K9E3ag/edit?gid=894016051#gid=894016051"
CRED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "credencial.json")

TURNOS = ("T1", "T2", "T3")
TARGET_PCT = 100.0           # Real >= Meta = dentro do target

# Aba Filtro (espelha a Consolidado): A1 data | B2 plano | C2 real | B5 delta | C5 % delta | B8:E10 turno, meta, real, %
RANGE_FILTRO = "Filtro!A1:E10"

# Visão semanal: Meta = soma de "capacidade" (Plano Capacidade) e Realizado = soma de
# "soc_packing" (Capacidade), ambos por data + turno.
RANGE_PLANO = "Plano Capacidade!A2:E"   # Data | Hora | Tipo processo | capacidade | Turno
RANGE_REAL = "Capacidade!A2:P"          # B cutoff_date | H soc_packing | P Turno ajustado
DIAS_PT = ("SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM")

MENCOES_TURNO = {
    "T1": ["diego.alves@shopee.com", "pollyana.araujo@shopee.com"],
    "T2": ["rhayanne.kedma@shopee.com", "laudenor.junior@shopee.com"],
    "T3": ["alex.santossilva@shopee.com", "alexandro.silva@shopee.com"],
}
MENCOES_FYI = ["hikaro.almeida@shopee.com", "thaian.braga@shopee.com", "gustavo.motta@shopee.com"]


# ----------------------------------------------------------------------------
# Leitura da planilha
# ----------------------------------------------------------------------------

def get_planilha():
    scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    creds_json = os.environ.get("GOOGLE_CREDENTIALS")
    if creds_json:
        creds = Credentials.from_service_account_info(json.loads(creds_json), scopes=scopes)
    else:
        creds = Credentials.from_service_account_file(CRED_FILE, scopes=scopes)
    return gspread.authorize(creds).open_by_key(SPREADSHEET_ID)


def get_filtro(planilha):
    return planilha.values_get(RANGE_FILTRO).get("values", [])


def dias_da_semana(data_ref):
    """Semana de segunda a domingo da data de referência, sem atravessar a virada do mês
    (ex.: 1ª semana de outubro/2026 = 01/10 a 04/10; a seguinte = 05/10 a 11/10).
    O report de segunda (referência domingo) fecha a semana; o de terça (referência segunda) já abre a nova."""
    inicio = max(data_ref - timedelta(days=data_ref.weekday()), data_ref.replace(day=1))
    fim = data_ref + timedelta(days=6 - data_ref.weekday())
    if fim.month != data_ref.month:
        fim = (data_ref.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]


def get_semana(planilha, data_ref):
    """{(data, turno): {"meta", "real"}} da semana da referência, mais o dia anterior (para o delta)."""
    ranges = planilha.values_batch_get(
        [RANGE_PLANO, RANGE_REAL],
        params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "FORMATTED_STRING"},
    )["valueRanges"]
    plano, real = (r.get("values", []) for r in ranges)

    dias = {d.strftime("%d/%m/%Y") for d in dias_da_semana(data_ref) + [data_ref - timedelta(days=1)]}
    soma = defaultdict(lambda: {"meta": 0.0, "real": 0.0})

    def _somar(linhas, col_data, col_turno, col_valor, campo):
        for linha in linhas:
            if len(linha) <= max(col_data, col_turno, col_valor):
                continue
            data, turno = str(linha[col_data]).strip(), str(linha[col_turno]).strip()
            valor = linha[col_valor]
            if data in dias and turno in TURNOS and isinstance(valor, (int, float)):
                soma[(datetime.strptime(data, "%d/%m/%Y").date(), turno)][campo] += valor

    _somar(plano, 0, 4, 3, "meta")
    _somar(real, 1, 15, 7, "real")
    return soma


def _cel(rows, linha, coluna):
    if linha < len(rows) and coluna < len(rows[linha]):
        return str(rows[linha][coluna]).strip()
    return ""


def _numero(texto):
    """'276.975' -> 276975 | '-21,77%' -> -21.77"""
    try:
        return float(texto.replace("%", "").replace(".", "").replace(",", ".").strip())
    except ValueError:
        return None


def montar_dados(rows):
    data_txt = _cel(rows, 0, 0)
    try:
        data_ref = datetime.strptime(data_txt, "%d/%m/%Y").date()
    except ValueError:
        raise ValueError(f"Data (Filtro!A1) vazia ou inválida: {data_txt!r}")

    plano, real = _numero(_cel(rows, 1, 1)), _numero(_cel(rows, 1, 2))
    if not plano or real is None:
        raise ValueError("Plano/Real (Filtro!B2:C2) vazios ou inválidos.")

    turnos = {}
    for linha in range(7, 10):
        turno = _cel(rows, linha, 1)
        meta, real_t = _numero(_cel(rows, linha, 2)), _numero(_cel(rows, linha, 3))
        if turno in TURNOS:
            turnos[turno] = {
                "meta": meta,
                "real": real_t,
                "pct": (real_t / meta * 100) if meta and real_t is not None else None,
            }
    if len(turnos) != len(TURNOS):
        raise ValueError("Tabela de turnos (Filtro!B8:E10) incompleta.")

    return {
        "data_ref": data_ref,
        "plano": plano,
        "real": real,
        "pct": real / plano * 100,
        "delta": _numero(_cel(rows, 4, 1)) if _cel(rows, 4, 1) else real - plano,
        "delta_pct": _cel(rows, 4, 2) or f"{(real / plano - 1) * 100:.2f}%".replace(".", ","),
        "turnos": turnos,
    }


# ----------------------------------------------------------------------------
# Texto do report
# ----------------------------------------------------------------------------

def fmt_int(n):
    return "-" if n is None else f"{n:,.0f}".replace(",", ".")


def fmt_pct(v):
    return "-" if v is None else f"{v:.2f}%".replace(".", ",")


def _mencao(email):
    return f"<mention-tag target='seatalk://user?email={email}' />"


def turnos_fora_target(dados):
    return [t for t in TURNOS if dados["turnos"][t]["pct"] is not None and dados["turnos"][t]["pct"] < TARGET_PCT]


def build_report(dados):
    emoji = "✔️" if dados["real"] >= dados["plano"] else "✖️"
    lines = [
        "📊 Fechamento Diário - Processamento Capacidade Packing",
        "",
        f"📅 Data: {dados['data_ref'].strftime('%d/%m/%Y')}",
        "",
        f"🎯 Meta: {fmt_int(dados['plano'])}",
        f"{emoji} Fechamento: {fmt_int(dados['real'])}",
        "",
        f"Delta: {fmt_int(dados['delta'])}  |  % Delta Plan: {dados['delta_pct']}",
        "",
        "Turno    Meta       Real        %",
    ]
    for t in TURNOS:
        r = dados["turnos"][t]
        lines.append(f"{t}     {fmt_int(r['meta'])}    {fmt_int(r['real'])}    {fmt_pct(r['pct'])}")

    fora = turnos_fora_target(dados)
    if fora:
        mencoes = [_mencao(e) for e in MENCOES_FYI] + [_mencao(e) for t in fora for e in MENCOES_TURNO[t]]
        lines += ["", "fyi " + " ".join(mencoes)]

    lines += ["", "📊 Acesse o relatório completo:", REPORT_LINK]
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# Imagem
# ----------------------------------------------------------------------------

def _classe(pct):
    if pct is None:
        return "sem"
    if pct >= TARGET_PCT:
        return "ok"
    if pct >= 90:
        return "alerta"
    return "fora"


def _linha(rotulo, meta, real, pct, total=False):
    classe = _classe(pct)
    status = {"ok": "✓ Meta batida", "alerta": "Próximo da meta", "fora": "✗ Abaixo da meta", "sem": "Sem dado"}[classe]
    return f"""
          <tr class="{'total' if total else ''}">
            <td class="turno-col">{rotulo}</td>
            <td class="num">{fmt_int(meta)}</td>
            <td class="num real {classe}">{fmt_int(real)}</td>
            <td class="num"><span class="pct {classe}">{fmt_pct(pct)}</span></td>
            <td><span class="badge {classe}">{status}</span></td>
          </tr>"""


def gerar_html(dados):
    linhas = "".join(_linha(t, r["meta"], r["real"], r["pct"]) for t, r in dados["turnos"].items())
    linhas += _linha("Total", dados["plano"], dados["real"], dados["pct"], total=True)

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8">
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: 'Segoe UI', 'Inter', Roboto, Arial, sans-serif; background: #FFFFFF; color: #1F2937; -webkit-font-smoothing: antialiased; }}
#card {{ width: 820px; background: #F4F6FA; }}

.header {{
  background: linear-gradient(120deg, #1F3864 0%, #2E5090 100%);
  border-bottom: 4px solid #EE4D2D;
  padding: 22px 28px; color: #FFFFFF;
  display: flex; justify-content: space-between; align-items: center;
}}
.header .marca {{ font-size: 12.5px; letter-spacing: 2px; font-weight: 600; color: #FFB08F; }}
.header h1 {{ font-size: 23px; font-weight: 800; margin-top: 2px; }}
.header .meta {{ text-align: right; font-size: 13px; color: #D6DEEE; line-height: 1.6; }}
.header .meta b {{ color: #FFFFFF; font-size: 16px; }}

.content {{ padding: 20px; }}
.secao {{ background: #FFFFFF; border-radius: 14px; box-shadow: 0 1px 3px rgba(16,24,40,.08); overflow: hidden; }}

table {{ width: 100%; border-collapse: collapse; font-size: 17px; }}
thead th {{
  text-align: center; padding: 14px 18px; font-size: 12.5px; color: #FFFFFF; font-weight: 700;
  letter-spacing: .8px; text-transform: uppercase; background: #1F2D3D;
}}
thead th:first-child {{ text-align: left; }}
tbody td {{ padding: 16px 18px; border-bottom: 1px solid #EEF0F3; text-align: center; font-variant-numeric: tabular-nums; }}
td.turno-col {{ text-align: left; font-weight: 800; color: #1F3864; font-size: 18px; }}
td.num {{ font-weight: 700; }}
td.real.ok {{ color: #15803D; }}
td.real.alerta {{ color: #B45309; }}
td.real.fora {{ color: #B91C1C; }}
.pct {{ display: inline-block; min-width: 92px; padding: 6px 10px; border-radius: 8px; font-weight: 800; }}
.pct.ok {{ background: #2E9D5B; color: #FFFFFF; }}
.pct.alerta {{ background: #FDE68A; color: #7C4A03; }}
.pct.fora {{ background: #DC2626; color: #FFFFFF; }}
.pct.sem {{ background: #F1F3F6; color: #8A94A6; }}
.badge {{ display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 700; white-space: nowrap; }}
.badge.ok {{ background: #DCFCE7; color: #15803D; }}
.badge.alerta {{ background: #FEF3C7; color: #B45309; }}
.badge.fora {{ background: #FEE2E2; color: #B91C1C; }}
.badge.sem {{ background: #F1F3F6; color: #8A94A6; }}
tr.total td {{ background: #F4F6FA; border-bottom: none; font-size: 18px; }}
tr.total td.turno-col {{ text-transform: uppercase; letter-spacing: .5px; }}
</style></head>
<body>
<div id="card">
  <div class="header">
    <div>
      <div class="marca">SHOPEE · SOC-PE2</div>
      <h1>Processamento · Capacidade Packing</h1>
    </div>
    <div class="meta">Fechamento diário<br><b>{dados['data_ref'].strftime('%d/%m/%Y')}</b><br>Delta {fmt_int(dados['delta'])} ({dados['delta_pct']})</div>
  </div>
  <div class="content">
    <div class="secao">
      <table>
        <thead><tr><th>Turno</th><th>Meta</th><th>Realizado</th><th>%</th><th>Status</th></tr></thead>
        <tbody>{linhas}
        </tbody>
      </table>
    </div>
  </div>
</div>
</body></html>"""


def _pct(meta, real):
    """% de atingimento; None quando não há realizado (turno ainda não fechado) ou meta."""
    return real / meta * 100 if meta and real else None


def _total(celulas):
    """Soma só os turnos com realizado, para um turno em aberto não derrubar o %."""
    com_dado = [c for c in celulas if c["pct"] is not None]
    meta = sum(c["meta"] for c in com_dado)
    real = sum(c["real"] for c in com_dado)
    return {"meta": meta, "real": real, "pct": _pct(meta, real)}


def montar_semana(soma, data_ref):
    dias = dias_da_semana(data_ref)
    grade = {}
    for t in TURNOS:
        grade[t] = []
        for d in dias:
            # Dias depois da referência ainda não fecharam: ficam "—" e fora da média
            v = soma.get((d, t), {"meta": 0.0, "real": 0.0}) if d <= data_ref else {"meta": 0.0, "real": 0.0}
            grade[t].append({"meta": v["meta"], "real": v["real"], "pct": _pct(v["meta"], v["real"])})
    grade["Total"] = [_total([grade[t][i] for t in TURNOS]) for i in range(len(dias))]

    anterior = data_ref - timedelta(days=1)
    cards = {}
    for t in TURNOS:
        hoje = grade[t][dias.index(data_ref)]
        ontem = soma.get((anterior, t), {"meta": 0.0, "real": 0.0})
        pct_ontem = _pct(ontem["meta"], ontem["real"])
        delta = hoje["pct"] - pct_ontem if hoje["pct"] is not None and pct_ontem is not None else None
        cards[t] = {**hoje, "delta": delta}

    return {"dias": dias, "grade": grade, "semana": {k: _total(v) for k, v in grade.items()}, "cards": cards}


# Escala contínua de cor do % de atingimento (vermelho -> verde), como no visual de leadtime.
ESCALA_COR = ((70, (192, 57, 43)), (99.99, (248, 205, 200)), (100, (168, 221, 181)), (130, (46, 140, 80)))


def _cor(pct):
    """(fundo, texto) da célula interpolando ESCALA_COR."""
    if pct is None:
        return "#F1F3F6", "#8A94A6"
    p = min(max(pct, ESCALA_COR[0][0]), ESCALA_COR[-1][0])
    for (p0, c0), (p1, c1) in zip(ESCALA_COR, ESCALA_COR[1:]):
        if p <= p1:
            f = (p - p0) / (p1 - p0)
            rgb = tuple(round(a + (b - a) * f) for a, b in zip(c0, c1))
            break
    claro = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 170
    return "#{:02X}{:02X}{:02X}".format(*rgb), "#1F2937" if claro else "#FFFFFF"


def _card_turno(turno, c):
    if c["pct"] is None:
        classe, status = "sem", "Sem dado"
    elif c["pct"] >= TARGET_PCT:
        classe, status = "ok", "Dentro do target"
    else:
        classe, status = "fora", "Fora do target"
    if c["delta"] is None:
        delta = '<div class="delta neutro">sem comparação com o dia anterior</div>'
    else:
        sobe = c["delta"] >= 0
        delta = (f'<div class="delta {"sobe" if sobe else "desce"}">{"▲" if sobe else "▼"} '
                 f'{fmt_pct(abs(c["delta"])).replace("%", " p.p.")} vs dia anterior</div>')
    return f"""
    <div class="kpi {classe}">
      <div class="kpi-topo"><span class="kpi-turno">{turno}</span><span class="badge {classe}">{status}</span></div>
      <div class="kpi-rotulo">Realizado</div>
      <div class="kpi-valor">{fmt_int(c['real']) if c['pct'] is not None else '—'}</div>
      <div class="kpi-detalhe">Meta <b>{fmt_int(c['meta'])}</b> · <b>{fmt_pct(c['pct'])}</b> da meta</div>
      {delta}
    </div>"""


def _celula(c, media=False):
    fundo, texto = _cor(c["pct"])
    if c["pct"] is None:
        return f'<td><div class="cel{" media" if media else ""}" style="background:{fundo};color:{texto}">—</div></td>'
    return (f'<td><div class="cel{" media" if media else ""}" style="background:{fundo};color:{texto}">'
            f'{fmt_int(c["real"])}<small>meta {fmt_int(c["meta"])} · {fmt_pct(c["pct"])}</small></div></td>')


def _status_semana(pct):
    if pct is None:
        return '<span class="badge sem">Sem dado</span>'
    if pct >= TARGET_PCT:
        return '<span class="badge ok">✓ Ótimo</span>'
    if pct >= 90:
        return '<span class="badge alerta">! Atenção</span>'
    return '<span class="badge fora">✗ Crítico</span>'


def gerar_html_semana(dados, semana):
    dias = semana["dias"]
    cab = "".join(f'<th><b>{d.strftime("%d/%m")}</b><span>{DIAS_PT[d.weekday()]}</span></th>' for d in dias)
    linhas = "".join(
        f"""
        <tr>
          <td class="rot">{t}</td>{"".join(_celula(c) for c in semana["grade"][t])}
          {_celula(semana["semana"][t], media=True)}
          <td class="status">{_status_semana(semana["semana"][t]["pct"])}</td>
        </tr>"""
        for t in TURNOS
    )
    cards = "".join(_card_turno(t, semana["cards"][t]) for t in TURNOS)
    periodo = f"{dias[0].strftime('%d/%m')} a {dias[-1].strftime('%d/%m')}"
    gradiente = ", ".join(_cor(p)[0] for p, _ in ESCALA_COR)

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8">
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: 'Segoe UI', 'Inter', Roboto, Arial, sans-serif; background: #FFFFFF; color: #1F2937; -webkit-font-smoothing: antialiased; }}
#card {{ width: 960px; background: #F4F6FA; }}

.header {{
  background: linear-gradient(120deg, #1F3864 0%, #2E5090 100%);
  border-bottom: 4px solid #EE4D2D;
  padding: 26px 28px; color: #FFFFFF;
  display: flex; justify-content: space-between; align-items: center;
}}
.header .marca {{ font-size: 12.5px; letter-spacing: 2px; font-weight: 600; color: #FFB08F; }}
.header h1 {{ font-size: 25px; font-weight: 800; margin-top: 2px; }}
.header .meta {{ text-align: right; font-size: 13px; color: #D6DEEE; line-height: 1.6; }}
.header .meta b {{ color: #FFFFFF; font-size: 16px; }}

.content {{ padding: 20px; display: flex; flex-direction: column; gap: 16px; }}
.kpis {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
.kpi {{ background: #FFFFFF; border-radius: 14px; padding: 18px 18px 16px; box-shadow: 0 1px 3px rgba(16,24,40,.08); border-top: 5px solid #CBD2DC; }}
.kpi.ok {{ border-top-color: #16A34A; }}
.kpi.fora {{ border-top-color: #DC2626; }}
.kpi-topo {{ display: flex; justify-content: space-between; align-items: center; }}
.kpi-turno {{ font-size: 15px; font-weight: 800; color: #1F2D3D; }}
.kpi-valor {{ font-size: 40px; font-weight: 800; margin: 0 0 4px; font-variant-numeric: tabular-nums; }}
.kpi.ok .kpi-valor {{ color: #16A34A; }}
.kpi.fora .kpi-valor {{ color: #DC2626; }}
.kpi.sem .kpi-valor {{ color: #8A94A6; }}
.delta {{ font-size: 13px; font-weight: 600; }}
.delta.sobe {{ color: #15803D; }}
.delta.desce {{ color: #B91C1C; }}
.delta.neutro {{ color: #8A94A6; font-weight: 500; }}

.secao {{ background: #FFFFFF; border-radius: 14px; box-shadow: 0 1px 3px rgba(16,24,40,.08); overflow: hidden; }}
.secao-topo {{ display: flex; justify-content: space-between; align-items: baseline; padding: 16px 18px; border-bottom: 1px solid #EEF0F3; }}
.secao-topo h2 {{ font-size: 15px; font-weight: 800; color: #1F2D3D; }}
.secao-topo span {{ font-size: 12.5px; color: #8A94A6; }}
table {{ width: 100%; border-collapse: separate; border-spacing: 4px; padding: 10px 10px 12px; }}
th {{ font-size: 12px; color: #5B6577; font-weight: 700; text-align: center; padding: 6px 0; vertical-align: middle; }}
th b, th span {{ display: block; }}
th span {{ font-weight: 500; color: #8A94A6; font-size: 11px; }}
td {{ text-align: center; }}
td.rot {{ font-weight: 800; color: #1F2D3D; font-size: 15px; background: #EEF1F7; border-radius: 8px; width: 52px; }}
.cel {{ border-radius: 8px; padding: 9px 2px; font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums; }}
.cel small {{ display: block; font-size: 10.5px; font-weight: 600; opacity: .85; margin-top: 2px; }}
.kpi-detalhe {{ font-size: 13px; color: #4B5563; margin-bottom: 4px; }}
.kpi-rotulo {{ font-size: 12px; font-weight: 700; color: #8A94A6; text-transform: uppercase; letter-spacing: .6px; margin-top: 8px; }}
.kpi-detalhe b {{ color: #1F2937; }}
.cel.media {{ box-shadow: inset 0 0 0 2px rgba(15,23,42,.22); }}
td.status {{ width: 120px; }}
.badge {{ display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 700; white-space: nowrap; }}
.badge.ok {{ background: #DCFCE7; color: #15803D; }}
.badge.alerta {{ background: #FEF3C7; color: #B45309; }}
.badge.fora {{ background: #FEE2E2; color: #B91C1C; }}
.badge.sem {{ background: #F1F3F6; color: #8A94A6; }}
.legenda {{ display: flex; justify-content: flex-end; align-items: center; gap: 8px; font-size: 12px; color: #8A94A6; }}
.legenda i {{ display: inline-block; width: 120px; height: 9px; border-radius: 99px; background: linear-gradient(90deg, {gradiente}); }}
</style></head>
<body>
<div id="card">
  <div class="header">
    <div>
      <div class="marca">SHOPEE · SOC-PE2</div>
      <h1>Capacidade Packing — Meta x Realizado</h1>
    </div>
    <div class="meta">Referência<br><b>{dados['data_ref'].strftime('%d/%m/%Y')}</b><br>Target ≥ {TARGET_PCT:.0f}%</div>
  </div>
  <div class="content">
    <div class="kpis">{cards}</div>
    <div class="secao">
      <div class="secao-topo"><h2>Semana {periodo}</h2><span>realizado por turno · meta e % de atingimento</span></div>
      <table>
        <thead><tr><th></th>{cab}<th>Total</th><th>Semana</th></tr></thead>
        <tbody>{linhas}
        </tbody>
      </table>
    </div>
    <div class="legenda">≤{ESCALA_COR[0][0]}%<i></i>{ESCALA_COR[-1][0]}%+</div>
  </div>
</div>
</body></html>"""


def renderizar_html_para_png(html):
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            page = browser.new_page(viewport={"width": 1040, "height": 600}, device_scale_factor=2)
            page.set_content(html, wait_until="load")
            return page.locator("#card").screenshot()
        finally:
            browser.close()


# ----------------------------------------------------------------------------
# Envio
# ----------------------------------------------------------------------------

def _post_webhook(payload):
    """Uma única tentativa: repetir um POST que pode já ter sido entregue duplica a mensagem no grupo."""
    response = requests.post(WEBHOOK_URL, json=payload, timeout=30)
    response.raise_for_status()
    try:
        code = response.json().get("code", 0)
    except ValueError:
        code = 0
    if code != 0:
        raise RuntimeError(f"SeaTalk recusou a mensagem: {response.text[:200]}")


def send_to_seatalk(message):
    _post_webhook({"tag": "text", "text": {"content": message}})
    print("✅ Mensagem enviada com sucesso para o Seatalk!")


def send_image_to_seatalk(image_bytes):
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    _post_webhook({"tag": "image", "image_base64": {"content": b64}})
    print("✅ Imagem enviada com sucesso para o Seatalk!")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass

    dry_run = os.environ.get("DRY_RUN") == "1"

    # Tudo é lido, validado e renderizado antes do primeiro envio:
    # se der erro em qualquer etapa, nada é mandado ao grupo.
    try:
        print("🔄 Buscando dados da planilha...")
        planilha = get_planilha()
        dados = montar_dados(get_filtro(planilha))
        semana = montar_semana(get_semana(planilha, dados["data_ref"]), dados["data_ref"])
        report = build_report(dados)
        imagem_semana = renderizar_html_para_png(gerar_html_semana(dados, semana))
    except Exception as e:
        print(f"❌ Erro ao gerar o report: {e}\nNenhuma mensagem enviada ao Seatalk.")
        raise

    print(report)
    print(f"\nImagem gerada ({len(imagem_semana)} bytes)")

    if dry_run:
        saida = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview_semana.png")
        with open(saida, "wb") as f:
            f.write(imagem_semana)
        print(f"🧪 DRY_RUN=1: nada enviado. Prévia salva em {saida}")
        return

    send_to_seatalk(report)
    send_image_to_seatalk(imagem_semana)


if __name__ == "__main__":
    main()
