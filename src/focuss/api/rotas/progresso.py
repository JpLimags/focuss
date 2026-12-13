"""Tela de Progresso (RF22), missões diárias (RF31) e conquistas (RF32)."""

from fastapi import APIRouter

from focuss.api.dependencias import Banco, Hoje, Logado
from focuss.api.esquemas import ConquistaSaida, DiaAtividade, MissaoSaida, ProgressoSaida
from focuss.servicos import progresso

router = APIRouter(prefix="/api", tags=["progresso"])


@router.get("/progresso")
def rota_progresso(usuario: Logado, sessao: Banco, hoje: Hoje) -> ProgressoSaida:
    # Também concede conquistas que não dependem de revisão (ex.: primeiro PDF enviado).
    progresso.verificar_conquistas(sessao, usuario)
    p = progresso.progresso(sessao, usuario, hoje)
    return ProgressoSaida(
        **p.__dict__,
        conquistas=conquistas_saida(usuario),
        atividade=[
            DiaAtividade(data=d, xp=xp) for d, xp in progresso.atividade(sessao, usuario, hoje)
        ],
    )


@router.get("/missoes")
def rota_missoes(usuario: Logado, sessao: Banco, hoje: Hoje) -> list[MissaoSaida]:
    return [
        MissaoSaida(
            codigo=m.missao.codigo,
            titulo=m.missao.titulo,
            meta=m.missao.meta,
            progresso=m.progresso,
            concluida=m.concluida,
        )
        for m in progresso.missoes_de_hoje(sessao, usuario, hoje)
    ]


def conquistas_saida(usuario) -> list[ConquistaSaida]:
    return [
        ConquistaSaida(
            codigo=c.codigo,
            titulo=c.titulo,
            descricao=c.descricao,
            obtida=quando is not None,
            obtida_em=quando,
        )
        for c, quando in progresso.conquistas_do_usuario(usuario)
    ]
