#!/usr/bin/env python3
"""Lê o De Olho na Fila (prefeitura) e os relatos do Tem vacina aí? e do Observa Mpox, e atualiza site/dados/status.json.

  python coletar.py                 lê e grava
  python coletar.py --diagnostico   também salva as respostas brutas em diagnostico/
"""
import argparse, json, os, re, sys, unicodedata, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

URL = os.environ.get("PAINEL_URL") or "https://deolhonafila-api.smsprefeiturasp.com.br/api/dados"
URL_TVA = os.environ.get("TVA_URL", "https://temvacinaai.com.br/")
URL_OBSERVA = os.environ.get("OBSERVA_URL", "https://observampox.netlify.app/")
URL_COPIA = os.environ.get("COPIA_URL", "https://share.orca.dev/a/_CzOA4kmyM-a")  # página de Digo Gomes, link temporário
RAIZ = Path(__file__).resolve().parent
DADOS = RAIZ / "site" / "dados"
MPOX = re.compile(r"MPOX|MONKEYPOX|VARIOLA (SIMIA|DOS MACACOS)|JYNNEOS|MVA[- ]?BN")
FUSO = timezone(timedelta(hours=-3))


def norm(s):
    s = unicodedata.normalize("NFD", str(s))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).upper().split())


def achar_local(nome, locais):
    n = norm(nome) + " "
    for l in locais:
        if any(norm(o) in n for o in l.get("outros_nomes", [])):
            return l
    tipo = "SAE" if re.search(r"\bSAE\b", n) else "CRIE" if re.search(r"\b(CRIE|HOSPITAL|INSTITUTO|UNIFESP)\b", n) else "CRT" if re.search(r"\bCRT\b", n) else None
    if not tipo:
        return None
    for l in locais:
        if l["id"].startswith(tipo.lower()) and any(norm(c) in n for c in l["chaves"]):
            return l
    return None


def ler_hora(t):
    """Converte o horário do painel (ISO ou dd/mm/aaaa hh:mm) para ISO com fuso de São Paulo."""
    t = str(t or "").strip()
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y às %H:%M"):
        try:
            return datetime.strptime(t[:19].strip(), f).replace(tzinfo=FUSO).isoformat(timespec="seconds")
        except ValueError:
            pass
    return None


def interpretar_painel(dados, locais, agora):
    """Lê /api/dados. Em `vacinas`: 0 = indisponível, 1 = disponível, 2 = não ofertada na unidade."""
    unidades, extras = {}, []
    for u in dados:
        v = u.get("vacinas") or "{}"
        v = json.loads(v) if isinstance(v, str) else v
        itens = v.values() if isinstance(v, dict) else v
        disp = [x.get("disponibilidade") for x in itens if MPOX.search(norm(x.get("vacina", "")))]
        disp = [d for d in disp if d in (0, 1)]
        if not disp:
            continue
        st = {"vacina": 1 in disp, "lido_em": agora}
        if ler_hora(u.get("last_info")):
            st["informado_em"] = ler_hora(u["last_info"])
        fila = str(u.get("indice_fila") or "")
        if fila:
            st["fila"] = re.sub(r"^fila\s+", "", fila.lower())
        local = achar_local(u["unidade"], locais)
        if local:
            unidades[local["id"]] = st
        elif st["vacina"]:
            extras.append({"id": "extra-" + re.sub(r"[^a-z0-9]+", "-", norm(u["unidade"]).lower()), "nome": u["unidade"],
                           "endereco": u.get("endereco") or u["unidade"], "bairro": (u.get("distrito") or "").title(),
                           "regiao": (u.get("coordenadoria") or "").title(), "status": {"prefeitura": st}})
    return unidades, extras


def capturar_painel():
    """A API responde a acessos feitos do Brasil. Fora do país a conexão expira."""
    req = urllib.request.Request(URL, headers={"Accept": "application/json", "User-Agent": "mapa-mpox-sp (github.com/robertogiuliano/mapa-mpox-sp)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def interpretar_copia(cartoes, consulta, locais, agora):
    """Lê a página "Mpox · 1ª dose", de Digo Gomes, que repete o painel com a fila e a hora informada por cada posto."""
    m = re.search(r"(\d\d)/(\d\d)/(\d{4})\s+(\d\d):(\d\d)", consulta or "")
    if not m:
        return {}
    d, mes, a, h, mi = map(int, m.groups())
    em = datetime(a, mes, d, h, mi, tzinfo=FUSO)
    if not timedelta(minutes=-10) <= datetime.fromisoformat(agora) - em <= timedelta(minutes=90):
        return {}  # página parada: a cópia do Tem vacina aí? assume
    saida = {}
    for c in cartoes:
        local, t = achar_local(c["nome"], locais), " ".join(c["texto"].split())
        estado = re.search(r"\b(Disponível|Indisponível)\b", t)
        if not (local and estado):
            continue
        st = {"vacina": estado[1] == "Disponível", "lido_em": em.isoformat(timespec="seconds"), "via": "Digo Gomes"}
        hora = re.search(r"Atualização do posto · (?:(\d\d)/(\d\d)(?:/\d{4})?\D{0,6})?(\d\d):(\d\d)(?!\d)", t)
        if hora:
            inf = em.replace(hour=int(hora[3]), minute=int(hora[4]))
            if hora[1]:
                inf = inf.replace(day=int(hora[1]), month=int(hora[2]))
            if inf <= em + timedelta(minutes=5):  # hora adiante da consulta seria de outro dia: fica sem horário
                st["informado_em"] = inf.isoformat(timespec="seconds")
        fila = re.search(r"\b(?:Fila (pequena|média|grande)|(Sem fila))", t)
        if fila:
            st["fila"] = (fila[1] or fila[2]).lower()
        saida[local["id"]] = st
    return saida


def capturar_copia(diagnostico):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        pag = nav.new_page(locale="pt-BR", timezone_id="America/Sao_Paulo")
        try:
            pag.goto(URL_COPIA, wait_until="domcontentloaded", timeout=60000)
            q = pag.frame_locator("iframe").first
            q.locator("article").first.wait_for(timeout=30000)
            return (q.locator("article").evaluate_all("ls => ls.map(l => ({nome: l.querySelector('strong').innerText.trim(), texto: l.innerText}))"),
                    q.locator("main").inner_text())
        finally:
            if diagnostico:
                pasta = RAIZ / "diagnostico"
                pasta.mkdir(exist_ok=True)
                (pasta / "copia.html").write_text("\n".join(f.content() for f in pag.frames), "utf-8")
            nav.close()


HORAS = {"meio-dia": 12, "meia-noite": 0, "manhã": 9, "tarde": 15, "noite": 20}


def sinal(texto, dia, tem=None, dia_padrao=None):
    """Transforma 'PrEP: não tinha, hoje 9h' em {tem, em}. `preciso` indica que havia hora, e não só o período."""
    if tem is None:
        if not re.search(r"tinha|acabou", texto, re.I):
            return None
        tem = not re.search(r"não tinha|acabou", texto, re.I)
    data = dia if re.search(r"\bhoje\b", texto) else dia - timedelta(days=1) if re.search(r"\bontem\b", texto) else dia_padrao
    horas = re.findall(r"\b(\d{1,2})h", texto)
    periodo = re.search("|".join(HORAS), texto)
    if data is None or not (horas or periodo):
        return None
    preciso = bool(horas) or periodo[0].startswith("mei")
    em = data.replace(hour=int(horas[-1]) % 24 if horas else HORAS[periodo[0]], minute=0, second=0)
    return {"tem": tem, "em": min(em, dia).isoformat(timespec="seconds"), "preciso": preciso}


GRUPOS = ("HIV", "PrEP", "Contato", "Não disseram para quem")


def interpretar_tva(cartoes, locais, agora):
    """Lê os cartões do Tem vacina aí?. Cada cartão: {nome, texto, tel}."""
    dia = datetime.fromisoformat(agora)
    hoje, ontem = dia.strftime("%d/%m"), (dia - timedelta(days=1)).strftime("%d/%m")

    def datar(t):
        t = re.sub(r"\bhoje\b", hoje, t, flags=re.I)
        return re.sub(r"\bontem\b", ontem, t, flags=re.I)

    saida = {}
    for c in cartoes:
        nome = re.sub(r"^Tinha n[oa] ", "", c["nome"].strip())
        local = achar_local(nome, locais)
        if not local:
            continue
        partes = [x.strip() for x in re.split(r"[\n·]", c["texto"]) if x.strip()]
        estado, titulo = None, None
        if c["nome"].startswith("Tinha "):
            estado = "tinha"
        for x in partes:
            if x == "Tinha":
                estado = "tinha"
            elif x == "Relatos não batem":
                estado = "misto"
            elif x == "Muda por grupo":
                estado, titulo = "tinha", x
            elif re.match(r"Tinha ontem", x):
                estado, titulo = "antigo", datar(x)
            elif re.match(r"(Não tinha|Acabou) (hoje|ontem)|Não aplicam", x):
                estado, titulo = "nao", datar(x)
        reg, linhas = {}, []
        for x in partes:
            if (x.startswith(GRUPOS) or re.match(r"(Não tinha|Tinha), (hoje|ontem)", x)) and datar(x) not in linhas:
                linhas.append(datar(x))
        if not estado:  # rótulo novo no site: deduz a situação pelas linhas
            sinais = {not re.search(r"não tinha", x, re.I) for x in linhas if re.search(r"tinha", x, re.I)}
            estado = "misto" if len(sinais) == 2 else {True: "tinha", False: "nao"}[sinais.pop()] if sinais else None
        if estado:
            notas = [datar(x) for x in partes if re.match(r"Contaram de |Relato\. Disseram", x)]
            ontem_ = dia - timedelta(days=1)
            brutas = [x for x in partes if x.startswith(GRUPOS) or re.match(r"(Não tinha|Tinha|Acabou),? (hoje|ontem)", x)]
            sinais = [sinal(x, dia, True if estado in ("tinha", "antigo") and "tinha" not in x.lower() else None,
                            ontem_ if estado == "antigo" else dia if estado == "tinha" else None) for x in brutas]
            sinais = [x for x in sinais if x]
            precisos = [x for x in sinais if x["preciso"]] or sinais
            sinais = [{"tem": x["tem"], "em": x["em"]} for x in precisos]
            reg["relato"] = {"estado": estado, "lido_em": agora, "sinais": [x for k, x in enumerate(sinais) if x not in sinais[:k]]}
            if titulo:
                reg["relato"]["titulo"] = titulo
            if linhas:
                reg["relato"]["linhas"] = linhas
            if notas:
                reg["relato"]["notas"] = notas
        m = re.search(r"No site da Prefeitura(, sem atualização[^:]*)?: vacina (in)?disponível", " ".join(partes))
        if m:
            reg["prefeitura"] = {"vacina": not m.group(2), "lido_em": agora, "via": "Tem vacina aí?"}
            if m.group(1):
                reg["prefeitura"]["atrasada"] = True
        saida[local["id"]] = reg
    return saida


def capturar_tva(diagnostico):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        pag = nav.new_page(locale="pt-BR", timezone_id="America/Sao_Paulo")
        pag.set_default_timeout(20000)
        try:
            pag.goto(URL_TVA, wait_until="domcontentloaded", timeout=60000)
            pag.get_by_role("button", name="Cidade, bairro ou posto").click()
            pag.get_by_role("combobox", name="Onde você está?").press_sequentially("São Paulo", delay=60)
            pag.get_by_role("option", name=re.compile(r"^São Paulo\s*SP$")).click()
            pag.get_by_role("heading", name="Vacina de mpox em São Paulo").wait_for()
            pag.locator("main li h3").first.wait_for()
            for nome in (r"^Mais \d+ lugar", r"^Contaram que não tinha em \d+"):
                b = pag.get_by_role("button", name=re.compile(nome))
                if b.count():
                    b.first.click()
                    pag.wait_for_timeout(500)
            return pag.locator("main li").filter(has=pag.locator("h3")).evaluate_all(
                """ls => ls.map(l => ({nome: l.querySelector('h3 button, h3').innerText.trim(), texto: l.innerText,
                   tel: (l.querySelector('a[href^="tel:"]') || {}).href || ''}))""")
        finally:
            if diagnostico:
                pasta = RAIZ / "diagnostico"
                pasta.mkdir(exist_ok=True)
                (pasta / "temvacinaai.html").write_text(pag.content(), "utf-8")
            nav.close()


OBSERVA = re.compile(r"(Tem relato de dose|Relato de vacinação|Relatos divergentes|Relato de falta|Relato de lista ou agendamento)"
                     r".*?(?:há (\d+) (min|h|dia)|agora)", re.S)
OBSERVA_ESTADO = {"Tem relato de dose": "tinha", "Relato de vacinação": "tinha", "Relatos divergentes": "misto",
                  "Relato de falta": "nao", "Relato de lista ou agendamento": "agenda"}


def interpretar_observa(cartoes, locais, agora):
    """Usa só a situação e a idade do relato. Depoimentos escritos por pessoas ficam no site original."""
    saida = {}
    for c in cartoes:
        m = OBSERVA.search(c["texto"])
        local = achar_local(c["nome"], locais) if "São Paulo-SP" in c["texto"] else None
        if not (m and local):
            continue
        idade = timedelta(minutes=int(m[2] or 0) * {"min": 1, "h": 60, "dia": 1440, None: 0}[m[3]])
        saida[local["id"]] = {"estado": OBSERVA_ESTADO[m[1]],
                              "lido_em": (datetime.fromisoformat(agora) - idade).isoformat(timespec="seconds")}
    return saida


def capturar_observa(diagnostico):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        pag = nav.new_page(locale="pt-BR", timezone_id="America/Sao_Paulo")
        pag.set_default_timeout(30000)
        try:
            pag.goto(URL_OBSERVA, wait_until="domcontentloaded", timeout=60000)
            pag.get_by_text(re.compile(r"Relatos atualizados às")).first.wait_for(state="attached")
            return pag.locator("main article:has(h3)").evaluate_all(
                "ls => ls.map(l => ({nome: l.querySelector('h3').textContent.trim(), texto: l.textContent}))")
        finally:
            if diagnostico:
                pasta = RAIZ / "diagnostico"
                pasta.mkdir(exist_ok=True)
                (pasta / "observampox.html").write_text(pag.content(), "utf-8")
            nav.close()


def tentar(nome, f):
    try:
        return f()
    except Exception as e:
        print(f"{nome}: leitura falhou ({type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''})", file=sys.stderr)
        return None


def juntar(anterior, leituras, extras, agora, direto=False):
    """leituras: {fonte: {id: dados} ou None}. Fonte que falhou mantém a leitura anterior, com a hora original."""
    unidades, fontes = {}, {}
    for fonte, lido in leituras.items():
        if lido:
            fontes[fonte] = {"ok": True, "lido_em": agora, "locais": len(lido)}
        else:
            lido = {i: u[fonte] for i, u in anterior.get("unidades", {}).items() if fonte in u}
            fontes[fonte] = {**anterior.get("fontes", {}).get(fonte, {}), "ok": False}
        for i, dados in lido.items():
            unidades.setdefault(i, {})[fonte] = dados
    if direto:
        fontes["prefeitura"]["direto"] = True
    return {"coletado_em": agora, "fontes": fontes, "unidades": unidades, "extras": extras}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diagnostico", action="store_true")
    ap.add_argument("--sem-painel", action="store_true", help="pula a leitura direta da prefeitura (uso fora do Brasil)")
    args = ap.parse_args()
    locais = json.loads((DADOS / "locais.json").read_text("utf-8"))
    anterior = json.loads((DADOS / "status.json").read_text("utf-8"))
    agora = datetime.now(FUSO).isoformat(timespec="seconds")
    painel, extras = None, []
    if not args.sem_painel:
        bruto = tentar("De Olho na Fila", capturar_painel)
        if bruto:
            painel, extras = interpretar_painel(bruto, locais, agora)
    tva = interpretar_tva(tentar("Tem vacina aí?", lambda: capturar_tva(args.diagnostico)) or [], locais, agora)
    observa = interpretar_observa(tentar("Observa Mpox", lambda: capturar_observa(args.diagnostico)) or [], locais, agora)
    copia = {i: u["prefeitura"] for i, u in tva.items() if "prefeitura" in u}
    if not painel:  # a cópia com horário e fila tem preferência, local a local
        lido = tentar("Cópia de Digo Gomes", lambda: capturar_copia(args.diagnostico))
        com_hora = interpretar_copia(*lido, locais, agora) if lido else {}
        print(f"cópia com horário: {len(com_hora)} locais")
        copia.update(com_hora)
    leituras = {"prefeitura": painel or copia, "relato": {i: u["relato"] for i, u in tva.items() if "relato" in u}, "observa": observa}
    for fonte, lido in leituras.items():
        print(f"{fonte}: {len(lido)} locais" + (" (por cópia)" if fonte == "prefeitura" and not painel and lido else ""))
    if not any(leituras.values()):
        print("Leitura vazia: status.json foi preservado.", file=sys.stderr)
        return 1
    novo = juntar(anterior, leituras, extras, agora, direto=bool(painel))
    if os.environ.get("PAINEL_URL"):  # a página usa o mesmo servidor como segunda opção
        novo["painel_url"] = URL
    tmp = DADOS / "status.json.tmp"
    tmp.write_text(json.dumps(novo, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(DADOS / "status.json")
    return 0 if all(leituras.values()) else 2  # 2: publicou, com uma fonte em falta


if __name__ == "__main__":
    sys.exit(main())
