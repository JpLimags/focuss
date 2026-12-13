from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from focuss.api.dependencias import (
    CHAVE_LOGIN,
    Agora,
    Banco,
    Endereco,
    Freios,
    Logado,
    Motor,
    muitos_pedidos,
)
from focuss.api.esquemas import (
    DadosCadastro,
    DadosEsqueci,
    DadosExclusao,
    DadosLogin,
    DadosPreferencias,
    DadosRedefinir,
    ResumoExclusao,
    UsuarioSaida,
)
from focuss.dados.modelos import Usuario
from focuss.servicos import sessoes
from focuss.servicos.contas import (
    EmailJaCadastrado,
    ErroCadastro,
    autenticar,
    cadastrar,
    definir_modo_foco,
    excluir_conta,
    normalizar_email,
)
from focuss.servicos.email import texto_redefinicao
from focuss.servicos.progresso import resumo_para_exclusao
from focuss.servicos.senha import pedir_redefinicao, redefinir_senha

router = APIRouter(prefix="/api", tags=["contas"])


@router.post("/cadastro", status_code=status.HTTP_201_CREATED)
def rota_cadastro(
    dados: DadosCadastro,
    request: Request,
    sessao: Banco,
    agora: Agora,
    ip: Endereco,
    freios: Freios,
) -> UsuarioSaida:
    if freios.email_repetido.estourou(ip, agora) or freios.cadastro.estourou(ip, agora):
        raise muitos_pedidos("Muitos cadastros seguidos nesta rede. Tente de novo mais tarde.")
    try:
        usuario = cadastrar(sessao, dados.nome, dados.email, dados.senha)
    except ErroCadastro as erro:
        if isinstance(erro, EmailJaCadastrado):
            freios.email_repetido.registrar(ip, agora)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    freios.cadastro.registrar(ip, agora)
    _entrar(request, sessao, usuario, agora)
    return UsuarioSaida.de(usuario)


@router.post("/login")
def rota_login(
    dados: DadosLogin,
    request: Request,
    sessao: Banco,
    agora: Agora,
    ip: Endereco,
    freios: Freios,
) -> UsuarioSaida:
    # Por e-mail e endereço: quem erra de propósito não tranca a conta do dono em outra rede.
    chave = f"{normalizar_email(dados.email)}|{ip}"
    if freios.senha_errada.estourou(chave, agora) or freios.senha_errada_no_endereco.estourou(
        ip, agora
    ):
        raise muitos_pedidos("Muitas tentativas de entrar. Espere 5 minutos e tente de novo.")
    usuario = autenticar(sessao, dados.email, dados.senha)
    if usuario is None:
        freios.senha_errada.registrar(chave, agora)
        freios.senha_errada_no_endereco.registrar(ip, agora)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    freios.senha_errada.limpar(chave)
    _entrar(request, sessao, usuario, agora)
    return UsuarioSaida.de(usuario)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def rota_logout(request: Request, sessao: Banco) -> None:
    if codigo := request.session.get(CHAVE_LOGIN):
        sessoes.encerrar(sessao, codigo)  # uma cópia do cookie também deixa de valer
    request.session.clear()


@router.post("/senha/esqueci", status_code=status.HTTP_202_ACCEPTED)
def rota_esqueci_senha(
    dados: DadosEsqueci,
    request: Request,
    tarefas: BackgroundTasks,
    sessao: Banco,
    agora: Agora,
    ip: Endereco,
    freios: Freios,
) -> dict[str, str]:
    """Envia o link de redefinição (RF02). A resposta é igual com ou sem conta no e-mail."""
    if not freios.esqueci.permitir(ip, agora):
        raise muitos_pedidos("Muitos pedidos de senha nova. Tente de novo mais tarde.")
    pedido = pedir_redefinicao(sessao, dados.email, agora)
    if pedido is not None:
        sessao.commit()  # o token precisa estar gravado antes de o e-mail sair
        usuario, token = pedido
        link = f"{request.app.state.url_base}/#/redefinir/{token}"
        tarefas.add_task(
            request.app.state.carteiro.enviar,
            usuario.email,
            "Focuss: redefinir sua senha",
            texto_redefinicao(usuario.nome, link),
        )
    return {
        "mensagem": "Se houver uma conta com esse e-mail, enviamos um link para criar uma "
        "senha nova. Confira também a caixa de spam."
    }


@router.post("/senha/redefinir", status_code=status.HTTP_204_NO_CONTENT)
def rota_redefinir_senha(dados: DadosRedefinir, request: Request, sessao: Banco, agora: Agora):
    try:
        redefinir_senha(sessao, dados.token, dados.senha, agora)
    except ErroCadastro as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    request.session.clear()


@router.get("/eu")
def rota_eu(usuario: Logado) -> UsuarioSaida:
    return UsuarioSaida.de(usuario)


@router.patch("/eu")
def rota_preferencias(dados: DadosPreferencias, usuario: Logado) -> UsuarioSaida:
    """Liga ou desliga o modo foco (RF34)."""
    return UsuarioSaida.de(definir_modo_foco(usuario, dados.modo_foco))


@router.get("/eu/exclusao")
def rota_resumo_exclusao(usuario: Logado, sessao: Banco) -> ResumoExclusao:
    """O que será apagado, para a tela de confirmação (RF03)."""
    return ResumoExclusao(**resumo_para_exclusao(sessao, usuario))


@router.post("/eu/excluir", status_code=status.HTTP_204_NO_CONTENT)
def rota_excluir_conta(
    dados: DadosExclusao,
    request: Request,
    usuario: Logado,
    sessao: Banco,
    motor: Motor,
    agora: Agora,
    freios: Freios,
) -> None:
    """Apaga a conta, os dados no banco e os índices FAISS de cada documento (RF03)."""
    chave = f"excluir|{usuario.id}"
    if freios.senha_errada.estourou(chave, agora):
        raise muitos_pedidos("Muitas senhas erradas. Espere 5 minutos e tente de novo.")
    try:
        documentos = excluir_conta(sessao, usuario, dados.senha)
    except ErroCadastro as erro:
        freios.senha_errada.registrar(chave, agora)
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(erro)) from erro
    sessao.commit()  # só apaga os índices depois que o banco confirmou a exclusão
    for documento_id in documentos:
        motor.remover(documento_id)
    request.session.clear()


def _entrar(request: Request, sessao: Banco, usuario: Usuario, agora: Agora) -> None:
    request.session.clear()
    request.session[CHAVE_LOGIN] = sessoes.abrir(sessao, usuario, agora)
