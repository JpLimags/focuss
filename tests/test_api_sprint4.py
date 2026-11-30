import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from focuss.api.app import criar_app
from focuss.dados.banco import criar_tabelas
from tests.test_api_revisao import CONTA, Relogio, _criar


@pytest.fixture
def cliente(motor):
    app = criar_app("sqlite://", chave_secreta="teste", motor_busca=motor, relogio=Relogio())
    with TestClient(app) as c:
        c.post("/api/cadastro", json=CONTA)
        yield c


@pytest.fixture
def trecho_id(cliente, pdf):
    doc = cliente.post(
        "/api/documentos",
        files={"arquivo": ("bio.pdf", pdf("A mitocondria produz ATP."), "application/pdf")},
    ).json()
    busca = cliente.get(f"/api/documentos/{doc['id']}/busca", params={"topico": "ATP"})
    return busca.json()[0]["id"]


def test_modo_foco_liga_desliga_e_nao_muda_xp(cliente, trecho_id):
    r = cliente.patch("/api/eu", json={"modo_foco": True})
    assert r.status_code == 200 and r.json()["modo_foco"] is True
    assert cliente.get("/api/hoje").json()["modo_foco"] is True

    (cid,) = _criar(cliente, trecho_id)
    r = cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"}).json()
    assert r["xp_ganho"] == 8  # mesmo XP com o modo foco ligado

    cliente.patch("/api/eu", json={"modo_foco": False})
    assert cliente.get("/api/eu").json()["modo_foco"] is False


def test_progresso_e_conquistas_concedidas_uma_vez(cliente, trecho_id):
    p = cliente.get("/api/progresso").json()
    assert (p["nivel"], p["xp_no_nivel"], p["xp_para_proximo_nivel"]) == (1, 0, 100)
    assert p["documentos"] == 1 and p["descanso_disponivel"] is True
    obtidas = {c["codigo"] for c in p["conquistas"] if c["obtida"]}
    assert obtidas == {"primeiro_material"}

    a, b = _criar(cliente, trecho_id, n=2)
    r1 = cliente.post(f"/api/cartoes/{a}/responder", json={"botao": "FACIL"}).json()
    assert [c["codigo"] for c in r1["novas_conquistas"]] == ["primeira_revisao"]
    r2 = cliente.post(f"/api/cartoes/{b}/responder", json={"botao": "BOM"}).json()
    assert r2["novas_conquistas"] == []  # não concede de novo

    p = cliente.get("/api/progresso").json()
    assert (p["revisoes"], p["cartoes_aprovados"], p["cartoes_dominados"], p["xp_total"]) == (
        2,
        2,
        0,
        18,
    )
    codigos = [c["codigo"] for c in p["conquistas"] if c["obtida"]]
    assert sorted(codigos) == ["primeira_revisao", "primeiro_material"]


def test_atividade_dos_ultimos_28_dias(cliente, trecho_id):
    (cid,) = _criar(cliente, trecho_id)
    cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "FACIL"})
    atividade = cliente.get("/api/progresso").json()["atividade"]
    assert len(atividade) == 28
    assert atividade[-1]["xp"] == 10  # hoje é o último dia
    assert sum(d["xp"] for d in atividade[:-1]) == 0


def test_front_end_servido_na_raiz(cliente):
    r = cliente.get("/")
    assert r.status_code == 200 and "<title>Focuss</title>" in r.text
    assert cliente.get("/app.js").status_code == 200
    assert cliente.get("/api/eu").status_code == 200  # a API continua respondendo


def test_missoes_avancam_com_as_respostas(cliente, trecho_id):
    antes = cliente.get("/api/missoes").json()
    assert len(antes) == 3 and all(m["progresso"] == 0 for m in antes)

    for cid in _criar(cliente, trecho_id, n=3):
        cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"})
    depois = {m["codigo"]: m for m in cliente.get("/api/missoes").json()}
    esperado = {"revisar_5": 3, "revisar_10": 3, "acertar_3": 3, "acertar_8": 3, "zerar_fila": 1}
    for codigo, missao in depois.items():
        assert missao["progresso"] == esperado[codigo]
    if "zerar_fila" in depois:
        assert depois["zerar_fila"]["concluida"]


def test_resposta_extra_nao_conta_para_missao(cliente, trecho_id):
    (cid,) = _criar(cliente, trecho_id)
    cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"})
    cliente.post(f"/api/cartoes/{cid}/responder", json={"botao": "BOM"})  # já não vencido
    assert cliente.get("/api/progresso").json()["revisoes"] == 1


def test_excluir_conta_pede_senha_e_apaga_tudo(cliente, trecho_id, motor):
    _criar(cliente, trecho_id, n=2)
    resumo = cliente.get("/api/eu/exclusao").json()
    assert (resumo["documentos"], resumo["cartoes"]) == (1, 2)

    r = cliente.post("/api/eu/excluir", json={"senha": "errada-123"})
    assert r.status_code == 403
    assert cliente.get("/api/eu").status_code == 200  # nada foi apagado

    indices = list(motor._armazenamento._pasta.glob("*.faiss"))
    assert len(indices) == 1
    assert cliente.post("/api/eu/excluir", json={"senha": CONTA["senha"]}).status_code == 204
    assert not indices[0].exists()
    assert cliente.get("/api/eu").status_code == 401
    r = cliente.post("/api/login", json={"email": CONTA["email"], "senha": CONTA["senha"]})
    assert r.status_code == 401

    cliente.post("/api/cadastro", json=CONTA)  # o mesmo e-mail pode criar conta nova, vazia
    assert cliente.get("/api/documentos").json() == []


def test_migracao_adiciona_coluna_nova_em_banco_antigo(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'antigo.db'}")
    with engine.begin() as c:
        c.execute(
            text(
                "CREATE TABLE perfis_jogador (id INTEGER PRIMARY KEY, usuario_id INTEGER, "
                "xp_total INTEGER, sequencia INTEGER, ultimo_dia_estudo DATE)"
            )
        )
    criar_tabelas(engine)
    colunas = {c["name"] for c in inspect(engine).get_columns("perfis_jogador")}
    assert "descanso_usado_em" in colunas
    assert inspect(engine).has_table("conquistas_obtidas")
