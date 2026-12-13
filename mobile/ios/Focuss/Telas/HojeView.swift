import SwiftUI

/// Tela inicial: o que fazer hoje (W02).
struct HojeView: View {
    @Environment(Estado.self) private var estado
    @State private var hoje: Hoje?
    @State private var missoes: [Missao] = []
    @State private var trilhas: [Trilha] = []
    @State private var erro: String?
    @State private var revisando = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if let erro { Faixa(texto: erro) }
                    if let hoje {
                        fichas(hoje)
                        recado(hoje)
                        revisao(hoje)
                        if let par = proximaEtapa {
                            proximaTrilha(par.trilha, par.etapa)
                        }
                        if !missoes.isEmpty { listaMissoes }
                    } else if erro == nil {
                        ProgressView().frame(maxWidth: .infinity).padding(.top, 60)
                    }
                }
                .padding(16)
            }
            .background(Tema.fundo)
            .navigationTitle("Oi, \(estado.usuario?.primeiroNome ?? "")")
            .refreshable { await carregar() }
            .task { await carregar() }
            .fullScreenCover(isPresented: $revisando, onDismiss: { Task { await carregar() } }) {
                RevisaoView()
            }
        }
    }

    private var proximaEtapa: (trilha: Trilha, etapa: Etapa)? {
        for trilha in trilhas {
            if let etapa = trilha.proxima { return (trilha: trilha, etapa: etapa) }
        }
        return nil
    }

    /// O Miolo fala o que fazer agora (mesmos recados do site).
    private func recado(_ h: Hoje) -> some View {
        let minutos = max(1, Int((Double(h.pendentes) * 1.2).rounded()))
        if h.pendentes > 0 {
            return MioloFala(
                humor: .feliz,
                texto: "Bora? \(plural(h.pendentes, "cartão te espera", "cartões te esperam")). Uns \(minutos) min e pronto."
            )
        }
        if proximaEtapa != nil {
            return MioloFala(humor: .feliz, texto: "Fila de cartões zerada! Que tal uma etapa da trilha?")
        }
        return MioloFala(humor: .dormindo, texto: "Tudo em dia. Vou tirar um cochilo até a próxima revisão.")
    }

    private func fichas(_ h: Hoje) -> some View {
        HStack(spacing: 10) {
            Label("Nível \(h.nivel)", systemImage: "star.fill")
                .foregroundStyle(Tema.roxo)
            Label("\(h.xpTotal) XP", systemImage: "sparkles")
                .foregroundStyle(Color(hex: 0xD99A12))
            Label(plural(h.sequencia, "dia", "dias"), systemImage: "flame.fill")
                .foregroundStyle(Color(hex: 0xC2560C))
        }
        .font(.subheadline.weight(.semibold))
    }

    private func revisao(_ h: Hoje) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Revisão de hoje").font(.headline)
            if h.pendentes > 0 {
                Text("\(plural(h.pendentes, "cartão", "cartões")) esperando por você. "
                    + "Leva uns \(max(1, Int((Double(h.pendentes) * 1.2).rounded()))) min.")
                    .foregroundStyle(Tema.suave)
                Button("Começar sessão") { revisando = true }
                    .buttonStyle(BotaoPrincipal())
            } else {
                Text("Nada para revisar agora. Bom trabalho!")
                    .foregroundStyle(Tema.suave)
            }
            if h.rascunhos > 0 {
                NavigationLink {
                    RascunhosView()
                } label: {
                    Label("\(plural(h.rascunhos, "rascunho", "rascunhos")) para aprovar",
                          systemImage: "tray.full")
                        .font(.subheadline.weight(.semibold))
                }
            }
        }
        .caixa()
    }

    private func proximaTrilha(_ trilha: Trilha, _ etapa: Etapa) -> some View {
        NavigationLink {
            EtapaView(etapa: etapa, nomeArquivo: trilha.nomeArquivo)
        } label: {
            VStack(alignment: .leading, spacing: 6) {
                Text("Trilha de conhecimento").font(.headline).foregroundStyle(Tema.texto)
                Text(trilha.nomeArquivo).font(.subheadline).foregroundStyle(Tema.suave)
                Text("Próxima: \(etapa.titulo)")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Tema.roxo)
                ProgressView(value: Double(trilha.concluidas), total: Double(max(1, trilha.etapas.count)))
            }
            .caixa()
        }
    }

    private var listaMissoes: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Missões de hoje").font(.headline)
            ForEach(missoes) { m in
                HStack {
                    Image(systemName: m.concluida ? "checkmark.circle.fill" : "circle")
                        .foregroundStyle(m.concluida ? Tema.verde : Tema.suave)
                    Text(m.titulo)
                    Spacer()
                    Text("\(min(m.progresso, m.meta))/\(m.meta)")
                        .foregroundStyle(Tema.suave)
                        .monospacedDigit()
                }
            }
        }
        .caixa()
    }

    private func carregar() async {
        do {
            async let h: Hoje = estado.api.json("GET", "/api/hoje")
            async let m: [Missao] = estado.api.json("GET", "/api/missoes")
            async let t: [Trilha] = estado.api.json("GET", "/api/trilha")
            let resultado = try await (h, m, t)
            hoje = resultado.0
            missoes = resultado.1
            trilhas = resultado.2
            erro = nil
            await estado.atualizarUsuario()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}
