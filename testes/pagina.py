"""Testa a página no navegador: python testes/pagina.py [caminho do axe.min.js]"""
import functools, http.server, json, random, sys, threading, time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
R = Path(__file__).resolve().parents[1]
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Q, directory=str(R / "site")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://localhost:{srv.server_port}/"
AGORA = "2026-12-23T10:40:00-03:00"
def painel():
    v = lambda d: json.dumps({"1": {"vacina": "MPOX", "disponibilidade": d, "ordem": 1}})
    u = lambda n, d, l="23/12/2026 10:35": {"unidade": n, "vacinas": v(d), "last_info": l, "indice_fila": "FILA PEQUENA", "endereco": "R. X, 1", "distrito": "SÉ", "coordenadoria": "CENTRO", "tipo_posto": "POSTO FIXO"}
    return [u("SAE IST/AIDS PENHA", 1), u("SAE IST/AIDS LAPA", 0), u("UBS <img src=x onerror=alert(1)>", 1)]
def nova(b, modo, **k):
    c = b.new_context(**{"viewport": {"width": 1280, "height": 900}, **k}); g = c.new_page(); g.clock.install(time=AGORA); erros = []
    def rota(r):
        u = r.request.url
        if modo == "servidor" and "status.json" in u: d = json.loads((R / "site/dados/status.json").read_text("utf-8")); d["painel_url"] = "https://x.vercel.app/api/painel"; r.fulfill(json=d)
        elif modo == "servidor" and "x.vercel.app" in u: r.fulfill(json=painel(), headers={"access-control-allow-origin": "*"})
        elif u.startswith(URL): r.continue_()
        elif "/api/dados" in u and modo == "ok": r.fulfill(json=painel(), headers={"access-control-allow-origin": "*"})
        else: r.abort()
    g.route("**/*", rota); g.on("pageerror", lambda e: erros.append(str(e))); g.goto(URL); g.wait_for_selector("#lista .u h3")
    expect(g.locator("#atualizar")).to_have_text("Atualizar agora"); return g, erros
with sync_playwright() as p:
    b = p.chromium.launch()
    g, e = nova(b, "ok")
    assert "direto da prefeitura" in g.inner_text("#aviso"); assert "10:35" in g.inner_text("#u-sae-penha"); assert "Há indicação" in g.inner_text("#u-sae-penha")
    assert g.locator(".u h3", has_text="UBS <img").count() == 1 and g.locator("#lista img").count() == 0
    g.click("#atualizar"); assert "Tente de novo em" in g.inner_text("#resultado")
    g.clock.fast_forward(61000); g.click("#atualizar"); expect(g.locator("#resultado")).to_contain_text("consultado agora")
    assert not e, e; g.screenshot(path="/tmp/ok.png"); print("painel direto: ok")
    g, e = nova(b, "bloqueado"); g.clock.fast_forward(61000); g.click("#atualizar"); expect(g.locator("#resultado")).to_contain_text("usando a cópia")
    assert "pela cópia de" in g.inner_text("#u-sae-lapa") and not e, e; print("painel bloqueado: usa a cópia"); print("chips:", g.inner_text("#chips").split("\n"))
    g, e = nova(b, "servidor"); assert "direto da prefeitura" in g.inner_text("#aviso") and "10:35" in g.inner_text("#u-sae-penha") and not e, e; print("servidor em São Paulo como segunda opção: ok")
    assert "Relatos" in g.inner_text("#u-crie-emilio-ribas .st") and "fora do painel" in g.inner_text("#u-crie-emilio-ribas")
    if len(sys.argv) > 1:
        for esquema in ("light", "dark"):
            for larg in (1280, 360):
                g, e = nova(b, "ok", color_scheme=esquema, viewport={"width": larg, "height": 800}, bypass_csp=True); g.add_script_tag(path=sys.argv[1])
                r = g.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa','wcag22aa','best-practice']})")
                print("axe", esquema, larg, "violações:", [(v["id"], len(v["nodes"]), v["nodes"][0]["html"][:110]) for v in r["violations"]], "largura", g.evaluate("document.documentElement.scrollWidth"))
                g.screenshot(path=f"/tmp/{esquema}{larg}.png")
    sem = int(time.time()) % 100000; random.seed(sem); g, e = nova(b, "ok")
    for i in range(250):
        a = random.random()
        if a < .5:
            s = random.choice(["#distrito", "#regiao", "#fonte"]); g.select_option(s, index=random.randrange(g.locator(s + " option").count()))
        elif a < .8: g.locator("#chips button").nth(random.randrange(5)).click()
        elif g.locator("[data-v]").count(): g.locator("[data-v]").nth(random.randrange(g.locator("[data-v]").count())).click()
        n = [int(x.split()[-1]) for x in g.locator("#chips button").all_inner_texts()]
        assert n[0] == sum(n[1:]), n
        k = g.locator("#lista .u h3").count(); assert g.inner_text("#conta").startswith(f"{k} loca")
    assert not e, e; print("250 interações aleatórias, semente", sem, ": ok"); b.close()
