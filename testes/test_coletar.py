"""Testes do coletor. Os cartões vêm das páginas reais de 23/12/2026."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))
LOCAIS = json.loads((R / "site/dados/locais.json").read_text("utf-8"))

def test_todos_os_nomes_oficiais():
    from coletar import achar_local
    nomes = {"SAE IST AIDS VILA PRUDENTE - SHIRLEI MARIOTTI GOMES COELHO":"sae-vila-prudente","SAE IST/AIDS - FIDELIS RIBEIRO":"sae-fidelis-ribeiro","SAE IST/AIDS - SÃO MATEUS":"sae-sao-mateus","SAE IST/AIDS BUTANTÃ":"sae-butanta","SAE IST/AIDS CIDADE DUTRA":"sae-cidade-dutra","SAE IST/AIDS CIDADE LIDER II":"sae-cidade-lider","SAE IST/AIDS HERBERT DE SOUZA - BETINHO":"sae-betinho","SAE IST/AIDS IPIRANGA - DR. JOSÉ FRANCISCO DE ARAÚJO":"sae-ipiranga","SAE IST/AIDS JABAQUARA":"sae-jabaquara","SAE IST/AIDS JARDIM MITSUTANI":"sae-jardim-mitsutani","SAE IST/AIDS LAPA - PAULO CÉSAR BONFIM":"sae-lapa","SAE IST/AIDS M BOI MIRIM":"sae-mboi-mirim","SAE IST/AIDS NOSSA SENHORA DO O":"sae-nossa-senhora-do-o","SAE IST/AIDS PENHA":"sae-penha","SAE IST/AIDS SANTANA - MARCOS LUTEMBERG":"sae-santana"}
    for n, i in nomes.items():
        assert achar_local(n, LOCAIS)["id"] == i, n

def test_cartoes_reais_do_tem_vacina_ai():
    from coletar import interpretar_tva
    c = json.loads((R / "testes/cartoes_2026-12-23.json").read_text("utf-8"))
    u = interpretar_tva(c, LOCAIS, "2026-12-23T10:13:00-03:00")
    assert len(u) == 21 and set(u) == {l["id"] for l in LOCAIS}
    assert u["sae-cidade-dutra"]["relato"]["estado"] == "tinha" and u["sae-cidade-dutra"]["prefeitura"]["vacina"] is True
    assert u["sae-santo-amaro"]["relato"]["estado"] == "misto" and u["sae-santo-amaro"]["prefeitura"]["vacina"] is False
    assert u["crie-unifesp"]["relato"]["estado"] == "nao" and u["crt-dst-aids"] == {}
    assert "hoje" not in json.dumps(u) and "ontem" not in json.dumps(u)

def test_cartoes_reais_do_observa_mpox():
    from coletar import interpretar_observa
    c = json.loads((R / "testes/observa_2026-12-23.json").read_text("utf-8"))
    u = interpretar_observa(c, LOCAIS, "2026-12-23T10:31:00-03:00")
    assert len(u) == 21
    assert u["sae-jabaquara"] == {"estado": "nao", "lido_em": "2026-12-23T10:18:00-03:00"}
    assert u["sae-cidade-dutra"]["estado"] == "tinha" and u["crie-unifesp"]["lido_em"].startswith("2026-12-21")

def test_rotulos_novos_do_tem_vacina_ai():
    from coletar import interpretar_tva
    ler = lambda nome, texto: interpretar_tva([{"nome": nome, "texto": texto, "tel": ""}], LOCAIS, "2026-12-23T10:37:00-03:00")
    b = ler("SAE Butantã", "SAE Butantã\nHIV: tinha, hoje de manhã\nNão disseram para quem: não tinha, ontem 17h\nMuda por grupo")["sae-butanta"]["relato"]
    assert b["estado"] == "tinha" and b["titulo"] == "Muda por grupo" and len(b["linhas"]) == 2
    d = ler("SAE Cidade Dutra", "SAE Cidade Dutra\nNão tinha, hoje 9h\nNão tinha, hoje 9h\nTinha, hoje 9h\nRelatos não batem")["sae-cidade-dutra"]["relato"]
    assert d["linhas"] == ["Não tinha, 23/12 9h", "Tinha, 23/12 9h"]
    assert ler("SAE Penha", "SAE Penha\nRótulo inédito\nPrEP: não tinha, hoje 9h")["sae-penha"]["relato"]["estado"] == "nao"

def test_painel_no_formato_da_api():
    from coletar import interpretar_painel
    v = lambda d: json.dumps({"1": {"vacina": "DENGUE", "disponibilidade": 1, "ordem": 1}, "2": {"vacina": "MPOX", "disponibilidade": d, "ordem": 2}})
    r = lambda n, d, **k: {"unidade": n, "vacinas": v(d), "indice_fila": "FILA GRANDE", "last_info": "23/12/2026 10:20", "endereco": "R. X, 1", **k}
    u, e = interpretar_painel([r("SAE IST/AIDS PENHA", 1), r("SAE IST/AIDS LAPA", 0), r("SAE IST/AIDS BUTANTÃ", 2), r("UBS X", 1), r("UBS Y", 0),
                               {"unidade": "UBS Z", "vacinas": None}], LOCAIS, "t")
    assert u["sae-penha"] == {"vacina": True, "lido_em": "t", "informado_em": "2026-12-23T10:20:00-03:00", "fila": "grande"}
    assert u["sae-lapa"]["vacina"] is False and "sae-butanta" not in u and [x["nome"] for x in e] == ["UBS X"]

def test_sinais_tem_hora():
    from coletar import interpretar_tva
    c = json.loads((R / "testes/cartoes_2026-12-23.json").read_text("utf-8"))
    u = interpretar_tva(c, LOCAIS, "2026-12-23T10:13:00-03:00")
    s = lambda i: [(x["tem"], x["em"][8:13]) for x in u[i]["relato"]["sinais"]]
    assert s("sae-jabaquara") == [(False, "23T09"), (True, "23T09")]      # HIV, só com período, fica fora do cálculo
    assert s("sae-cidade-lider") == [(False, "22T13")] and s("sae-fidelis-ribeiro") == [(True, "22T19")]
    assert s("sae-cidade-dutra")[0] == (True, "23T09") and s("sae-cidade-dutra")[-1] == (True, "22T12")

def test_fonte_que_falha_mantem_leitura_anterior():
    from coletar import juntar
    ant = {"unidades": {"a": {"observa": {"estado": "nao", "lido_em": "t0"}, "relato": {"lido_em": "t0"}}}, "fontes": {"observa": {"ok": True, "lido_em": "t0"}}}
    n = juntar(ant, {"relato": {"a": {"lido_em": "t1"}}, "observa": {}}, [], "t1")
    assert n["unidades"]["a"]["observa"]["lido_em"] == "t0" and n["unidades"]["a"]["relato"]["lido_em"] == "t1"
    assert n["fontes"]["observa"] == {"ok": False, "lido_em": "t0"}

def test_linhas_sem_dia_valem_para_hoje():
    from coletar import interpretar_tva
    r = interpretar_tva([{"nome": "SAE Butantã", "texto": "SAE Butantã\nHIV, manhã · PrEP, 10h · Não disseram para quem, 9h\nTinha", "tel": ""}], LOCAIS, "2026-12-23T10:52:00-03:00")["sae-butanta"]["relato"]
    assert [(x["tem"], x["em"][11:13]) for x in r["sinais"]] == [(True, "10"), (True, "09")]

def test_copia_com_horario_e_fila():
    from coletar import interpretar_copia
    c = lambda n, e, f, h: {"nome": n, "texto": f"{n}\nR. X, 1\nTel. (11) 5237-5990\nCopiar\n{e}\n{f}\nAtualização do posto · {h}"}
    cs = [c("SAE HERBERT DE SOUZA BETINHO", "Disponível", "Fila pequena", "07:01"), c("HOSPITAL DIA PENHA HATIRO SHIMOMOTO", "Indisponível", "Fila pequena", "07:11"),
          c("SAE FIDELIS RIBEIRO", "Indisponível", "Sem fila", "18:04"), c("SAE LAPA PAULO CESAR BONFIM", "Indisponível", "Fila média", "22/12 17:10")]
    u = interpretar_copia(cs, "Última consulta\nHá 28 min\n23/12/2026 10:38 · SP\nPrevista para 23/12 às 11:05", LOCAIS, "2026-12-23T11:06:00-03:00")
    assert u["sae-betinho"] == {"vacina": True, "lido_em": "2026-12-23T10:38:00-03:00", "via": "Digo Gomes", "informado_em": "2026-12-23T07:01:00-03:00", "fila": "pequena"}
    assert u["sae-penha"]["vacina"] is False and u["sae-lapa"]["informado_em"].startswith("2026-12-22T17:10") and u["sae-lapa"]["fila"] == "média"
    assert "informado_em" not in u["sae-fidelis-ribeiro"] and u["sae-fidelis-ribeiro"]["fila"] == "sem fila"
    assert interpretar_copia(cs, "23/12/2026 10:38", LOCAIS, "2026-12-23T13:00:00-03:00") == {} == interpretar_copia(cs, "", LOCAIS, "2026-12-23T11:00:00-03:00")

def test_leitura_direta_fica_marcada():
    from coletar import juntar
    n = juntar({}, {"prefeitura": {"a": {"vacina": True}}}, [], "t", direto=True)
    assert n["fontes"]["prefeitura"]["direto"] is True
    mantida = juntar(n, {"prefeitura": {}}, [], "t2")["fontes"]["prefeitura"]  # leitura anterior, com a hora dela
    assert mantida["direto"] and mantida["lido_em"] == "t" and mantida["ok"] is False
    assert "direto" not in juntar(n, {"prefeitura": {"a": {"vacina": True, "via": "x"}}}, [], "t3")["fontes"]["prefeitura"]
