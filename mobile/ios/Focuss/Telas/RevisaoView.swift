import SwiftUI

/// Sessão de revisão: um cartão por vez, quatro botões (W03).
struct RevisaoView: View {
    @Environment(Estado.self) private var estado
    @Environment(\.dismiss) private var fechar
    @State private var fila: [Cartao] = []
    @State private var posicao = 0
    @State private var mostrandoResposta = false
    @State private var carregando = true
    @State private var enviando = false
    @State private var erro: String?
    @State private var xpPulo: Int?
    @State private var sugerirPausa = false
    @State private var resumo: Resumo?
    @State private var conquistas: [Conquista] = []

    private struct BotaoResposta: Identifiable {
        let nome: String
        let rotulo: String
        let cor: Color
        var id: String { nome }
    }

    private let botoes = [
        BotaoResposta(nome: "ERREI", rotulo: "Errei", cor: Tema.vermelho),
        BotaoResposta(nome: "DIFICIL", rotulo: "Difícil", cor: Tema.laranja),
        BotaoResposta(nome: "BOM", rotulo: "Bom", cor: Tema.roxo),
        BotaoResposta(nome: "FACIL", rotulo: "Fácil", cor: Tema.verde),
    ]

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                if let erro { Faixa(texto: erro) }
                if let resumo {
                    ResumoSessaoView(resumo: resumo, conquistas: conquistas) { fechar() }
                } else if carregando {
                    Spacer()
                    ProgressView()
                    Spacer()
                } else if posicao < fila.count {
                    cartaoAtual(fila[posicao])
                } else {
                    Spacer()
                    Text("Fim da fila!").font(.title2.bold())
                    ProgressView()
                    Spacer()
                }
            }
            .padding(16)
            .background(Tema.fundo)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if resumo == nil {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Pausar") { Task { await terminar("pausar") } }
                    }
                    ToolbarItem(placement: .principal) {
                        if !fila.isEmpty {
                            Text("\(min(posicao + 1, fila.count)) de \(fila.count)").monospacedDigit()
                        }
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Encerrar") { Task { await terminar("encerrar") } }
                    }
                }
            }
            .alert("Que tal uma pausa?", isPresented: $sugerirPausa) {
                Button("Pausar agora") { Task { await terminar("pausar") } }
                Button("Continuar", role: .cancel) {}
            } message: {
                Text("Você já está estudando há um tempo. Uma pausa curta ajuda a lembrar melhor.")
            }
            .task { await iniciar() }
        }
    }

    private func cartaoAtual(_ cartao: Cartao) -> some View {
        VStack(spacing: 16) {
            ProgressView(value: Double(posicao), total: Double(fila.count))
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Text("PERGUNTA").font(.caption.weight(.bold)).foregroundStyle(Tema.suave)
                    Text(cartao.pergunta).font(.title3.weight(.semibold))
                    if mostrandoResposta {
                        Divider()
                        Text("RESPOSTA").font(.caption.weight(.bold)).foregroundStyle(Tema.suave)
                        Text(cartao.resposta)
                        TrechoOrigem(trecho: cartao.trecho)
                    }
                }
                .caixa()
                .overlay(alignment: .topTrailing) {
                    if let xpPulo, estado.usuario?.modoFoco != true {
                        Text("+\(xpPulo) XP")
                            .font(.headline)
                            .foregroundStyle(Color(hex: 0xD99A12))
                            .padding(10)
                            .transition(.move(edge: .bottom).combined(with: .opacity))
                    }
                }
            }
            if mostrandoResposta {
                LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 10) {
                    ForEach(botoes) { b in
                        Button(b.rotulo) { Task { await responder(cartao, b.nome) } }
                            .buttonStyle(BotaoPrincipal(cor: b.cor))
                            .disabled(enviando)
                    }
                }
            } else {
                Button("Mostrar resposta") { mostrandoResposta = true }
                    .buttonStyle(BotaoPrincipal())
            }
        }
    }

    private func iniciar() async {
        do {
            fila = try await estado.api.json("POST", "/api/sessao/iniciar")
        } catch {
            erro = estado.mensagem(error)
        }
        carregando = false
        if fila.isEmpty && erro == nil { fechar() }
    }

    private func responder(_ cartao: Cartao, _ botao: String) async {
        enviando = true
        defer { enviando = false }
        do {
            let r: RespostaCartao = try await estado.api.json(
                "POST", "/api/cartoes/\(cartao.id)/responder", ["botao": botao]
            )
            conquistas += r.novasConquistas
            if r.xpGanho > 0 {
                withAnimation { xpPulo = r.xpGanho }
                try? await Task.sleep(for: .milliseconds(600))
                withAnimation { xpPulo = nil }
            }
            mostrandoResposta = false
            posicao += 1
            if posicao >= fila.count {
                await terminar("encerrar")
            } else if r.sugerirPausa {
                sugerirPausa = true
            }
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func terminar(_ acao: String) async {
        do {
            resumo = try await estado.api.json("POST", "/api/sessao/\(acao)")
        } catch {
            fechar()  // sem sessão aberta no servidor: só sai
        }
    }
}

struct ResumoSessaoView: View {
    let resumo: Resumo
    let conquistas: [Conquista]
    let voltar: () -> Void

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                Image(systemName: "checkmark.seal.fill")
                    .font(.system(size: 56))
                    .foregroundStyle(Tema.verde)
                    .padding(.top, 30)
                Text(resumo.mensagem).font(.title3.bold()).multilineTextAlignment(.center)
                HStack(spacing: 10) {
                    numero("\(resumo.respondidos)", "respondidos")
                    numero("\(resumo.acertos)", "acertos")
                    numero("+\(resumo.xpGanho)", "XP")
                    numero("\(resumo.minutos)", "min")
                }
                if resumo.restantes > 0 {
                    Text("Ainda \(plural(resumo.restantes, "cartão fica", "cartões ficam")) para hoje.")
                        .foregroundStyle(Tema.suave)
                }
                ForEach(conquistas) { c in
                    Label("\(c.titulo): \(c.descricao)", systemImage: "trophy.fill")
                        .foregroundStyle(Color(hex: 0xD99A12))
                        .caixa()
                }
                Button("Voltar", action: voltar).buttonStyle(BotaoPrincipal())
            }
        }
    }

    private func numero(_ valor: String, _ rotulo: String) -> some View {
        VStack {
            Text(valor).font(.title2.bold()).monospacedDigit()
            Text(rotulo).font(.caption).foregroundStyle(Tema.suave)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
        .background(Tema.cartao, in: RoundedRectangle(cornerRadius: 16))
    }
}
