"""Trilha de conhecimento: etapas na ordem do material, com itens corrigidos na hora."""

from contextlib import contextmanager

from fastapi import APIRouter, HTTPException, status

from focuss.api.dependencias import LLM, Agora, Banco, Hoje, Logado
from focuss.api.esquemas import (
    ConquistaSaida,
    CorrecaoSaida,
    DadosGeracaoItens,
    DadosRespostaItem,
    EtapaSaida,
    GeracaoItensSaida,
    InicioEtapaSaida,
    ItemJogo,
    ItemSaida,
    ResultadoEtapaSaida,
    TrechoSaida,
    TrilhaSaida,
)
from focuss.core.trilha import acertos_para_passar
from focuss.dados.modelos import Documento, ItemTrilha, Trecho
from focuss.rag.geracao import ErroGeracao
from focuss.servicos import progresso
from focuss.servicos import trilha as servico
from focuss.servicos.trilha import ErroTrilha, JaRespondido, NaoEncontrado

router = APIRouter(prefix="/api", tags=["trilha"])


@contextmanager
def _erros():
    """Traduz os erros do serviço para respostas HTTP."""
    try:
        yield
    except NaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(erro)) from erro
    except JaRespondido as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    except ErroTrilha as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    except ErroGeracao as erro:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(erro)) from erro


@router.get("/trilha")
def rota_trilhas(usuario: Logado, sessao: Banco) -> list[TrilhaSaida]:
    """Todos os materiais do aluno, cada um com as etapas da sua trilha."""
    return [_trilha(d) for d in servico.documentos_do_usuario(sessao, usuario)]


@router.post("/documentos/{documento_id}/trilha", status_code=status.HTTP_201_CREATED)
def rota_montar_trilha(documento_id: int, usuario: Logado, sessao: Banco) -> TrilhaSaida:
    documento = sessao.get(Documento, documento_id)
    if documento is None or documento.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Documento não encontrado.")
    if not servico.montar_trilha(sessao, documento):
        raise HTTPException(422, "Este material não tem texto suficiente para uma trilha.")
    return _trilha(documento)


@router.post("/etapas/{etapa_id}/gerar", status_code=status.HTTP_201_CREATED)
def rota_gerar_itens(
    etapa_id: int, dados: DadosGeracaoItens, usuario: Logado, sessao: Banco, cliente: LLM
) -> GeracaoItensSaida:
    with _erros():
        etapa = servico.etapa_do_usuario(sessao, usuario, etapa_id)
        novos, descartados = servico.gerar_itens_da_etapa(sessao, etapa, cliente, dados.quantidade)
    return GeracaoItensSaida(rascunhos=[_item(i) for i in novos], descartados=descartados)


@router.get("/etapas/{etapa_id}/itens")
def rota_itens(etapa_id: int, usuario: Logado, sessao: Banco) -> list[ItemSaida]:
    with _erros():
        etapa = servico.etapa_do_usuario(sessao, usuario, etapa_id)
    return [_item(i) for i in etapa.itens]


@router.post("/etapas/{etapa_id}/aprovar-todos")
def rota_aprovar_todos(etapa_id: int, usuario: Logado, sessao: Banco) -> dict[str, int]:
    with _erros():
        return {"aprovados": servico.aprovar_todos(sessao, usuario, etapa_id)}


@router.post("/itens/{item_id}/aprovar")
def rota_aprovar_item(item_id: int, usuario: Logado, sessao: Banco) -> ItemSaida:
    with _erros():
        return _item(servico.aprovar_item(sessao, usuario, item_id))


@router.delete("/itens/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def rota_excluir_item(item_id: int, usuario: Logado, sessao: Banco) -> None:
    with _erros():
        servico.excluir_item(sessao, usuario, item_id)


@router.post("/etapas/{etapa_id}/iniciar")
def rota_iniciar(etapa_id: int, usuario: Logado, sessao: Banco, agora: Agora) -> InicioEtapaSaida:
    with _erros():
        tentativa, itens = servico.iniciar(sessao, usuario, etapa_id, agora)
    return InicioEtapaSaida(
        tentativa_id=tentativa.id,
        etapa_id=etapa_id,
        titulo=tentativa.etapa.titulo,
        acertos_para_passar=acertos_para_passar(tentativa.total),
        itens=[
            ItemJogo(id=i.id, tipo=i.tipo.value, enunciado=i.enunciado, alternativas=i.alternativas)
            for i in itens
        ],
    )


@router.post("/tentativas/{tentativa_id}/responder")
def rota_responder(
    tentativa_id: int, dados: DadosRespostaItem, usuario: Logado, sessao: Banco, agora: Agora
) -> CorrecaoSaida:
    with _erros():
        c = servico.responder(sessao, usuario, tentativa_id, dados.item_id, dados.resposta, agora)
    return CorrecaoSaida(
        correta=c.correta,
        gabarito=c.item.gabarito,
        gabarito_texto=c.item.gabarito_texto,
        trecho=_trecho(c.item.trecho),
    )


@router.post("/tentativas/{tentativa_id}/finalizar")
def rota_finalizar(
    tentativa_id: int, usuario: Logado, sessao: Banco, hoje: Hoje, agora: Agora
) -> ResultadoEtapaSaida:
    with _erros():
        r = servico.finalizar(sessao, usuario, tentativa_id, hoje, agora)
    novas = progresso.verificar_conquistas(sessao, usuario) if r.passou else []
    return ResultadoEtapaSaida(
        **r.__dict__,
        novas_conquistas=[
            ConquistaSaida(codigo=c.codigo, titulo=c.titulo, descricao=c.descricao, obtida=True)
            for c in novas
        ],
    )


def _trilha(documento: Documento) -> TrilhaSaida:
    return TrilhaSaida(
        documento_id=documento.id,
        nome_arquivo=documento.nome_arquivo,
        etapas=[
            EtapaSaida(
                id=s.etapa.id,
                ordem=s.etapa.ordem,
                titulo=s.etapa.titulo,
                liberada=s.liberada,
                concluida=s.concluida,
                itens_aprovados=s.itens_aprovados,
                rascunhos=s.rascunhos,
                melhor_acertos=s.melhor_acertos,
                melhor_total=s.melhor_total,
            )
            for s in servico.situacao(documento)
        ],
    )


def _trecho(t: Trecho) -> TrechoSaida:
    return TrechoSaida(id=t.id, pagina=t.pagina, texto=t.texto)


def _item(i: ItemTrilha) -> ItemSaida:
    return ItemSaida(
        id=i.id,
        etapa_id=i.etapa_id,
        tipo=i.tipo.value,
        enunciado=i.enunciado,
        alternativas=i.alternativas,
        gabarito=i.gabarito,
        gabarito_texto=i.gabarito_texto,
        aprovado=i.aprovado,
        trecho=_trecho(i.trecho),
    )
