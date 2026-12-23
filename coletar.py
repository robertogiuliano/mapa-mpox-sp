#!/usr/bin/env python3
"""Lê o De Olho na Fila (prefeitura) e os relatos do Tem vacina aí? e do Observa Mpox, e atualiza site/dados/status.json.

  python coletar.py                 lê e grava
  python coletar.py --diagnostico   também salva as respostas brutas em diagnostico/
"""
import argparse, json, os, re, sys, unicodedata
from datetime import datetime, timezone, timedelta
from pathlib import Path

URL = os.environ.get("PAINEL_URL", "https://deolhonafila.prefeitura.sp.gov.br/")
URL_TVA = os.environ.get("TVA_URL", "https://temvacinaai.com.br/")
URL_OBSERVA = os.environ.get("OBSERVA_URL", "https://observampox.netlify.app/")
RAIZ = Path(__file__).resolve().parent
DADOS = RAIZ / "site" / "dados"
MPOX = re.compile(r"MPOX|MONKEYPOX|VARIOLA (SIMIA|DOS MACACOS)|JYNNEOS|MVA[- ]?BN")
CAMPO_DISP = re.compile(r"DISPON|ESTOQUE|SITUACAO|STATUS|QUANT|QTD|SALDO|POSSUI|TEM_")
CAMPO_NOME = re.compile(r"EQUIPAMENTO|UNIDADE|NOME|ESTABELEC|POSTO")


def norm(s):
    s = unicodedata.normalize("NFD", str(s))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).upper().split())


def sim_nao(v):
    """Converte o valor do painel em True, False ou None (sentido desconhecido)."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v > 0
    t = norm(v)
    if re.fullmatch(r"\d+", t):
        return int(t) > 0
    if re.search(r"INDISPON|\bNAO\b|\bSEM\b|ESGOTAD|\bFALTA|AGUARDANDO", t) or t in ("N", "FALSE"):
        return False
    if re.search(r"DISPON|\bSIM\b|\bCOM\b|EM ESTOQUE", t) or t in ("S", "TRUE"):
        return True
    return None


def mpox_em(no, chave_pai=""):
    """Procura a vacina mpox dentro do registro. Devolve (encontrou, disponível)."""
    if isinstance(no, dict):
        for k, v in no.items():
            if MPOX.search(norm(k)) and not isinstance(v, (dict, list)):
                return True, sim_nao(v)
        if any(isinstance(v, str) and MPOX.search(norm(v)) for v in no.values()):
            for k, v in no.items():
                if CAMPO_DISP.search(norm(k)) and not re.search("FILA", norm(k)) and not isinstance(v, (dict, list)):
                    r = sim_nao(v)
                    if r is not None:
                        return True, r
            return True, None
        filhos = no.items()
    elif isinstance(no, list):
        if any(isinstance(v, str) and MPOX.search(norm(v)) for v in no):
            p = norm(chave_pai)
            return True, (False if "INDISPON" in p else True if "DISPON" in p else None)
        filhos = ((chave_pai, v) for v in no)
    else:
        return False, None
    achou = False
    for k, v in filhos:
        a, d = mpox_em(v, k)
        if a and d is not None:
            return True, d
        achou = achou or a
    return achou, None


def nome_de(reg):
    for k, v in reg.items():
        if isinstance(v, str) and CAMPO_NOME.search(norm(k)) and re.search(r"\b(UBS|AMA|SAE|CRIE|CRT|HOSPITAL|INSTITUTO|CTA|POSTO)\b", norm(v)):
            return v.strip()
    return None


def registros(no):
    """Percorre o JSON e devolve cada objeto que representa uma unidade."""
    if isinstance(no, dict):
        if nome_de(no):
            yield no
            return
        no = list(no.values())
    if isinstance(no, list):
        for v in no:
            yield from registros(v)


def achar_local(nome, locais):
    n = norm(nome) + " "
    tipo = "SAE" if re.search(r"\bSAE\b", n) else "CRIE" if re.search(r"\b(CRIE|HOSPITAL|INSTITUTO|UNIFESP)\b", n) else "CRT" if re.search(r"\bCRT\b", n) else None
    if not tipo:
        return None
    for l in locais:
        if l["id"].startswith(tipo.lower()) and any(norm(c) in n for c in l["chaves"]):
            return l
    return None


def campo(reg, padrao):
    for k, v in reg.items():
        if re.search(padrao, norm(k)) and isinstance(v, (str, int, float)) and str(v).strip():
            return v
    return None


def interpretar(respostas, locais, agora):
    unidades, extras, vistos = {}, {}, 0
    for corpo in respostas:
        for reg in registros(corpo):
            vistos += 1
            achou, disp = mpox_em(reg)
            if not achou or disp is None:
                continue
            nome = nome_de(reg)
            st = {"vacina": disp, "lido_em": agora}
            fila = campo(reg, r"FILA")
            if isinstance(fila, str) and not re.fullmatch(r"\d+", fila):
                st["fila"] = re.sub(r"^fila\s+", "", fila.strip().lower())
            local = achar_local(nome, locais)
            if local:
                unidades[local["id"]] = st
            elif disp:
                extras[norm(nome)] = {
                    "id": "extra-" + re.sub(r"[^a-z0-9]+", "-", norm(nome).lower()),
                    "nome": nome, "endereco": str(campo(reg, r"ENDERECO|LOGRADOURO") or nome),
                    "regiao": str(campo(reg, r"CRS|REGIAO|COORDENADORIA") or "").title(), "status": {"prefeitura": st}}
    return unidades, list(extras.values()), vistos


def capturar(diagnostico):
    from playwright.sync_api import sync_playwright
    respostas, brutas = [], []
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        pag = nav.new_page(locale="pt-BR", timezone_id="America/Sao_Paulo")

        def ao_responder(r):
            if "json" not in r.headers.get("content-type", "") and r.request.resource_type not in ("xhr", "fetch"):
                return
            try:
                corpo = r.json()
            except Exception:
                brutas.append({"url": r.url, "status": r.status, "corpo": None})
                return
            respostas.append(corpo)
            brutas.append({"url": r.url, "metodo": r.request.method, "status": r.status, "corpo": corpo})

        pag.on("response", ao_responder)
        pag.goto(URL, wait_until="domcontentloaded", timeout=60000)
        pag.wait_for_timeout(12000)
        if diagnostico:
            pasta = RAIZ / "diagnostico"
            pasta.mkdir(exist_ok=True)
            (pasta / "respostas.json").write_text(json.dumps(brutas, ensure_ascii=False, indent=1), "utf-8")
            (pasta / "pagina.html").write_text(pag.content(), "utf-8")
            pag.screenshot(path=pasta / "tela.png", full_page=True)
        nav.close()
    return respostas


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
            reg["relato"] = {"estado": estado, "lido_em": agora}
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
        print(f"{nome}: leitura falhou ({type(e).__name__}: {str(e).splitlines()[0]})", file=sys.stderr)
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diagnostico", action="store_true")
    args = ap.parse_args()
    locais = json.loads((DADOS / "locais.json").read_text("utf-8"))
    agora = datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="seconds")
    diretas, extras, vistos = interpretar(tentar("De Olho na Fila", lambda: capturar(args.diagnostico)), locais, agora)
    unidades = interpretar_tva(tentar("Tem vacina aí?", lambda: capturar_tva(args.diagnostico)), locais, agora)
    print(f"De Olho na Fila: {vistos} unidades lidas, {len(diretas)} de mpox reconhecidas, {len(extras)} extras")
    print(f"Tem vacina aí?: {len(unidades)} locais reconhecidos, {sum('relato' in u for u in unidades.values())} com relato, "
          f"{sum('prefeitura' in u for u in unidades.values())} com cópia do painel municipal")
    observa = interpretar_observa(tentar("Observa Mpox", lambda: capturar_observa(args.diagnostico)), locais, agora)
    print(f"Observa Mpox: {len(observa)} locais reconhecidos")
    for i, st in observa.items():
        unidades.setdefault(i, {})["observa"] = st
    for i, st in diretas.items():  # a leitura direta do painel substitui a cópia
        unidades.setdefault(i, {})["prefeitura"] = st
    if not any(unidades.values()) and not extras:
        print("Leitura vazia: status.json foi preservado. Rode com --diagnostico e examine a pasta diagnostico/.", file=sys.stderr)
        return 1
    novo = {"coletado_em": agora, "unidades": unidades, "extras": extras}
    tmp = DADOS / "status.json.tmp"
    tmp.write_text(json.dumps(novo, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(DADOS / "status.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
