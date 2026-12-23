from playwright.sync_api import sync_playwright
import re,time,socket,subprocess
U="https://deolhonafila.prefeitura.sp.gov.br/"; H="deolhonafila-api.smsprefeiturasp.com.br"
print("DNS",socket.getaddrinfo(H,443)[0][4])
print("CURL",subprocess.run(["curl","-sS","-m","40","-o","/dev/null","-w","%{http_code} conn=%{time_connect} tls=%{time_appconnect} total=%{time_total}","https://"+H+"/api"],capture_output=True,text=True))
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_page(locale="pt-BR",timezone_id="America/Sao_Paulo"); t0=time.time(); js=[]
    g.on("request",lambda r:H in r.url and print("PEDE",round(time.time()-t0),r.method,r.url,{k:(v if k!="authorization" else "[presente]") for k,v in r.headers.items() if k not in("user-agent",)},(r.post_data or "")[:200]))
    g.on("response",lambda r:(js.append(r) if r.url.endswith(".js") else None, H in r.url and print("RESP",r.status,r.url,r.headers)))
    g.on("requestfailed",lambda r:print("FALHA",round(time.time()-t0),r.url[:200],r.failure))
    g.goto(U,wait_until="domcontentloaded",timeout=60000); g.wait_for_timeout(150000)
    t=js[0].text(); print("TAMANHO",len(t))
    for pat in (r"deolhonafila-api",r"\.(?:get|post)\([\"'`]/?[A-Za-z]",r"[Mm]pox|MPOX",r"interceptors\.request",r"\.decrypt\(|publicEncrypt|createDecipher"):
        ms=list(re.finditer(pat,t)); print("==",pat,len(ms))
        for m in ms[:14]: print("  ..",t[max(0,m.start()-160):m.end()+260].replace("\n"," "))
    b.close()
