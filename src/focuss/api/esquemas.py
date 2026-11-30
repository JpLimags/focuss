"""Formatos de entrada e saída da API (validados pelo Pydantic)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from focuss.dados.modelos import Documento, Flashcard, Usuario

NomeBotao = Literal["ERREI", "DIFICIL", "BOM", "FACIL"]


class DadosCadastro(BaseModel):
    nome: str
    email: str
    senha: str


class DadosLogin(BaseModel):
    email: str
    senha: str


class DadosEsqueci(BaseModel):
    email: str = Field(max_length=254)


class DadosRedefinir(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    senha: str


class UsuarioSaida(BaseModel):
    id: int
    nome: str
    email: str
    modo_foco: bool
    nivel: int
    xp_total: int
    sequencia: int

    @classmethod
    def de(cls, usuario: Usuario) -> "UsuarioSaida":
        perfil = usuario.perfil
        return cls(
            id=usuario.id,
            nome=usuario.nome,
            email=usuario.email,
            modo_foco=usuario.modo_foco,
            nivel=perfil.nivel if perfil else 1,
            xp_total=perfil.xp_total if perfil else 0,
            sequencia=perfil.sequencia if perfil else 0,
        )


class DocumentoSaida(BaseModel):
    id: int
    nome_arquivo: str
    num_paginas: int
    num_trechos: int
    paginas_sem_texto: list[int] = []

    @classmethod
    def de(cls, documento: Documento, paginas_sem_texto: list[int] | None = None):
        return cls(
            id=documento.id,
            nome_arquivo=documento.nome_arquivo,
            num_paginas=documento.num_paginas,
            num_trechos=len(documento.trechos),
            paginas_sem_texto=paginas_sem_texto or [],
        )


class TrechoSaida(BaseModel):
    id: int
    pagina: int
    texto: str
    similaridade: float | None = None


class DadosCartao(BaseModel):
    pergunta: str = Field(max_length=500)
    resposta: str = Field(max_length=1000)


class CartaoSaida(BaseModel):
    id: int
    documento_id: int
    pergunta: str
    resposta: str
    status: str
    proxima_revisao: date | None
    trecho: TrechoSaida  # trecho de origem sempre visível (RF08, sessão de revisão)

    @classmethod
    def de(cls, cartao: Flashcard) -> "CartaoSaida":
        t = cartao.trecho
        return cls(
            id=cartao.id,
            documento_id=cartao.documento_id,
            pergunta=cartao.pergunta,
            resposta=cartao.resposta,
            status=cartao.status.value,
            proxima_revisao=cartao.agendamento.proxima_revisao if cartao.agendamento else None,
            trecho=TrechoSaida(id=t.id, pagina=t.pagina, texto=t.texto),
        )


class HojeSaida(BaseModel):
    pendentes: int
    rascunhos: int
    nivel: int
    xp_total: int
    sequencia: int
    modo_foco: bool


class DadosResposta(BaseModel):
    botao: NomeBotao


class RespostaSaida(BaseModel):
    xp_ganho: int
    contou: bool
    proxima_revisao: date
    xp_total: int
    nivel: int
    subiu_de_nivel: bool
    sequencia: int
    sugerir_pausa: bool
    novas_conquistas: list["ConquistaSaida"] = []


class ResumoSaida(BaseModel):
    respondidos: int
    acertos: int
    xp_ganho: int
    minutos: int
    restantes: int
    sugerir_pausa: bool
    mensagem: str


class DadosGeracao(BaseModel):
    topico: str | None = Field(default=None, max_length=200)
    quantidade: int = Field(default=5, ge=1, le=10)


class GeracaoSaida(BaseModel):
    rascunhos: list[CartaoSaida]
    descartados: int  # cartões do LLM recusados (fora do material, repetidos ou inválidos)


class DadosPreferencias(BaseModel):
    modo_foco: bool


class DadosExclusao(BaseModel):
    senha: str


class ResumoExclusao(BaseModel):
    """O que some junto com a conta; a tela mostra isto antes de pedir a senha."""

    documentos: int
    cartoes: int
    revisoes: int
    xp_total: int
    conquistas: int


class ConquistaSaida(BaseModel):
    codigo: str
    titulo: str
    descricao: str
    obtida: bool
    obtida_em: datetime | None = None


class MissaoSaida(BaseModel):
    codigo: str
    titulo: str
    meta: int
    progresso: int
    concluida: bool


class DiaAtividade(BaseModel):
    data: date
    xp: int


class ProgressoSaida(BaseModel):
    nivel: int
    xp_total: int
    xp_no_nivel: int
    xp_para_proximo_nivel: int
    sequencia: int
    descanso_disponivel: bool
    documentos: int
    cartoes_aprovados: int
    cartoes_dominados: int
    revisoes: int
    conquistas: list[ConquistaSaida]
    atividade: list[DiaAtividade]  # últimos 28 dias, do mais antigo para hoje


# ---------- trilha de conhecimento ----------

TipoItemNome = Literal["multipla", "vf", "lacuna"]


class EtapaSaida(BaseModel):
    id: int
    ordem: int
    titulo: str
    liberada: bool
    concluida: bool
    itens_aprovados: int
    rascunhos: int
    melhor_acertos: int | None
    melhor_total: int | None


class TrilhaSaida(BaseModel):
    documento_id: int
    nome_arquivo: str
    etapas: list[EtapaSaida]  # vazia: trilha ainda não montada


class ItemSaida(BaseModel):
    """Item completo, com gabarito: usado na tela de aprovar rascunhos."""

    id: int
    etapa_id: int
    tipo: TipoItemNome
    enunciado: str
    alternativas: list[str] | None
    gabarito: str
    gabarito_texto: str
    aprovado: bool
    trecho: TrechoSaida


class ItemJogo(BaseModel):
    """Item enquanto o aluno responde: sem gabarito."""

    id: int
    tipo: TipoItemNome
    enunciado: str
    alternativas: list[str] | None


class InicioEtapaSaida(BaseModel):
    tentativa_id: int
    etapa_id: int
    titulo: str
    acertos_para_passar: int
    itens: list[ItemJogo]


class DadosGeracaoItens(BaseModel):
    quantidade: int = Field(default=6, ge=1, le=10)


class GeracaoItensSaida(BaseModel):
    rascunhos: list[ItemSaida]
    descartados: int


class DadosRespostaItem(BaseModel):
    item_id: int
    resposta: str = Field(max_length=200)


class CorrecaoSaida(BaseModel):
    correta: bool
    gabarito: str
    gabarito_texto: str
    trecho: TrechoSaida


class ResultadoEtapaSaida(BaseModel):
    acertos: int
    total: int
    passou: bool
    acertos_para_passar: int
    xp_ganho: int
    primeira_conclusao: bool
    xp_total: int
    nivel: int
    subiu_de_nivel: bool
    sequencia: int
    proxima_etapa_id: int | None
    novas_conquistas: list[ConquistaSaida] = []


RespostaSaida.model_rebuild()  # resolve a referência a ConquistaSaida, definida depois
