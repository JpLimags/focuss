from focuss.core.sessao import CARTOES_ATE_PAUSA, MINUTOS_ATE_PAUSA, deve_sugerir_pausa, resumir
from focuss.core.sm2 import Botao


def test_pausa_por_quantidade_ou_tempo():
    assert not deve_sugerir_pausa(0, 99)
    assert not deve_sugerir_pausa(CARTOES_ATE_PAUSA - 1, 1)
    assert deve_sugerir_pausa(CARTOES_ATE_PAUSA, 1)
    assert deve_sugerir_pausa(3, MINUTOS_ATE_PAUSA)


def test_resumo_conta_acertos_e_mensagem():
    r = resumir([Botao.ERREI, Botao.BOM, Botao.FACIL], xp_ganho=20, minutos=4.7, restantes=0)
    assert (r.respondidos, r.acertos, r.xp_ganho, r.minutos) == (3, 2, 20, 4)
    assert "revisou tudo" in r.mensagem


def test_resumo_vazio():
    assert "Nenhum cartão" in resumir([], 0, 0, 5).mensagem
