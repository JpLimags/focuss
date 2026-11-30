import json
import re

import pytest
from fastapi.testclient import TestClient

from focuss.api.app import criar_app
from tests.test_api_revisao import CONTA, Relogio

# Seis páginas viram seis trechos úteis e, portanto, duas etapas.
PAGINAS = [
    f"O assunto {n} explica que a organela numero {n} produz a substancia {n} na celula viva."
    for n in ("um", "dois", "tres", "quatro", "cinco", "seis")
]


class LLMItens:
    """Para cada trecho, devolve uma múltipla escolha, um V/F e uma lacuna fiéis."""

    def __init__(self):
        self.pedidos = []

    def completar(self, sistema, usuario):
        self.pedidos.append(usuario)
        itens = []
        for tid, texto in re.findall(r"\[T(\d+)\]\n(.+)", usuario):
            n = re.search(r"assunto (\w+)", texto).group(1)
            itens += [
                {
                    "tipo": "multipla",
                    "trecho": int(tid),
                    "enunciado": f"O que a organela numero {n} produz?",
                    "alternativas": [f"A substancia {n}", "Luz", "Calor", "Som"],
                    "correta": 0,
                },
                {
                    "tipo": "vf",
                    "trecho": int(tid),
                    "afirmacao": f"A organela numero {n} produz a substancia {n} na celula.",
                    "verdadeiro": True,
                },
                {
                    "tipo": "lacuna",
                    "trecho": int(tid),
                    "frase": f"A organela numero {n} produz a substancia {n} na ___ viva.",
                    "resposta": "celula",
                },
            ]
        return json.dumps({"itens": itens})


@pytest.fixture
def relogio():
    return Relogio()


@pytest.fixture
def cliente(motor, pdf, relogio):
    app = criar_app(
        "sqlite://", chave_secreta="t", motor_busca=motor, relogio=relogio, cliente_llm=LLMItens()
    )
    with TestClient(app) as c:
        c.post("/api/cadastro", json=CONTA)
        doc = c.post(
            "/api/documentos",
            files={"arquivo": ("bio.pdf", pdf(*PAGINAS), "application/pdf")},
        ).json()
        c.doc_id = doc["id"]
        yield c


def _montar(c):
    r = c.post(f"/api/documentos/{c.doc_id}/trilha")
    assert r.status_code == 201
    return r.json()["etapas"]


def _preparar_etapa(c, etapa_id, quantidade=6):
    r = c.post(f"/api/etapas/{etapa_id}/gerar", json={"quantidade": quantidade})
    assert r.status_code == 201, r.text
    c.post(f"/api/etapas/{etapa_id}/aprovar-todos")
    return {i["id"]: i for i in c.get(f"/api/etapas/{etapa_id}/itens").json()}


def _fazer(c, etapa_id, gabaritos, erros=0):
    inicio = c.post(f"/api/etapas/{etapa_id}/iniciar").json()
    tid = inicio["tentativa_id"]
    for k, item in enumerate(inicio["itens"]):
        certo = gabaritos[item["id"]]["gabarito"]
        resposta = "resposta errada" if k < erros else certo
        r = c.post(f"/api/tentativas/{tid}/responder", json={"item_id": item["id"], "resposta": resposta})  # noqa: E501
        assert r.status_code == 200
        assert r.json()["correta"] is (k >= erros)
    return c.post(f"/api/tentativas/{tid}/finalizar").json()


def test_montar_trilha_e_idempotente_e_so_a_primeira_etapa_abre(cliente):
    etapas = _montar(cliente)
    assert [e["titulo"] for e in etapas] == ["Etapa 1 · páginas 1 a 3", "Etapa 2 · páginas 4 a 6"]
    assert [e["liberada"] for e in etapas] == [True, False]
    assert _montar(cliente) == etapas
    trilhas = cliente.get("/api/trilha").json()
    assert trilhas[0]["documento_id"] == cliente.doc_id and len(trilhas[0]["etapas"]) == 2


def test_itens_nascem_rascunho_e_precisam_de_aprovacao(cliente):
    etapa = _montar(cliente)[0]["id"]
    r = cliente.post(f"/api/etapas/{etapa}/gerar", json={"quantidade": 6}).json()
    assert len(r["rascunhos"]) == 6 and not any(i["aprovado"] for i in r["rascunhos"])
    assert {i["tipo"] for i in r["rascunhos"]} == {"multipla", "vf", "lacuna"}
    assert cliente.post(f"/api/etapas/{etapa}/iniciar").status_code == 400

    primeiro = r["rascunhos"][0]["id"]
    assert cliente.post(f"/api/itens/{primeiro}/aprovar").json()["aprovado"] is True
    assert cliente.delete(f"/api/itens/{r['rascunhos'][1]['id']}").status_code == 204
    assert cliente.post(f"/api/etapas/{etapa}/aprovar-todos").json() == {"aprovados": 4}


def test_fluxo_completo_libera_a_proxima_e_da_xp_uma_vez(cliente):
    e1, e2 = (e["id"] for e in _montar(cliente))
    gabaritos = _preparar_etapa(cliente, e1)
    assert cliente.post(f"/api/etapas/{e2}/iniciar").status_code == 400  # bloqueada

    r = _fazer(cliente, e1, gabaritos)
    assert (r["acertos"], r["total"], r["passou"], r["primeira_conclusao"]) == (6, 6, True, True)
    assert r["xp_ganho"] == 6 * 5 + 20 and r["xp_total"] == 50
    assert r["proxima_etapa_id"] == e2
    assert "primeira_etapa" in [c["codigo"] for c in r["novas_conquistas"]]

    etapas = cliente.get("/api/trilha").json()[0]["etapas"]
    assert etapas[0]["concluida"] and etapas[1]["liberada"]
    assert (etapas[0]["melhor_acertos"], etapas[0]["melhor_total"]) == (6, 6)

    refeita = _fazer(cliente, e1, gabaritos)
    assert refeita["passou"] and refeita["xp_ganho"] == 0 and not refeita["primeira_conclusao"]

    p = cliente.get("/api/progresso").json()
    assert p["xp_total"] == 50 and p["sequencia"] == 1
    assert p["atividade"][-1]["xp"] == 50


def test_nao_passar_nao_libera_nem_da_xp(cliente):
    e1, _ = (e["id"] for e in _montar(cliente))
    gabaritos = _preparar_etapa(cliente, e1)
    r = _fazer(cliente, e1, gabaritos, erros=2)  # 4 de 6 < 70%
    assert (r["passou"], r["xp_ganho"], r["acertos_para_passar"]) == (False, 0, 5)
    assert r["proxima_etapa_id"] is None
    assert cliente.get("/api/trilha").json()[0]["etapas"][1]["liberada"] is False


def test_correcao_mostra_gabarito_e_trecho_e_nao_aceita_resposta_repetida(cliente):
    e1 = _montar(cliente)[0]["id"]
    gabaritos = _preparar_etapa(cliente, e1)
    inicio = cliente.post(f"/api/etapas/{e1}/iniciar").json()
    assert all("gabarito" not in i for i in inicio["itens"])  # o jogo não entrega a resposta
    item = inicio["itens"][0]
    url = f"/api/tentativas/{inicio['tentativa_id']}/responder"
    r = cliente.post(url, json={"item_id": item["id"], "resposta": "x"}).json()
    assert r["correta"] is False
    assert r["gabarito_texto"] == gabaritos[item["id"]]["gabarito_texto"]
    assert "organela" in r["trecho"]["texto"]
    assert cliente.post(url, json={"item_id": item["id"], "resposta": "x"}).status_code == 409

    cliente.post(f"/api/tentativas/{inicio['tentativa_id']}/finalizar")
    outro = inicio["itens"][1]["id"]
    assert cliente.post(url, json={"item_id": outro, "resposta": "x"}).status_code == 400


def test_outro_aluno_nao_ve_a_trilha(cliente, motor):
    e1 = _montar(cliente)[0]["id"]
    _preparar_etapa(cliente, e1)
    cliente.post("/api/logout")
    cliente.post("/api/cadastro", json={**CONTA, "email": "bia@ex.com"})
    assert cliente.get("/api/trilha").json() == []
    assert cliente.get(f"/api/etapas/{e1}/itens").status_code == 404
    assert cliente.post(f"/api/etapas/{e1}/iniciar").status_code == 404
    assert cliente.post(f"/api/documentos/{cliente.doc_id}/trilha").status_code == 404


def test_excluir_conta_apaga_a_trilha(cliente):
    e1 = _montar(cliente)[0]["id"]
    _fazer(cliente, e1, _preparar_etapa(cliente, e1))
    r = cliente.post("/api/eu/excluir", json={"senha": CONTA["senha"]})
    assert r.status_code == 204
