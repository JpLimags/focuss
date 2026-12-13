from datetime import date

from focuss.core import conquistas, missoes
from focuss.core.gamification import avancar_sequencia, descanso_disponivel, progresso_no_nivel
from focuss.core.missoes import AndamentoDia

SEG, TER, QUA, QUI, SEX = (date(2026, 11, d) for d in (23, 24, 25, 26, 27))


def test_um_descanso_livre_por_semana():
    # Estudou segunda, pulou terça, voltou quarta: o descanso da semana segura a sequência.
    seq, descanso = avancar_sequencia(4, SEG, QUA, None)
    assert (seq, descanso) == (5, TER)
    # Pulou de novo na mesma semana (quinta): a sequência recomeça.
    seq, descanso = avancar_sequencia(seq, QUA, SEX, descanso)
    assert (seq, descanso) == (1, TER)


def test_descanso_volta_na_semana_seguinte():
    assert not descanso_disponivel(QUI, TER)
    assert descanso_disponivel(date(2026, 12, 1), TER)
    # Na semana seguinte, pular um dia de novo é coberto.
    assert avancar_sequencia(2, date(2026, 11, 30), date(2026, 12, 2), TER) == (
        3,
        date(2026, 12, 1),
    )


def test_dias_seguidos_e_dois_dias_pulados_nao_usam_descanso():
    assert avancar_sequencia(2, SEG, TER, None) == (3, None)
    assert avancar_sequencia(2, SEG, QUI, None) == (1, None)


def test_progresso_dentro_do_nivel():
    assert progresso_no_nivel(0) == (1, 0, 100)
    assert progresso_no_nivel(150) == (2, 50, 200)
    assert progresso_no_nivel(300) == (3, 0, 300)


def test_missoes_do_dia_sao_tres_distintas_e_fixas_no_dia():
    hoje = date(2026, 11, 30)
    lista = missoes.missoes_do_dia(hoje, usuario_id=1)
    assert len(lista) == 3 and len({m.codigo for m in lista}) == 3
    assert lista == missoes.missoes_do_dia(hoje, usuario_id=1)
    assert lista != missoes.missoes_do_dia(date(2026, 12, 1), usuario_id=1)


def test_progresso_das_missoes():
    revisar5, acertar3, zerar = missoes.CATALOGO[:3]
    nada = AndamentoDia(revisoes=0, acertos=0, restantes=0)
    assert missoes.progresso(zerar, nada) == 0  # fila vazia sem estudar não conta
    dia = AndamentoDia(revisoes=7, acertos=2, restantes=0)
    assert missoes.progresso(revisar5, dia) == 5  # limitado à meta
    assert missoes.progresso(acertar3, dia) == 2
    assert missoes.progresso(zerar, dia) == 1


def test_conquistas_novas_ignoram_as_ja_concedidas():
    est = conquistas.Estatisticas(
        documentos=1, cartoes_aprovados=0, cartoes_dominados=0, revisoes=1, sequencia=3, nivel=1
    )
    codigos = {c.codigo for c in conquistas.novas(est, set())}
    assert codigos == {"primeiro_material", "primeira_revisao", "sequencia_3"}
    assert {c.codigo for c in conquistas.novas(est, codigos)} == set()
