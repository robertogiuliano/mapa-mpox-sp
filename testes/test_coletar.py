"""Formatos SIMULADOS: o formato real do painel precisa ser confirmado com --diagnostico."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))
from coletar import interpretar, sim_nao
LOCAIS = json.loads((R / "site/dados/locais.json").read_text("utf-8"))
ler = lambda x: interpretar([x], LOCAIS, "t")

def test_lista_aninhada():
    u, e, n = ler({"data": [
        {"equipamento": "SAE IST AIDS SANTO AMARO - DRA. DENIZE", "status_fila": "FILA GRANDE", "vacinas": [{"nome": "Dengue", "disponivel": 0}, {"nome": "Mpox", "disponivel": 1}]},
        {"equipamento": "SAE IST/AIDS CAMPOS ELISEOS", "status_fila": "SEM FILA", "vacinas": [{"nome": "Mpox", "disponivel": False}]}]})
    assert u["sae-santo-amaro"]["vacina"] is True and u["sae-santo-amaro"]["fila"] == "grande"
    assert u["sae-campos-eliseos"]["vacina"] is False and n == 2

def test_coluna_e_extra():
    u, e, _ = ler([{"unidade": "UBS SANTANA", "endereco": "R. X, 1", "mpox": "1"}, {"unidade": "SAE IST/AIDS SANTANA", "mpox": "0"}])
    assert u["sae-santana"]["vacina"] is False and e[0]["nome"] == "UBS SANTANA"

def test_sentido_desconhecido_fica_de_fora():
    u, e, _ = ler([{"nome": "SAE IST/AIDS PENHA", "vacinas": ["Mpox"]}])
    assert not u and not e

def test_todos_os_nomes_oficiais():
    from coletar import achar_local
    nomes = {"SAE IST AIDS VILA PRUDENTE - SHIRLEI MARIOTTI GOMES COELHO":"sae-vila-prudente","SAE IST/AIDS - FIDELIS RIBEIRO":"sae-fidelis-ribeiro","SAE IST/AIDS - SÃO MATEUS":"sae-sao-mateus","SAE IST/AIDS BUTANTÃ":"sae-butanta","SAE IST/AIDS CIDADE DUTRA":"sae-cidade-dutra","SAE IST/AIDS CIDADE LIDER II":"sae-cidade-lider","SAE IST/AIDS HERBERT DE SOUZA - BETINHO":"sae-betinho","SAE IST/AIDS IPIRANGA - DR. JOSÉ FRANCISCO DE ARAÚJO":"sae-ipiranga","SAE IST/AIDS JABAQUARA":"sae-jabaquara","SAE IST/AIDS JARDIM MITSUTANI":"sae-jardim-mitsutani","SAE IST/AIDS LAPA - PAULO CÉSAR BONFIM":"sae-lapa","SAE IST/AIDS M BOI MIRIM":"sae-mboi-mirim","SAE IST/AIDS NOSSA SENHORA DO O":"sae-nossa-senhora-do-o","SAE IST/AIDS PENHA":"sae-penha","SAE IST/AIDS SANTANA - MARCOS LUTEMBERG":"sae-santana"}
    for n, i in nomes.items():
        assert achar_local(n, LOCAIS)["id"] == i, n

def test_valores():
    assert sim_nao("Indisponível") is False and sim_nao("Disponível") is True and sim_nao("Não disponível") is False and sim_nao("xyz") is None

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
