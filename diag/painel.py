from playwright.sync_api import sync_playwright
import re
U="https://deolhonafila.prefeitura.sp.gov.br/"
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_page(locale="pt-BR",timezone_id="America/Sao_Paulo")
    js=[]
    def resp(r):
        t=r.request.resource_type
        if t in("image","font","stylesheet"): return
        print("RESP",r.status,t,r.request.method,r.url[:200],{k:v for k,v in r.headers.items() if k in("content-type","access-control-allow-origin","server","cf-ray","x-cache")})
        if t in("xhr","fetch"):
            try: print("   CORPO",r.text()[:1500])
            except Exception as e: print("   sem corpo",e)
            print("   ENVIO",(r.request.post_data or "")[:300])
        if t=="script": js.append(r)
    g.on("response",resp)
    g.on("requestfailed",lambda r:print("FALHA",r.resource_type,r.url[:200],r.failure))
    g.on("console",lambda m:print("CONSOLE",m.type,m.text[:400]))
    g.on("pageerror",lambda e:print("ERRO",str(e)[:400]))
    g.goto(U,wait_until="domcontentloaded",timeout=60000); g.wait_for_timeout(30000)
    print("TEXTO",g.locator("body").inner_text()[:600])
    for r in js:
        try: t=r.text()
        except Exception: continue
        if "deolhonafila" in r.url:
            for m in sorted(set(re.findall(r"""["'`](https?://[^"'`\s]{5,140}|/api/[^"'`\s]{1,100})["'`]""",t)))[:60]: print("URL no script",m)
    b.close()
