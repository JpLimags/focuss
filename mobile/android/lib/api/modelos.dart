// Espelham os esquemas de src/focuss/api/esquemas.py.

typedef Json = Map<String, dynamic>;

List<T> _lista<T>(dynamic valor, T Function(Json) criar) =>
    (valor as List? ?? const []).map((e) => criar(e as Json)).toList();

class Usuario {
  Usuario.fromJson(Json j)
      : id = j['id'] as int,
        nome = j['nome'] as String,
        email = j['email'] as String,
        modoFoco = j['modo_foco'] as bool,
        nivel = j['nivel'] as int,
        xpTotal = j['xp_total'] as int,
        sequencia = j['sequencia'] as int;

  final int id;
  final String nome;
  final String email;
  final bool modoFoco;
  final int nivel;
  final int xpTotal;
  final int sequencia;

  String get primeiroNome => nome.trim().split(' ').first;
}

class Hoje {
  Hoje.fromJson(Json j)
      : pendentes = j['pendentes'] as int,
        rascunhos = j['rascunhos'] as int,
        nivel = j['nivel'] as int,
        xpTotal = j['xp_total'] as int,
        sequencia = j['sequencia'] as int;

  final int pendentes;
  final int rascunhos;
  final int nivel;
  final int xpTotal;
  final int sequencia;
}

class Trecho {
  Trecho.fromJson(Json j)
      : id = j['id'] as int,
        pagina = j['pagina'] as int,
        texto = j['texto'] as String;

  final int id;
  final int pagina;
  final String texto;
}

class Cartao {
  Cartao.fromJson(Json j)
      : id = j['id'] as int,
        documentoId = j['documento_id'] as int,
        pergunta = j['pergunta'] as String,
        resposta = j['resposta'] as String,
        status = j['status'] as String,
        trecho = Trecho.fromJson(j['trecho'] as Json);

  final int id;
  final int documentoId;
  final String pergunta;
  final String resposta;
  final String status;
  final Trecho trecho;
}

class Conquista {
  Conquista.fromJson(Json j)
      : codigo = j['codigo'] as String,
        titulo = j['titulo'] as String,
        descricao = j['descricao'] as String,
        obtida = j['obtida'] as bool;

  final String codigo;
  final String titulo;
  final String descricao;
  final bool obtida;
}

class RespostaCartao {
  RespostaCartao.fromJson(Json j)
      : xpGanho = j['xp_ganho'] as int,
        sugerirPausa = j['sugerir_pausa'] as bool,
        novasConquistas = _lista(j['novas_conquistas'], Conquista.fromJson);

  final int xpGanho;
  final bool sugerirPausa;
  final List<Conquista> novasConquistas;
}

class Resumo {
  Resumo.fromJson(Json j)
      : respondidos = j['respondidos'] as int,
        acertos = j['acertos'] as int,
        xpGanho = j['xp_ganho'] as int,
        minutos = j['minutos'] as int,
        restantes = j['restantes'] as int,
        mensagem = j['mensagem'] as String;

  final int respondidos;
  final int acertos;
  final int xpGanho;
  final int minutos;
  final int restantes;
  final String mensagem;
}

class Documento {
  Documento.fromJson(Json j)
      : id = j['id'] as int,
        nomeArquivo = j['nome_arquivo'] as String,
        numPaginas = j['num_paginas'] as int,
        numTrechos = j['num_trechos'] as int,
        paginasSemTexto = (j['paginas_sem_texto'] as List? ?? const []).cast<int>();

  final int id;
  final String nomeArquivo;
  final int numPaginas;
  final int numTrechos;
  final List<int> paginasSemTexto;
}

class Missao {
  Missao.fromJson(Json j)
      : titulo = j['titulo'] as String,
        meta = j['meta'] as int,
        progresso = j['progresso'] as int,
        concluida = j['concluida'] as bool;

  final String titulo;
  final int meta;
  final int progresso;
  final bool concluida;
}

class DiaAtividade {
  DiaAtividade.fromJson(Json j)
      : data = j['data'] as String,
        xp = j['xp'] as int;

  final String data;
  final int xp;
}

class Progresso {
  Progresso.fromJson(Json j)
      : nivel = j['nivel'] as int,
        xpTotal = j['xp_total'] as int,
        xpNoNivel = j['xp_no_nivel'] as int,
        xpParaProximoNivel = j['xp_para_proximo_nivel'] as int,
        sequencia = j['sequencia'] as int,
        cartoesAprovados = j['cartoes_aprovados'] as int,
        cartoesDominados = j['cartoes_dominados'] as int,
        revisoes = j['revisoes'] as int,
        conquistas = _lista(j['conquistas'], Conquista.fromJson),
        atividade = _lista(j['atividade'], DiaAtividade.fromJson);

  final int nivel;
  final int xpTotal;
  final int xpNoNivel;
  final int xpParaProximoNivel;
  final int sequencia;
  final int cartoesAprovados;
  final int cartoesDominados;
  final int revisoes;
  final List<Conquista> conquistas;
  final List<DiaAtividade> atividade;

  double get fracaoDoNivel => xpParaProximoNivel > 0 ? xpNoNivel / xpParaProximoNivel : 0;
}

class ResumoExclusao {
  ResumoExclusao.fromJson(Json j)
      : documentos = j['documentos'] as int,
        cartoes = j['cartoes'] as int,
        revisoes = j['revisoes'] as int,
        xpTotal = j['xp_total'] as int,
        conquistas = j['conquistas'] as int;

  final int documentos;
  final int cartoes;
  final int revisoes;
  final int xpTotal;
  final int conquistas;
}

// ---------- trilha de conhecimento ----------

enum TipoItem {
  multipla('Múltipla escolha'),
  vf('Verdadeiro ou falso'),
  lacuna('Complete a lacuna');

  const TipoItem(this.rotulo);
  final String rotulo;

  static TipoItem de(String nome) => TipoItem.values.byName(nome);
}

/// A lacuna vem como "___" no enunciado.
const marcaLacuna = '___';

class Etapa {
  Etapa.fromJson(Json j)
      : id = j['id'] as int,
        ordem = j['ordem'] as int,
        titulo = j['titulo'] as String,
        liberada = j['liberada'] as bool,
        concluida = j['concluida'] as bool,
        itensAprovados = j['itens_aprovados'] as int,
        rascunhos = j['rascunhos'] as int,
        melhorAcertos = j['melhor_acertos'] as int?,
        melhorTotal = j['melhor_total'] as int?;

  final int id;
  final int ordem;
  final String titulo;
  final bool liberada;
  final bool concluida;
  final int itensAprovados;
  final int rascunhos;
  final int? melhorAcertos;
  final int? melhorTotal;
}

class Trilha {
  Trilha.fromJson(Json j)
      : documentoId = j['documento_id'] as int,
        nomeArquivo = j['nome_arquivo'] as String,
        etapas = _lista(j['etapas'], Etapa.fromJson);

  final int documentoId;
  final String nomeArquivo;
  final List<Etapa> etapas;

  /// Primeira etapa liberada e ainda não concluída.
  Etapa? get proxima {
    for (final e in etapas) {
      if (e.liberada && !e.concluida) return e;
    }
    return null;
  }

  int get concluidas => etapas.where((e) => e.concluida).length;
}

class Item {
  Item.fromJson(Json j)
      : id = j['id'] as int,
        tipo = TipoItem.de(j['tipo'] as String),
        enunciado = j['enunciado'] as String,
        alternativas = (j['alternativas'] as List?)?.cast<String>(),
        gabarito = j['gabarito'] as String,
        gabaritoTexto = j['gabarito_texto'] as String,
        aprovado = j['aprovado'] as bool,
        trecho = Trecho.fromJson(j['trecho'] as Json);

  final int id;
  final TipoItem tipo;
  final String enunciado;
  final List<String>? alternativas;
  final String gabarito;
  final String gabaritoTexto;
  final bool aprovado;
  final Trecho trecho;
}

class ItemJogo {
  ItemJogo.fromJson(Json j)
      : id = j['id'] as int,
        tipo = TipoItem.de(j['tipo'] as String),
        enunciado = j['enunciado'] as String,
        alternativas = (j['alternativas'] as List?)?.cast<String>();

  final int id;
  final TipoItem tipo;
  final String enunciado;
  final List<String>? alternativas;
}

class InicioEtapa {
  InicioEtapa.fromJson(Json j)
      : tentativaId = j['tentativa_id'] as int,
        titulo = j['titulo'] as String,
        acertosParaPassar = j['acertos_para_passar'] as int,
        itens = _lista(j['itens'], ItemJogo.fromJson);

  final int tentativaId;
  final String titulo;
  final int acertosParaPassar;
  final List<ItemJogo> itens;
}

class Correcao {
  Correcao.fromJson(Json j)
      : correta = j['correta'] as bool,
        gabarito = j['gabarito'] as String,
        gabaritoTexto = j['gabarito_texto'] as String,
        trecho = Trecho.fromJson(j['trecho'] as Json);

  final bool correta;
  final String gabarito;
  final String gabaritoTexto;
  final Trecho trecho;
}

class ResultadoEtapa {
  ResultadoEtapa.fromJson(Json j)
      : acertos = j['acertos'] as int,
        total = j['total'] as int,
        passou = j['passou'] as bool,
        acertosParaPassar = j['acertos_para_passar'] as int,
        xpGanho = j['xp_ganho'] as int,
        primeiraConclusao = j['primeira_conclusao'] as bool,
        nivel = j['nivel'] as int,
        subiuDeNivel = j['subiu_de_nivel'] as bool,
        novasConquistas = _lista(j['novas_conquistas'], Conquista.fromJson);

  final int acertos;
  final int total;
  final bool passou;
  final int acertosParaPassar;
  final int xpGanho;
  final bool primeiraConclusao;
  final int nivel;
  final bool subiuDeNivel;
  final List<Conquista> novasConquistas;
}

/// Resultado de uma geração com IA (cartões ou itens).
class Geracao {
  Geracao.fromJson(Json j)
      : novos = (j['rascunhos'] as List).length,
        descartados = j['descartados'] as int;

  final int novos;
  final int descartados;
}

String plural(int n, String um, String varios) => '$n ${n == 1 ? um : varios}';
