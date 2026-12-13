"""O que muda quando o Focuss fica exposto na internet: https, chave fixa e freio no login."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from focuss.api.app import criar_app
from focuss.servicos.limites import Limite

CONTA = {"nome": "Ana", "email": "ana@ex.com", "senha": "senha-forte"}
AGORA = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)


def test_https_exige_chave_fixa(monkeypatch, motor):
    monkeypatch.setenv("FOCUSS_HTTPS", "1")
    with pytest.raises(RuntimeError, match="FOCUSS_SECRET_KEY"):
        criar_app("sqlite://", motor_busca=motor)


@pytest.mark.parametrize(("https", "seguro"), [("1", True), ("", False)])
def test_cookie_so_por_https_na_hospedagem(monkeypatch, motor, https, seguro):
    monkeypatch.setenv("FOCUSS_HTTPS", https)
    with TestClient(criar_app("sqlite://", chave_secreta="t", motor_busca=motor)) as c:
        cookie = c.post("/api/cadastro", json=CONTA).headers["set-cookie"].lower()
    assert ("secure" in cookie) is seguro


def test_login_trava_depois_de_muitos_erros_e_libera_com_o_tempo(motor):
    momento = [AGORA]
    app = criar_app(
        "sqlite://", chave_secreta="t", motor_busca=motor, relogio=lambda: momento[0]
    )
    with TestClient(app) as c:
        c.post("/api/cadastro", json=CONTA)
        certo = {"email": CONTA["email"], "senha": CONTA["senha"]}
        errado = {"email": " ANA@ex.com", "senha": "errada!!"}
        assert [c.post("/api/login", json=errado).status_code for _ in range(10)] == [401] * 10
        r = c.post("/api/login", json=certo)  # nem a senha certa passa durante o bloqueio
        assert r.status_code == 429 and "5 minutos" in r.json()["detail"]
        momento[0] += timedelta(minutes=5)
        assert c.post("/api/login", json=certo).status_code == 200


def test_acertar_zera_os_erros_e_chaves_sao_independentes():
    limite = Limite(2, timedelta(minutes=5))
    limite.registrar("ana", AGORA)
    limite.limpar("ana")
    limite.registrar("ana", AGORA)
    assert not limite.estourou("ana", AGORA)
    limite.registrar("ana", AGORA)
    assert limite.estourou("ana", AGORA) and not limite.estourou("bia", AGORA)
