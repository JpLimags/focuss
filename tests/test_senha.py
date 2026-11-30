import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from focuss.api.app import criar_app
from focuss.servicos.contas import ErroCadastro, autenticar, cadastrar
from focuss.servicos.senha import pedir_redefinicao, redefinir_senha
from tests.test_api_revisao import CONTA, Relogio


class CarteiroFalso:
    def __init__(self):
        self.enviados = []

    def enviar(self, para, assunto, texto):
        self.enviados.append((para, assunto, texto))

    def token(self):
        return re.search(r"#/redefinir/(\S+)", self.enviados[-1][2]).group(1)


# ---------- serviço ----------


@pytest.fixture
def ana(sessao):
    return cadastrar(sessao, "Ana", "ana@ex.com", "senha-antiga")


def test_token_troca_a_senha_uma_vez_so(sessao, ana):
    agora = Relogio().momento
    _, token = pedir_redefinicao(sessao, " ANA@ex.com ", agora)
    redefinir_senha(sessao, token, "senha-nova-1", agora)
    assert autenticar(sessao, "ana@ex.com", "senha-nova-1") is ana
    assert autenticar(sessao, "ana@ex.com", "senha-antiga") is None
    with pytest.raises(ErroCadastro):
        redefinir_senha(sessao, token, "outra-senha", agora)


def test_token_expira_em_30_minutos(sessao, ana):
    agora = Relogio().momento
    _, token = pedir_redefinicao(sessao, "ana@ex.com", agora)
    with pytest.raises(ErroCadastro, match="expirado"):
        redefinir_senha(sessao, token, "senha-nova-1", agora + timedelta(minutes=30))


def test_email_sem_conta_e_pedidos_seguidos_nao_geram_token(sessao, ana):
    agora = Relogio().momento
    assert pedir_redefinicao(sessao, "ninguem@ex.com", agora) is None
    assert pedir_redefinicao(sessao, "ana@ex.com", agora) is not None
    assert pedir_redefinicao(sessao, "ana@ex.com", agora + timedelta(seconds=30)) is None
    assert pedir_redefinicao(sessao, "ana@ex.com", agora + timedelta(minutes=2)) is not None


def test_novo_token_invalida_os_antigos_ao_ser_usado(sessao, ana):
    agora = Relogio().momento
    _, primeiro = pedir_redefinicao(sessao, "ana@ex.com", agora)
    _, segundo = pedir_redefinicao(sessao, "ana@ex.com", agora + timedelta(minutes=2))
    redefinir_senha(sessao, segundo, "senha-nova-1", agora + timedelta(minutes=3))
    with pytest.raises(ErroCadastro):
        redefinir_senha(sessao, primeiro, "senha-nova-2", agora + timedelta(minutes=4))


def test_senha_nova_curta_e_recusada_e_token_continua_valendo(sessao, ana):
    agora = Relogio().momento
    _, token = pedir_redefinicao(sessao, "ana@ex.com", agora)
    with pytest.raises(ErroCadastro, match="8 caracteres"):
        redefinir_senha(sessao, token, "curta", agora)
    redefinir_senha(sessao, token, "agora-sim-longa", agora)


def test_token_guardado_so_como_hash(sessao, ana):
    _, token = pedir_redefinicao(sessao, "ana@ex.com", Relogio().momento)
    assert all(t.token_hash != token for t in ana.tokens_redefinicao)


# ---------- API ----------


@pytest.fixture
def carteiro():
    return CarteiroFalso()


@pytest.fixture
def cliente(motor, carteiro):
    app = criar_app(
        "sqlite://", chave_secreta="t", motor_busca=motor, relogio=Relogio(), carteiro=carteiro
    )
    with TestClient(app) as c:
        c.post("/api/cadastro", json=CONTA)
        c.post("/api/logout")
        yield c


def test_fluxo_completo_pela_api(cliente, carteiro):
    r = cliente.post("/api/senha/esqueci", json={"email": CONTA["email"]})
    assert r.status_code == 202
    para, _, texto = carteiro.enviados[0]
    assert para == CONTA["email"] and "http://127.0.0.1:8000/#/redefinir/" in texto

    r = cliente.post(
        "/api/senha/redefinir", json={"token": carteiro.token(), "senha": "senha-nova-1"}
    )
    assert r.status_code == 204
    assert cliente.post("/api/login", json={**CONTA, "senha": "senha-nova-1"}).status_code == 200
    assert cliente.post("/api/login", json=CONTA).status_code == 401


def test_resposta_igual_para_email_sem_conta(cliente, carteiro):
    com = cliente.post("/api/senha/esqueci", json={"email": CONTA["email"]})
    sem = cliente.post("/api/senha/esqueci", json={"email": "ninguem@ex.com"})
    assert (com.status_code, com.json()) == (sem.status_code, sem.json())
    assert len(carteiro.enviados) == 1


def test_token_invalido_responde_400(cliente):
    r = cliente.post("/api/senha/redefinir", json={"token": "x" * 40, "senha": "senha-nova-1"})
    assert r.status_code == 400 and "inválido" in r.json()["detail"]


def test_link_usa_url_base_configurada(motor, carteiro, monkeypatch):
    monkeypatch.setenv("FOCUSS_URL_BASE", "https://focuss.exemplo.com/")
    app = criar_app("sqlite://", chave_secreta="t", motor_busca=motor, carteiro=carteiro)
    with TestClient(app) as c:
        c.post("/api/cadastro", json=CONTA)
        c.post("/api/senha/esqueci", json={"email": CONTA["email"]}, headers={"Host": "mau.com"})
    assert "https://focuss.exemplo.com/#/redefinir/" in carteiro.enviados[0][2]
