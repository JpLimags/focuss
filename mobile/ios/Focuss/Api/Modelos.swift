import Foundation

// Espelham os esquemas de src/focuss/api/esquemas.py (snake_case vira camelCase no decoder).

struct Usuario: Decodable, Equatable {
    let id: Int
    let nome: String
    let email: String
    var modoFoco: Bool
    let nivel: Int
    let xpTotal: Int
    let sequencia: Int

    var primeiroNome: String { nome.split(separator: " ").first.map(String.init) ?? nome }
}

struct Hoje: Decodable {
    let pendentes: Int
    let rascunhos: Int
    let nivel: Int
    let xpTotal: Int
    let sequencia: Int
    let modoFoco: Bool
}

struct Trecho: Decodable, Hashable {
    let id: Int
    let pagina: Int
    let texto: String
}

struct Cartao: Decodable, Identifiable, Hashable {
    let id: Int
    let documentoId: Int
    let pergunta: String
    let resposta: String
    let status: String
    let proximaRevisao: String?
    let trecho: Trecho
}

struct Conquista: Decodable, Identifiable, Hashable {
    let codigo: String
    let titulo: String
    let descricao: String
    let obtida: Bool
    var id: String { codigo }
}

struct RespostaCartao: Decodable {
    let xpGanho: Int
    let contou: Bool
    let xpTotal: Int
    let nivel: Int
    let subiuDeNivel: Bool
    let sequencia: Int
    let sugerirPausa: Bool
    let novasConquistas: [Conquista]
}

struct Resumo: Decodable, Hashable {
    let respondidos: Int
    let acertos: Int
    let xpGanho: Int
    let minutos: Int
    let restantes: Int
    let sugerirPausa: Bool
    let mensagem: String
}

struct Documento: Decodable, Identifiable, Hashable {
    let id: Int
    let nomeArquivo: String
    let numPaginas: Int
    let numTrechos: Int
    let paginasSemTexto: [Int]
}

struct GeracaoCartoes: Decodable {
    let rascunhos: [Cartao]
    let descartados: Int
}

struct Missao: Decodable, Identifiable {
    let codigo: String
    let titulo: String
    let meta: Int
    let progresso: Int
    let concluida: Bool
    var id: String { codigo }
}

struct DiaAtividade: Decodable, Hashable {
    let data: String
    let xp: Int
}

struct Progresso: Decodable {
    let nivel: Int
    let xpTotal: Int
    let xpNoNivel: Int
    let xpParaProximoNivel: Int
    let sequencia: Int
    let descansoDisponivel: Bool
    let documentos: Int
    let cartoesAprovados: Int
    let cartoesDominados: Int
    let revisoes: Int
    let conquistas: [Conquista]
    let atividade: [DiaAtividade]

    var fracaoDoNivel: Double {
        xpParaProximoNivel > 0 ? Double(xpNoNivel) / Double(xpParaProximoNivel) : 0
    }
}

struct ResumoExclusao: Decodable {
    let documentos: Int
    let cartoes: Int
    let revisoes: Int
    let xpTotal: Int
    let conquistas: Int
}

// MARK: - Trilha de conhecimento

enum TipoItem: String, Decodable {
    case multipla
    case vf
    case lacuna

    var rotulo: String {
        switch self {
        case .multipla: "Múltipla escolha"
        case .vf: "Verdadeiro ou falso"
        case .lacuna: "Complete a lacuna"
        }
    }
}

struct Etapa: Decodable, Identifiable, Hashable {
    let id: Int
    let ordem: Int
    let titulo: String
    let liberada: Bool
    let concluida: Bool
    let itensAprovados: Int
    let rascunhos: Int
    let melhorAcertos: Int?
    let melhorTotal: Int?
}

struct Trilha: Decodable, Identifiable {
    let documentoId: Int
    let nomeArquivo: String
    let etapas: [Etapa]
    var id: Int { documentoId }

    /// Primeira etapa liberada e ainda não concluída.
    var proxima: Etapa? { etapas.first { $0.liberada && !$0.concluida } }
    var concluidas: Int { etapas.filter(\.concluida).count }
}

struct Item: Decodable, Identifiable {
    let id: Int
    let etapaId: Int
    let tipo: TipoItem
    let enunciado: String
    let alternativas: [String]?
    let gabarito: String
    let gabaritoTexto: String
    let aprovado: Bool
    let trecho: Trecho
}

struct ItemJogo: Decodable, Identifiable {
    let id: Int
    let tipo: TipoItem
    let enunciado: String
    let alternativas: [String]?
}

struct InicioEtapa: Decodable {
    let tentativaId: Int
    let etapaId: Int
    let titulo: String
    let acertosParaPassar: Int
    let itens: [ItemJogo]
}

struct GeracaoItens: Decodable {
    let rascunhos: [Item]
    let descartados: Int
}

struct Correcao: Decodable {
    let correta: Bool
    let gabarito: String
    let gabaritoTexto: String
    let trecho: Trecho
}

struct ResultadoEtapa: Decodable {
    let acertos: Int
    let total: Int
    let passou: Bool
    let acertosParaPassar: Int
    let xpGanho: Int
    let primeiraConclusao: Bool
    let xpTotal: Int
    let nivel: Int
    let subiuDeNivel: Bool
    let sequencia: Int
    let proximaEtapaId: Int?
    let novasConquistas: [Conquista]
}

/// A lacuna vem como "___" no enunciado.
let marcaLacuna = "___"
