from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from focuss.api.app import criar_app

CONTA = {"nome": "Ana", "email": "ana@ex.com", "senha": "senha-forte"}


class Relogio:
    def __init__(self):
        self.momento = datetime(2026, 11, 9, 15, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.momento

    def avancar(self, **kwargs):
        self.momento += timedelta(**kwargs)


@pytest.fixture
def relogio():
    return Relogio()


@pytest.fixture
def cliente(motor, relogio):
    app = criar_app("sqlite://", chave_secreta="teste", motor_busca=motor, relogio=relogio)
    with TestClient(app) as c:
        c.post("/api/cadastro", json=CONTA)
        yield c


@pytest.fixture
def trecho_id(cliente, pdf):
    doc = cliente.post(
        "/api/documentos",
        files={"arquivo": ("bio.pdf", pdf("A mitocondria produz ATP."), "application/pdf")},
    ).json()
    return cliente.get(f"/api/documentos/{doc['id']}/busca", params={"topico": "ATP"}).json()[0][
        "id"
    ]


def _criar(cliente, trecho_id, n=1, aprovar=True):
    ids = []
    for i in range(n):
        r = cliente.post(
            f"/api/trechos/{trecho_id}/cartoes",
            json={"pergunta": f"O que produz ATP? {i}", "resposta": "A mitocondria."},
        )
        assert r.status_code == 201
        ids.append(r.json()["id"])
        if aprovar:
            assert cliente.post(f"/api/cartoes/{ids[-1]}/aprovar").status_code == 200
    return ids


def test_fluxo_de_rascunho(cliente, trecho_id):
    (cid,) = _criar(cliente, trecho_id, aprovar=False)
    rascunhos = cliente.get("/api/cartoes", params={"status": "rascunho"}).json()
    assert [c["id"] for c in rascunhos] == [cid]
    assert rascunhos[0]["trecho"]["texto"].startswith("A mitocondria")
    assert cliente.get("/api/hoje").json()["pendentes"] == 0  # rascunho não entra em revisão

    r = cliente.patch(
        f"/api/cartoes/{cid}", json={"pergunta": "Quem produz ATP?", "resposta": "Ela."}
    )
    assert r.json()["pergunta"] == "Quem produz ATP?"
    r = cliente.post(f"/api/cartoes/{cid}/aprovar")
    assert (r.json()["status"], r.json()["proxima_revisao"]) == ("aprovado", "2026-11-09")
    assert cliente.get("/api/hoje").json()["pendentes"] == 1

    assert cliente.delete(f"/api/cartoes/{cid}").status_code == 204
    assert cliente.get("/api/cartoes").json() == []


def test_cartao_vazio_e_cartao_inexistente(cliente, trecho_id):
    r = cliente.post(f"/api/trechos/{trecho_id}/cartoes", json={"pergunta": " ", "resposta": "x"})
    assert r.status_code == 400
    assert cliente.post("/api/cartoes/999/aprovar").status_code == 404
    assert (
        cliente.post(
            "/api/trechos/999/cartoes", json={"pergunta": "P", "resposta": "R"}
        ).status_code
        == 404
    )


def test_sessao_completa(cliente, trecho_id, relogio):
    ids = _criar(cliente, trecho_id, n=3)
    fila = cliente.post("/api/sessao/iniciar").json()
    assert [c["id"] for c in fila] == ids

    relogio.avancar(minutes=1)
    r = cliente.post(f"/api/cartoes/{ids[0]}/responder", json={"botao": "BOM"}).json()
    assert (r["xp_ganho"], r["contou"], r["proxima_revisao"], r["sequencia"]) == (
        8,
        True,
        "2026-11-10",
        1,
    )
    cliente.post(f"/api/cartoes/{ids[1]}/responder", json={"botao": "ERREI"})

    relogio.avancar(minutes=3)
    pausa = cliente.post("/api/sessao/pausar").json()
    assert (pausa["respondidos"], pausa["acertos"], pausa["xp_ganho"]) == (2, 1, 10)
    assert (pausa["restantes"], pausa["minutos"]) == (1, 4)

    cliente.post(f"/api/cartoes/{ids[2]}/responder", json={"botao": "FACIL"})
    fim = cliente.post("/api/sessao/encerrar").json()
    assert (fim["respondidos"], fim["restantes"]) == (3, 0)
    assert "revisou tudo" in fim["mensagem"]
    assert cliente.post("/api/sessao/encerrar").status_code == 409

    hoje = cliente.get("/api/hoje").json()
    assert (hoje["pendentes"], hoje["xp_total"], hoje["sequencia"]) == (0, 20, 1)


def test_pausa_sugerida_apos_20_minutos(cliente, trecho_id, relogio):
    (cid,) = _criar(cliente, trecho_id)
    cliente.post("/api/sessao/iniciar")
    relogio.avancar(minutes=21)
    r = cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"}).json()
    assert r["sugerir_pausa"]


def test_botao_invalido_e_rascunho(cliente, trecho_id):
    (cid,) = _criar(cliente, trecho_id, aprovar=False)
    assert (
        cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "TALVEZ"}).status_code == 422
    )
    r = cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"})
    assert r.status_code == 400


def test_nao_ve_cartao_de_outro_usuario(cliente, trecho_id):
    (cid,) = _criar(cliente, trecho_id)
    cliente.post("/api/logout")
    cliente.post("/api/cadastro", json={**CONTA, "email": "bia@ex.com"})
    assert cliente.get("/api/cartoes").json() == []
    assert cliente.post("/api/sessao/iniciar").json() == []
    assert cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"}).status_code == 404
    assert (
        cliente.patch(f"/api/cartoes/{cid}", json={"pergunta": "x", "resposta": "y"}).status_code
        == 404
    )
    assert cliente.delete(f"/api/cartoes/{cid}").status_code == 404
