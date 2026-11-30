import SwiftUI

/// Lista das trilhas: um caminho de etapas por material.
struct TrilhaView: View {
    @Environment(Estado.self) private var estado
    @State private var trilhas: [Trilha]?
    @State private var erro: String?
    @State private var montando: Int?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if let erro { Faixa(texto: erro) }
                    if let trilhas {
                        if trilhas.isEmpty {
                            Text("Envie um material na aba Materiais para montar sua primeira trilha.")
                                .foregroundStyle(Tema.suave)
                                .caixa()
                        }
                        ForEach(trilhas) { trilha in
                            bloco(trilha)
                        }
                    } else if erro == nil {
                        ProgressView().frame(maxWidth: .infinity).padding(.top, 60)
                    }
                }
                .padding(16)
            }
            .background(Tema.fundo)
            .navigationTitle("Trilha")
            .refreshable { await carregar() }
            .task { await carregar() }
        }
    }

    private func bloco(_ trilha: Trilha) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(trilha.nomeArquivo).font(.headline).lineLimit(2)
                Spacer()
                if !trilha.etapas.isEmpty {
                    Text("\(trilha.concluidas)/\(trilha.etapas.count)")
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(Tema.suave)
                        .monospacedDigit()
                }
            }
            if trilha.etapas.isEmpty {
                Text("Divida o material em etapas curtas, na ordem do conteúdo.")
                    .font(.subheadline)
                    .foregroundStyle(Tema.suave)
                Button {
                    Task { await montar(trilha) }
                } label: {
                    if montando == trilha.documentoId { ProgressView() } else { Text("Montar trilha") }
                }
                .buttonStyle(BotaoClaro())
                .disabled(montando != nil)
            } else {
                ForEach(trilha.etapas) { etapa in
                    linha(etapa, nomeArquivo: trilha.nomeArquivo)
                }
            }
        }
        .caixa()
    }

    @ViewBuilder
    private func linha(_ etapa: Etapa, nomeArquivo: String) -> some View {
        let conteudo = HStack(spacing: 12) {
            ZStack {
                Circle()
                    .fill(etapa.concluida ? Tema.verde : etapa.liberada ? Tema.roxo : Tema.linha)
                    .frame(width: 36, height: 36)
                Image(systemName: etapa.concluida ? "checkmark" : etapa.liberada ? "play.fill" : "lock.fill")
                    .font(.footnote.weight(.bold))
                    .foregroundStyle(etapa.liberada || etapa.concluida ? .white : Tema.suave)
            }
            VStack(alignment: .leading, spacing: 2) {
                Text(etapa.titulo)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(etapa.liberada ? Tema.texto : Tema.suave)
                Text(detalhe(etapa)).font(.caption).foregroundStyle(Tema.suave)
            }
            Spacer()
            if etapa.liberada {
                Image(systemName: "chevron.right").foregroundStyle(Tema.suave)
            }
        }
        if etapa.liberada {
            NavigationLink {
                EtapaView(etapa: etapa, nomeArquivo: nomeArquivo)
            } label: {
                conteudo
            }
        } else {
            conteudo
        }
    }

    private func detalhe(_ etapa: Etapa) -> String {
        if !etapa.liberada { return "Conclua a etapa anterior para liberar" }
        if let a = etapa.melhorAcertos, let t = etapa.melhorTotal {
            return "Melhor resultado: \(a) de \(t)"
        }
        if etapa.itensAprovados > 0 { return plural(etapa.itensAprovados, "item pronto", "itens prontos") }
        if etapa.rascunhos > 0 { return plural(etapa.rascunhos, "rascunho para aprovar", "rascunhos para aprovar") }
        return "Ainda sem itens"
    }

    private func carregar() async {
        do {
            trilhas = try await estado.api.json("GET", "/api/trilha")
            erro = nil
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func montar(_ trilha: Trilha) async {
        montando = trilha.documentoId
        defer { montando = nil }
        do {
            let _: Trilha = try await estado.api.json("POST", "/api/documentos/\(trilha.documentoId)/trilha")
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}

/// Uma etapa: gerar e aprovar itens, depois jogar.
struct EtapaView: View {
    let etapa: Etapa
    let nomeArquivo: String

    @Environment(Estado.self) private var estado
    @State private var itens: [Item]?
    @State private var erro: String?
    @State private var aviso: String?
    @State private var gerando = false
    @State private var jogando = false

    private let minimoParaJogar = 3

    private var aprovados: Int { itens?.filter(\.aprovado).count ?? 0 }
    private var rascunhos: [Item] { itens?.filter { !$0.aprovado } ?? [] }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let erro { Faixa(texto: erro) }
                if let aviso { Faixa(texto: aviso, erro: false) }

                VStack(alignment: .leading, spacing: 10) {
                    Text(nomeArquivo).font(.subheadline).foregroundStyle(Tema.suave)
                    Text(plural(aprovados, "item aprovado", "itens aprovados")).font(.headline)
                    if aprovados >= minimoParaJogar {
                        Button("Começar etapa") { jogando = true }
                            .buttonStyle(BotaoPrincipal())
                    } else {
                        Text("Aprove pelo menos \(minimoParaJogar) itens para começar.")
                            .font(.subheadline)
                            .foregroundStyle(Tema.suave)
                    }
                    Button {
                        Task { await gerar() }
                    } label: {
                        if gerando {
                            HStack { ProgressView(); Text("Gerando… pode levar um minuto") }
                        } else {
                            Text("Gerar itens com IA")
                        }
                    }
                    .buttonStyle(BotaoClaro())
                    .disabled(gerando)
                }
                .caixa()

                if !rascunhos.isEmpty {
                    HStack {
                        Text("Rascunhos").font(.headline)
                        Spacer()
                        Button("Aprovar todos") { Task { await aprovarTodos() } }
                            .font(.subheadline.weight(.semibold))
                    }
                    ForEach(rascunhos) { item in
                        ItemRevisaoView(item: item) {
                            Task { await aprovar(item) }
                        } excluir: {
                            Task { await excluir(item) }
                        }
                    }
                }

                let prontos = itens?.filter(\.aprovado) ?? []
                if !prontos.isEmpty {
                    Text("Aprovados").font(.headline)
                    ForEach(prontos) { item in
                        ItemRevisaoView(item: item, aprovar: nil) {
                            Task { await excluir(item) }
                        }
                    }
                }
            }
            .padding(16)
        }
        .background(Tema.fundo)
        .navigationTitle(etapa.titulo)
        .navigationBarTitleDisplayMode(.inline)
        .task { await carregar() }
        .fullScreenCover(isPresented: $jogando, onDismiss: { Task { await carregar() } }) {
            JogoEtapaView(etapaId: etapa.id)
        }
    }

    private func carregar() async {
        do {
            itens = try await estado.api.json("GET", "/api/etapas/\(etapa.id)/itens")
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func gerar() async {
        gerando = true
        erro = nil
        aviso = nil
        defer { gerando = false }
        do {
            let r: GeracaoItens = try await estado.api.json(
                "POST", "/api/etapas/\(etapa.id)/gerar", ["quantidade": 6]
            )
            var texto = "\(plural(r.rascunhos.count, "rascunho novo", "rascunhos novos")). Confira antes de aprovar."
            if r.descartados > 0 {
                texto += " \(plural(r.descartados, "item foi descartado", "itens foram descartados")) por não seguir o material."
            }
            aviso = texto
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func aprovarTodos() async {
        do {
            try await estado.api.semResposta("POST", "/api/etapas/\(etapa.id)/aprovar-todos")
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func aprovar(_ item: Item) async {
        do {
            let _: Item = try await estado.api.json("POST", "/api/itens/\(item.id)/aprovar")
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func excluir(_ item: Item) async {
        do {
            try await estado.api.semResposta("DELETE", "/api/itens/\(item.id)")
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}

/// Item com gabarito, para o aluno conferir antes de aprovar.
struct ItemRevisaoView: View {
    let item: Item
    let aprovar: (() -> Void)?
    let excluir: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(item.tipo.rotulo.uppercased()).font(.caption.weight(.bold)).foregroundStyle(Tema.suave)
            Text(item.enunciado).font(.body.weight(.semibold))
            if let alternativas = item.alternativas {
                ForEach(Array(alternativas.enumerated()), id: \.offset) { i, alt in
                    let certa = String(i) == item.gabarito
                    Label(alt, systemImage: certa ? "checkmark.circle.fill" : "circle")
                        .foregroundStyle(certa ? Tema.verde : Tema.texto)
                        .font(.subheadline)
                }
            } else {
                Text("Resposta: \(item.gabaritoTexto)")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Tema.verde)
            }
            TrechoOrigem(trecho: item.trecho)
            HStack {
                if let aprovar {
                    Button("Aprovar", action: aprovar).buttonStyle(BotaoPrincipal(cor: Tema.verde))
                }
                Button("Excluir", role: .destructive, action: excluir).buttonStyle(BotaoClaro())
            }
        }
        .caixa()
    }
}
