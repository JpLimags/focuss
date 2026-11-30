import SwiftUI

@main
struct FocussApp: App {
    @State private var estado = Estado()

    var body: some Scene {
        WindowGroup {
            RaizView()
                .environment(estado)
                .tint(Tema.roxo)
        }
    }
}

struct RaizView: View {
    @Environment(Estado.self) private var estado

    var body: some View {
        Group {
            if estado.carregando {
                ProgressView()
            } else if estado.usuario == nil {
                EntrarView()
            } else {
                AbasView()
            }
        }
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
