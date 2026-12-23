import re,urllib.request
U="https://deolhonafila.prefeitura.sp.gov.br/"
ab=lambda u:urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read().decode()
h=ab(U);t=ab(U+re.search(r'assets/index-[^"]+\.js',h)[0])
def corta(a,b):
    x=t[a:b].replace("\n"," ")
    for i in range(0,len(x),700): print("|",x[i:i+700])
for m in re.finditer(r'\.get\(["\'`]/?(dados|distritos|postos|vacinas|regioes)[^)]*\)',t):
    print("=== ",m[0],m.start()); corta(m.start()-2500,m.start()+7000)
print("=== campos")
for w in ("imunizante","status_fila","situacao","disponivel","Disponível","Indisponível","Sem atualiza","FILA GRANDE","Fila grande","crs","coordenadoria"):
    ms=[m.start() for m in re.finditer(w,t)]
    print("##",w,len(ms))
    for s in ms[:4]: corta(s-250,s+350)
