import 'package:material_ui/material_ui.dart';

import 'api/cliente.dart';
import 'estado.dart';
import 'tema.dart';
import 'telas/ajustes.dart';
import 'telas/entrar.dart';
import 'telas/hoje.dart';
import 'telas/materiais.dart';
import 'telas/progresso.dart';
import 'telas/trilha.dart';

/// Endereço da API. No emulador Android, 10.0.2.2 é o computador.
/// Em um celular de verdade: flutter run --dart-define=FOCUSS_API_URL=http://192.168.0.10:8000
const urlApi = String.fromEnvironment('FOCUSS_API_URL', defaultValue: 'http://10.0.2.2:8000');

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  estado = Estado(Cliente(base: Uri.parse(urlApi), armazem: ArmazemPreferencias()));
  estado.iniciar();
  runApp(const FocussApp());
}

class FocussApp extends StatelessWidget {
  const FocussApp({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: estado,
        builder: (context, _) => MaterialApp(
          title: 'Focuss',
          debugShowCheckedModeBanner: false,
          theme: temaClaro,
          darkTheme: temaEscuro,
          themeMode: estado.tema,
          home: ListenableBuilder(
            listenable: estado,
            builder: (context, _) {
              if (estado.carregando) {
                return const Scaffold(body: Center(child: CircularProgressIndicator()));
              }
              return estado.usuario == null ? const EntrarTela() : const Abas();
            },
          ),
        ),
      );
}

class Abas extends StatefulWidget {
  const Abas({super.key});

  @override
  State<Abas> createState() => _AbasState();
}

class _AbasState extends State<Abas> {
  int _aba = 0;

  // Cada troca de aba recria a tela, que busca os dados de novo (XP, etapas etc. em dia).
  static const _telas = [HojeTela(), TrilhaTela(), MateriaisTela(), ProgressoTela(), AjustesTela()];

  @override
  Widget build(BuildContext context) => Scaffold(
        body: _telas[_aba],
        bottomNavigationBar: NavigationBar(
          selectedIndex: _aba,
          onDestinationSelected: (i) => setState(() => _aba = i),
          destinations: const [
            NavigationDestination(icon: Icon(Icons.wb_sunny_outlined), label: 'Hoje'),
            NavigationDestination(icon: Icon(Icons.map_outlined), label: 'Trilha'),
            NavigationDestination(icon: Icon(Icons.description_outlined), label: 'Materiais'),
            NavigationDestination(icon: Icon(Icons.bar_chart), label: 'Progresso'),
            NavigationDestination(icon: Icon(Icons.settings_outlined), label: 'Ajustes'),
          ],
        ),
      );
}
