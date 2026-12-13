import random

import pytest

from focuss.core import trilha
from focuss.core.trilha import TipoItem, corrigir
from focuss.rag.geracao_itens import embaralhar, filtrar, validar

TRECHO = (
    "Um circuito combinacional tem saídas que dependem só das entradas atuais. "
    "Ele não tem memória. O mapa de Karnaugh simplifica expressões booleanas."
)
TEXTOS = {7: TRECHO}


# ---------- divisão em etapas ----------


@pytest.mark.parametrize(
    ("trechos", "etapas"), [(0, 0), (1, 1), (2, 1), (5, 1), (6, 2), (9, 3), (30, 10), (95, 10)]
)
def test_quantidade_de_etapas(trechos, etapas):
    assert len(trilha.dividir_em_etapas(trechos)) == etapas


def test_etapas_cobrem_tudo_em_ordem_sem_buracos():
    faixas = trilha.dividir_em_etapas(31)
    assert faixas[0].inicio == 0 and faixas[-1].fim == 31
    assert all(a.fim == b.inicio for a, b in zip(faixas, faixas[1:], strict=False))
    assert all(f.fim - f.inicio >= trilha.TRECHOS_MINIMOS_POR_ETAPA for f in faixas)


def test_titulo_da_etapa():
    assert trilha.titulo_da_etapa(1, 3, 3) == "Etapa 1 · página 3"
    assert trilha.titulo_da_etapa(2, 3, 5) == "Etapa 2 · páginas 3 a 5"


# ---------- correção ----------


def test_corrige_multipla_e_verdadeiro_falso():
    assert corrigir(TipoItem.MULTIPLA, "2", "2")
    assert not corrigir(TipoItem.MULTIPLA, "2", "1")
    assert corrigir(TipoItem.VERDADEIRO_FALSO, "V", "v")
    assert not corrigir(TipoItem.VERDADEIRO_FALSO, "V", "F")


@pytest.mark.parametrize(
    ("resposta", "certa"),
    [
        ("combinacional", True),
        ("  Combinacional. ", True),
        ("combinacioanl", True),  # um errinho de digitação em termo longo
        ("sequencial", False),
        ("", False),
    ],
)
def test_corrige_lacuna_com_tolerancia(resposta, certa):
    assert corrigir(TipoItem.LACUNA, "combinacional", resposta) is certa


def test_lacuna_curta_precisa_ser_exata_mas_ignora_acento_e_caixa():
    assert corrigir(TipoItem.LACUNA, "ATP", "atp")
    assert not corrigir(TipoItem.LACUNA, "ATP", "ADP")
    assert corrigir(TipoItem.LACUNA, "memória", "MEMORIA")


# ---------- aprovação, XP e liberação ----------


def test_passar_exige_70_por_cento():
    assert trilha.passou(7, 10) and not trilha.passou(6, 10)
    assert not trilha.passou(0, 0)
    assert trilha.acertos_para_passar(10) == 7
    assert trilha.acertos_para_passar(5) == 4
    assert trilha.acertos_para_passar(3) == 3


def test_xp_so_na_primeira_conclusao():
    assert trilha.xp_da_tentativa(4, 5, ja_concluida=False) == 4 * 5 + 20
    assert trilha.xp_da_tentativa(5, 5, ja_concluida=True) == 0
    assert trilha.xp_da_tentativa(2, 5, ja_concluida=False) == 0


def test_etapa_liberada_pela_anterior():
    assert trilha.etapa_liberada(0, set())
    assert not trilha.etapa_liberada(1, set())
    assert trilha.etapa_liberada(1, {0})
    assert not trilha.etapa_liberada(2, {0})


# ---------- validação dos itens do LLM ----------


def _multipla(**extra):
    item = {
        "tipo": "multipla",
        "trecho": 7,
        "enunciado": "O que caracteriza um circuito combinacional?",
        "alternativas": [
            "Saídas que dependem só das entradas atuais",
            "Guarda o estado anterior",
            "Precisa de relógio",
            "Saídas constantes",
        ],
        "correta": 0,
    }
    return {**item, **extra}


def test_multipla_valida():
    item = validar(_multipla(), TEXTOS)
    assert item.tipo is TipoItem.MULTIPLA and item.gabarito == "0"


@pytest.mark.parametrize(
    "extra",
    [
        {"correta": 4},
        {"correta": True},
        {"trecho": 99},
        {"alternativas": ["a", "b", "c"]},
        {"alternativas": ["Saídas atuais", "saidas atuais", "Relógio", "Memória"]},
        {"alternativas": ["Memória", "Relógio", "Saídas", "Todas as anteriores"]},
        {"correta": 3},  # "Saídas constantes" não está no trecho
    ],
)
def test_multipla_invalida(extra):
    assert validar(_multipla(**extra), TEXTOS) is None


def test_verdadeiro_falso():
    verdadeira = {"tipo": "vf", "trecho": 7, "afirmacao": "Um circuito combinacional não tem memória.", "verdadeiro": True}  # noqa: E501
    falsa = {"tipo": "vf", "trecho": 7, "afirmacao": "Um circuito combinacional tem memória de estado.", "verdadeiro": False}  # noqa: E501
    inventada = {"tipo": "vf", "trecho": 7, "afirmacao": "A mitocôndria produz ATP na célula.", "verdadeiro": True}  # noqa: E501
    fora_do_assunto = {**inventada, "verdadeiro": False}
    assert validar(verdadeira, TEXTOS).gabarito == "V"
    assert validar(falsa, TEXTOS).gabarito == "F"
    assert validar(inventada, TEXTOS) is None
    assert validar(fora_do_assunto, TEXTOS) is None


def test_lacuna():
    base = {"tipo": "lacuna", "trecho": 7, "frase": "O mapa de _____ simplifica expressões booleanas."}  # noqa: E501
    item = validar({**base, "resposta": "Karnaugh"}, TEXTOS)
    assert item.enunciado == "O mapa de ___ simplifica expressões booleanas."
    assert item.gabarito == "Karnaugh"
    assert validar({**base, "resposta": "Venn"}, TEXTOS) is None  # termo fora do material
    assert validar({**base, "frase": "Sem lacuna nenhuma.", "resposta": "Karnaugh"}, TEXTOS) is None


def test_embaralhar_mantem_a_correta():
    item = validar(_multipla(), TEXTOS)
    for semente in range(10):
        novo = embaralhar(item, random.Random(semente))
        assert novo.alternativas[int(novo.gabarito)] == item.alternativas[0]
        assert sorted(novo.alternativas) == sorted(item.alternativas)


def test_filtrar_descarta_repetidos_e_invalidos():
    r = filtrar([_multipla(), _multipla(), _multipla(correta=9)], TEXTOS, 5, random.Random(1))
    assert len(r.itens) == 1 and r.descartados == 2


def test_itens_validos_alem_da_quantidade_nao_contam_como_descartados():
    outro = _multipla(enunciado="Qual é a característica de um circuito combinacional?")
    r = filtrar([_multipla(), outro], TEXTOS, 1, random.Random(1))
    assert len(r.itens) == 1 and r.descartados == 0
