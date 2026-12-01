import SwiftUI

/// Responder os itens de uma etapa, um por vez, com correção na hora.
struct JogoEtapaView: View {
    let etapaId: Int

    @Environment(Estado.self) private var estado
    @Environment(\.dismiss) private var fechar
    @State private var inicio: InicioEtapa?
    @State private var posicao = 0
    @State private var acertos = 0
    @State private var escolha: String?
    @State private var textoLacuna = ""
    @State private var correcao: Correcao?
    @State private var enviando = false
    @State private var erro: String?
    @State private var resultado: ResultadoEtapa?
    @FocusState private var focoLacuna: Bool

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                if let erro { Faixa(texto: erro) }
                if let resultado {
                    ResultadoEtapaView(resultado: resultado) { fechar() }
                } else if let inicio, posicao < inicio.itens.count {
                    ProgressView(value: Double(posicao), total: Double(inicio.itens.count))
                    Text("Acerte \(inicio.acertosParaPassar) de \(inicio.itens.count) para liberar a próxima etapa")
                        .font(.caption)
                        .foregroundStyle(Tema.suave)
                    ScrollView { itemAtual(inicio.itens[posicao]) }
                    rodape(inicio.itens[posicao])
                } else {
                    Spacer()
                    ProgressView()
                    Spacer()
                }
            }
            .padding(16)
            .background(Tema.fundo)
            .navigationTitle(inicio?.titulo ?? "")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if resultado == nil {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Sair") { Task { await finalizar() } }
                    }
                }
            }
            .task { await iniciar() }
        }
    }

    // MARK: - Item

    private func itemAtual(_ item: ItemJogo) -> some View {
        VStack(alignment: .leading, spacing: 16) {
            Text(item.tipo.rotulo.uppercased()).font(.caption.weight(.bold)).foregroundStyle(Tema.suave)
            enunciado(item)
            switch item.tipo {
            case .multipla:
                ForEach(Array((item.alternativas ?? []).enumerated()), id: \.offset) { i, alt in
                    alternativa(alt, valor: String(i))
                }
            case .vf:
                alternativa("Verdadeiro", valor: "V")
                alternativa("Falso", valor: "F")
            case .lacuna:
                TextField("Sua resposta", text: $textoLacuna)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .focused($focoLacuna)
                    .submitLabel(.done)
                    .onSubmit { Task { await responder(item, textoLacuna) } }
                    .disabled(correcao != nil)
                    .padding(14)
                    .background(Tema.cartao, in: RoundedRectangle(cornerRadius: 14))
                    .overlay(RoundedRectangle(cornerRadius: 14).stroke(corLacuna, lineWidth: 2))
            }
            if let correcao { painelCorrecao(correcao) }
        }
        .caixa()
    }

    /// Mostra o "___" da lacuna como um espaço destacado.
    private func enunciado(_ item: ItemJogo) -> Text {
        let partes = item.enunciado.components(separatedBy: marcaLacuna)
        guard item.tipo == .lacuna, partes.count == 2 else {
            return Text(item.enunciado).font(.title3.weight(.semibold))
        }
        let preenchido = correcao?.gabaritoTexto ?? "______"
        return (Text(partes[0]) + Text(preenchido).foregroundColor(Tema.roxo).underline() + Text(partes[1]))
            .font(.title3.weight(.semibold))
    }

    private func alternativa(_ texto: String, valor: String) -> some View {
        let item = inicio!.itens[posicao]
        var fundo = Tema.cartao
        var borda = Tema.linha
        if let correcao {
            if valor == correcao.gabarito {
                fundo = Tema.verdeClaro
                borda = Tema.verde
            } else if valor == escolha {
                fundo = Tema.vermelhoClaro
                borda = Tema.vermelho
            }
        }
        return Button {
            Task { await responder(item, valor) }
        } label: {
            Text(texto)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(14)
                .foregroundStyle(Tema.texto)
                .background(fundo, in: RoundedRectangle(cornerRadius: 14))
                .overlay(RoundedRectangle(cornerRadius: 14).stroke(borda, lineWidth: 2))
        }
        .disabled(correcao != nil || enviando)
    }

    private var corLacuna: Color {
        guard let correcao else { return Tema.linha }
        return correcao.correta ? Tema.verde : Tema.vermelho
    }

    private func painelCorrecao(_ c: Correcao) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 10) {
                MioloView(humor: c.correta ? .comemorando : .confuso, tamanho: 52)
                VStack(alignment: .leading, spacing: 2) {
                    Text(c.correta ? "Acertou!" : "Não foi dessa vez")
                        .font(.headline)
                        .foregroundStyle(c.correta ? Tema.verde : Tema.vermelho)
                    if !c.correta {
                        Text("Resposta certa: \(c.gabaritoTexto)").font(.subheadline.weight(.semibold))
                    }
                }
            }
            TrechoOrigem(trecho: c.trecho)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(c.correta ? Tema.verdeClaro : Tema.vermelhoClaro, in: RoundedRectangle(cornerRadius: 14))
    }

    @ViewBuilder
    private func rodape(_ item: ItemJogo) -> some View {
        if correcao != nil {
            Button(posicao + 1 < (inicio?.itens.count ?? 0) ? "Próximo" : "Ver resultado") {
                Task { await avancar() }
            }
            .buttonStyle(BotaoPrincipal())
        } else if item.tipo == .lacuna {
            Button("Responder") { Task { await responder(item, textoLacuna) } }
                .buttonStyle(BotaoPrincipal())
                .disabled(textoLacuna.trimmingCharacters(in: .whitespaces).isEmpty || enviando)
        }
    }

    // MARK: - API

    private func iniciar() async {
        do {
            inicio = try await estado.api.json("POST", "/api/etapas/\(etapaId)/iniciar")
            focoLacuna = inicio?.itens.first?.tipo == .lacuna
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func responder(_ item: ItemJogo, _ resposta: String) async {
        guard let inicio, correcao == nil, !enviando else { return }
        let resposta = resposta.trimmingCharacters(in: .whitespaces)
        guard !resposta.isEmpty else { return }
        enviando = true
        defer { enviando = false }
        escolha = resposta
        do {
            let c: Correcao = try await estado.api.json(
                "POST", "/api/tentativas/\(inicio.tentativaId)/responder",
                ["item_id": item.id, "resposta": resposta]
            )
            if c.correta { acertos += 1 }
            withAnimation { correcao = c }
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func avancar() async {
        guard let inicio else { return }
        if posicao + 1 >= inicio.itens.count {
            await finalizar()
            return
        }
        correcao = nil
        escolha = nil
        textoLacuna = ""
        posicao += 1
        focoLacuna = inicio.itens[posicao].tipo == .lacuna
    }

    private func finalizar() async {
        guard let inicio else {
            fechar()
            return
        }
        do {
            resultado = try await estado.api.json("POST", "/api/tentativas/\(inicio.tentativaId)/finalizar")
            await estado.atualizarUsuario()
        } catch {
            fechar()
        }
    }
}

struct ResultadoEtapaView: View {
    let resultado: ResultadoEtapa
    let voltar: () -> Void

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                MioloView(humor: resultado.passou ? .comemorando : .confuso, tamanho: 110)
                    .padding(.top, 30)
                Text(resultado.passou ? "Etapa concluída!" : "Quase lá!")
                    .font(.title.bold())
                Text("Você acertou \(resultado.acertos) de \(resultado.total).")
                    .font(.title3)
                if !resultado.passou {
                    Text("Precisa de \(resultado.acertosParaPassar) acertos para liberar a próxima. Tente de novo quando quiser.")
                        .multilineTextAlignment(.center)
                        .foregroundStyle(Tema.suave)
                }
                if resultado.xpGanho > 0 {
                    Text("+\(resultado.xpGanho) XP")
                        .font(.title2.bold())
                        .foregroundStyle(Color(hex: 0xD99A12))
                } else if resultado.passou && !resultado.primeiraConclusao {
                    Text("Você já tinha concluído esta etapa: o treino não dá XP de novo.")
                        .font(.subheadline)
                        .multilineTextAlignment(.center)
                        .foregroundStyle(Tema.suave)
                }
                if resultado.subiuDeNivel {
                    Label("Subiu para o nível \(resultado.nivel)!", systemImage: "star.fill")
                        .foregroundStyle(Tema.roxo)
                        .font(.headline)
                }
                ForEach(resultado.novasConquistas) { c in
                    Label("\(c.titulo): \(c.descricao)", systemImage: "trophy.fill")
                        .foregroundStyle(Color(hex: 0xD99A12))
                        .caixa()
                }
                Button("Voltar para a trilha", action: voltar).buttonStyle(BotaoPrincipal())
            }
        }
    }
}
