"""Sorteia locais e mostra, lado a lado, o texto bruto dos sites e o que o mapa publicou.
Uso: python testes/comparar_sites.py [quantidade] [semente] [--local]   (--local usa site/dados/status.json)"""
import json, random, re, sys, time, urllib.request
from datetime import datetime
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
import coletar as c
nums = [int(x) for x in sys.argv[1:] if x.isdigit()]
n, sem = (nums + [8])[0], nums[1] if len(nums) > 1 else int(time.time()) % 100000
L = json.loads((R / "site/dados/locais.json").read_text("utf-8"))
if "--local" in sys.argv: S = json.loads((R / "site/dados/status.json").read_text("utf-8"))
else: S = json.load(urllib.request.urlopen(f"https://robertogiuliano.github.io/mapa-mpox-sp/dados/status.json?t={time.time()}"))
por = lambda cs, f=lambda x: True: {l["id"]: x for x in cs if f(x) and (l := c.achar_local(re.sub(r"^Tinha n[oa] ", "", x["nome"]), L))}
tva, obs = por(c.capturar_tva(False)), por(c.capturar_observa(False), lambda x: "São Paulo-SP" in x["texto"])
lido = c.tentar("cópia", lambda: c.capturar_copia(False)); dig = por(lido[0]) if lido else {}
print("mapa coletado em", S["coletado_em"], "| comparação em", datetime.now(c.FUSO).isoformat(timespec="minutes"), "| semente", sem)
random.seed(sem); certo = total = 0
def confere(rotulo, ok):
    global certo, total
    total += 1; certo += ok; print("   ", "OK  " if ok else "DIFERE", rotulo)
for l in random.sample(L, min(n, len(L))):
    s = S["unidades"].get(l["id"], {}); t = " | ".join(x for x in tva.get(l["id"], {}).get("texto", "AUSENTE").split("\n") if x.strip()); o = obs.get(l["id"], {}).get("texto", "AUSENTE")
    print(f"\n== {l['nome']}\n  TVA:     {t[:420]}\n  OBSERVA: {o[:75]}\n  MAPA:    {json.dumps(s, ensure_ascii=False)[:700]}")
    # verificações independentes do leitor: procuram as palavras no texto bruto
    pref = None if "No site da Prefeitura" not in t else "vacina disponível" in t
    if s.get("prefeitura", {}).get("via") == "Digo Gomes":
        a = dig.get(l["id"], {}).get("texto", "AUSENTE"); p = s["prefeitura"]
        confere("cópia com horário", ("Indisponível" not in a) == p["vacina"] and p.get("informado_em", "")[11:16] in a and p.get("fila", "") in a.lower())
        if pref is not None: confere("as duas cópias do painel concordam", pref == p["vacina"])
    elif "via" in s.get("prefeitura", {"via": 1}): confere("cópia do painel", s.get("prefeitura", {}).get("vacina") == pref)
    e = s.get("relato", {}).get("estado"); corpo = t.split("No site da Prefeitura")[0]
    tem, falta = bool(re.search(r"(?<!não )(?<!Não )\b[Tt]inha\b", corpo)), bool(re.search(r"[Nn]ão tinha|Acabou|Não aplicam", corpo))
    confere(f"relatos ({e})", {None: not tem and not falta, "tinha": tem, "antigo": tem, "nao": falta, "misto": tem and falta}[e])
    esperado = next((k for k, v in {"divergentes": "misto", "de falta": "nao", "de dose": "tinha", "de vacinação": "tinha", "agendamento": "agenda"}.items() if k in o[:60] and (x := v)), None)
    confere(f"Observa ({s.get('observa', {}).get('estado')})", s.get("observa", {}).get("estado") == {"divergentes": "misto", "de falta": "nao", "de dose": "tinha", "de vacinação": "tinha", "agendamento": "agenda", None: None}[esperado])
    d = json.dumps(s.get("relato", {}), ensure_ascii=False)
    for h in set(re.findall(r"\b(\d{1,2}h)\b", " ".join(s.get("relato", {}).get("linhas", [])))): confere(f"horário {h} existe na fonte", h in t)
print(f"\nRESULTADO: {certo} de {total} verificações iguais")
