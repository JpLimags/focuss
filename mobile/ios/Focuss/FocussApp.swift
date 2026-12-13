import SwiftUI

@main
struct FocussApp: App {
    @State private var estado = Estado()
    /// Ajustes > Aparência: "auto" (segue o iPhone), "claro" ou "escuro". Salvo no aparelho.
    @AppStorage("focuss_tema") private var tema = "auto"

    var body: some Scene {
        WindowGroup {
            RaizView()
                .environment(estado)
                .tint(Tema.roxo)
                .preferredColorScheme(tema == "claro" ? .light : tema == "escuro" ? .dark : nil)
        }
    }
}

struct RaizView: View {
    @Environment(Estado.self) private var estado
    @State private var aberturaTerminou = false

    var body: some View {
        Group {
            if estado.carregando || !aberturaTerminou {
                AberturaView(conectando: estado.carregando) { aberturaTerminou = true }
                    .transition(.opacity)
            } else if estado.usuario == nil {
                EntrarView()
            } else {
                AbasView()
            }
        }
        .animation(.easeOut(duration: 0.35), value: aberturaTerminou)
        .task { await estado.iniciar() }
    }
}

struct AbasView: View {
    var body: some View {
        TabView {
            HojeView()
                .tabItem { Label("Hoje", systemImage: "sun.max.fill") }
            TrilhaView()
                .tabItem { Label("Trilha", systemImage: "map.fill") }
            MateriaisView()
                .tabItem { Label("Materiais", systemImage: "doc.text.fill") }
            ProgressoView()
                .tabItem { Label("Progresso", systemImage: "chart.bar.fill") }
            AjustesView()
                .tabItem { Label("Ajustes", systemImage: "gearshape.fill") }
        }
    }
}
