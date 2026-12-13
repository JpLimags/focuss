import json

import pytest
from fastapi.testclient import TestClient

from focuss.api.app import criar_app

CONTA = {"nome": "Ana", "email": "ana@ex.com", "senha": "senha-forte"}


class LLMEco:
    """Devolve um cartão fiel para cada trecho recebido no pedido."""

    def __init__(self):
        self.chamadas = 0

    def completar(self, sistema, usuario):
        import re

        self.chamadas += 1
        ids = re.findall(r"\[T(\d+)\]", usuario)
        cartoes = [
            {
                "trecho": int(i),
                "pergunta": f"Qual é o conteúdo do trecho {i}?",
                "resposta": "mitocondria ATP",
            }
            for i in ids
        ]
        cartoes.append({"trecho": int(ids[0]), "pergunta": "Inventada?", "resposta": "Golgi"})
        return json.dumps({"cartoes": cartoes})


def _cliente(motor, llm):
    app = criar_app("sqlite://", chave_secreta="t", motor_busca=motor, cliente_llm=llm)
    c = TestClient(app)
    c.post("/api/cadastro", json=CONTA)
    return c


@pytest.fixture
def doc_id(pdf):
    def enviar(cliente):
        r = cliente.post(
            "/api/documentos",
            files={"arquivo": ("bio.pdf", pdf("A mitocondria produz ATP."), "application/pdf")},
        )
        return r.json()["id"]

    return enviar


def test_gera_rascunhos_com_trecho_de_origem(motor, doc_id):
    c = _cliente(motor, LLMEco())
    r = c.post(f"/api/documentos/{doc_id(c)}/gerar", json={"topico": "ATP"})
    assert r.status_code == 201
    corpo = r.json()
    assert len(corpo["rascunhos"]) == 1
    assert corpo["descartados"] == 1  # a inventada
    cartao = corpo["rascunhos"][0]
    assert cartao["status"] == "rascunho"
    assert "mitocondria" in cartao["trecho"]["texto"]
    assert c.get("/api/hoje").json()["rascunhos"] == 1


def test_gerar_de_novo_nao_duplica(motor, doc_id):
    c = _cliente(motor, LLMEco())
    did = doc_id(c)
    c.post(f"/api/documentos/{did}/gerar", json={})
    r = c.post(f"/api/documentos/{did}/gerar", json={}).json()
    assert r["rascunhos"] == []
    assert len(c.get("/api/cartoes").json()) == 1


def test_sem_llm_configurado(motor, doc_id, monkeypatch):
    monkeypatch.delenv("FOCUSS_LLM_URL", raising=False)
    monkeypatch.delenv("FOCUSS_LLM_MODELO", raising=False)
    c = _cliente(motor, None)
    r = c.post(f"/api/documentos/{doc_id(c)}/gerar", json={})
    assert r.status_code == 503
    assert "não configurado" in r.json()["detail"]


def test_falha_do_llm_vira_502(motor, doc_id):
    from focuss.rag.geracao import ErroGeracao

    class LLMQuebrado:
        def completar(self, sistema, usuario):
            raise ErroGeracao("Limite de uso do gerador atingido. Tente de novo mais tarde.")

    c = _cliente(motor, LLMQuebrado())
    r = c.post(f"/api/documentos/{doc_id(c)}/gerar", json={})
    assert r.status_code == 502
    assert "Limite" in r.json()["detail"]
    assert c.get("/api/cartoes").json() == []


def test_documento_de_outro_usuario(motor, doc_id):
    c = _cliente(motor, LLMEco())
    did = doc_id(c)
    c.post("/api/logout")
    c.post("/api/cadastro", json={**CONTA, "email": "bia@ex.com"})
    assert c.post(f"/api/documentos/{did}/gerar", json={}).status_code == 404
