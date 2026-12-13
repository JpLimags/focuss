from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, UploadFile, status
from sqlalchemy import select

from focuss.api.dependencias import (
    LLM,
    Agora,
    Banco,
    Freios,
    Logado,
    Motor,
    muitos_pedidos,
)
from focuss.api.esquemas import (
    CartaoSaida,
    DadosGeracao,
    DocumentoSaida,
    GeracaoSaida,
    TrechoSaida,
)
from focuss.dados.modelos import Documento
from focuss.rag import extracao_pdf
from focuss.rag.extracao_pdf import ErroPdf, PdfGrandeDemais
from focuss.rag.geracao import ErroGeracao
from focuss.servicos.documentos import enviar_documento
from focuss.servicos.geracao import gerar_rascunhos
from focuss.servicos.limites import Ocupado

router = APIRouter(prefix="/api/documentos", tags=["documentos"])


@router.post("", status_code=status.HTTP_201_CREATED)
def rota_enviar(
    arquivo: UploadFile,
    usuario: Logado,
    sessao: Banco,
    motor: Motor,
    agora: Agora,
    freios: Freios,
) -> DocumentoSaida:
    # Rota comum (não async) de propósito: roda em outra thread e não trava os outros alunos.
    if not freios.envio.permitir(str(usuario.id), agora):
        raise muitos_pedidos("Muitos envios na última hora. Tente de novo mais tarde.")
    limite = extracao_pdf.TAMANHO_MAXIMO_BYTES
    conteudo = arquivo.file.read(limite + 1)  # não carrega arquivos gigantes inteiros
    try:
        if len(conteudo) > limite:
            raise PdfGrandeDemais(f"O arquivo passa de {limite // (1024 * 1024)} MB.")
        with freios.vagas_pdf.ocupar(usuario.id):
            documento, extraido = enviar_documento(
                sessao, usuario, arquivo.filename or "", conteudo
            )
            sessao.commit()  # libera o banco: indexar demora e travaria quem fosse gravar
            motor.indexar(documento)
    except ErroPdf as erro:
        raise HTTPException(422, str(erro)) from erro
    except Ocupado as erro:
        raise HTTPException(503, "Há outros PDFs sendo lidos. Tente em um minuto.") from erro
    return DocumentoSaida.de(documento, extraido.paginas_sem_texto)


@router.get("")
def rota_listar(usuario: Logado, sessao: Banco) -> list[DocumentoSaida]:
    documentos = sessao.scalars(
        select(Documento)
        .where(Documento.usuario_id == usuario.id)
        .order_by(Documento.enviado_em.desc())
    )
    return [DocumentoSaida.de(d) for d in documentos]


@router.get("/{documento_id}/busca")
def rota_buscar_trechos(
    documento_id: int,
    usuario: Logado,
    sessao: Banco,
    motor: Motor,
    agora: Agora,
    freios: Freios,
    topico: Annotated[str, Query(min_length=1, max_length=200)],
    k: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[TrechoSaida]:
    if not freios.busca.permitir(str(usuario.id), agora):
        raise muitos_pedidos("Muitas buscas seguidas. Espere um pouco e tente de novo.")
    documento = _documento_do_usuario(sessao, usuario, documento_id)
    return [
        TrechoSaida(id=t.id, pagina=t.pagina, texto=t.texto, similaridade=round(nota, 4))
        for t, nota in motor.buscar(sessao, documento, topico, k)
    ]


@router.post("/{documento_id}/gerar", status_code=status.HTTP_201_CREATED)
def rota_gerar_cartoes(
    documento_id: int,
    dados: DadosGeracao,
    usuario: Logado,
    sessao: Banco,
    motor: Motor,
    cliente: LLM,
) -> GeracaoSaida:
    """Gera rascunhos com o LLM, só a partir dos trechos do documento (RF08)."""
    documento = _documento_do_usuario(sessao, usuario, documento_id)
    try:
        r = gerar_rascunhos(sessao, documento, motor, cliente, dados.topico, dados.quantidade)
    except ErroGeracao as erro:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(erro)) from erro
    return GeracaoSaida(
        rascunhos=[CartaoSaida.de(c) for c in r.rascunhos], descartados=r.descartados
    )


def _documento_do_usuario(sessao, usuario, documento_id: int) -> Documento:
    documento = sessao.get(Documento, documento_id)
    if documento is None or documento.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Documento não encontrado.")
    return documento
