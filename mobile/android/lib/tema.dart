import 'package:material_ui/material_ui.dart';

import 'api/modelos.dart';

/// Cores do site (src/focuss/web/estilo.css).
abstract final class Cores {
  static const roxo = Color(0xFF5B3DF5);
  static const amarelo = Color(0xFFFFC23D);
  static const ouro = Color(0xFFD99A12);
  static const laranja = Color(0xFFFF9A3C);
  static const laranjaTexto = Color(0xFFC2560C);
  static const verde = Color(0xFF2FB56B);
  static const vermelho = Color(0xFFF06A5B);
}

ThemeData _tema(Brightness brilho) {
  final escuro = brilho == Brightness.dark;
  final cores = ColorScheme.fromSeed(
    seedColor: Cores.roxo,
    brightness: brilho,
    primary: escuro ? const Color(0xFF8B5CF6) : Cores.roxo,
    surface: escuro ? const Color(0xFF1C1B3A) : Colors.white,
    onSurface: escuro ? const Color(0xFFF1F0FF) : const Color(0xFF1B1A3A),
    onSurfaceVariant: escuro ? const Color(0xFFA9A7C9) : const Color(0xFF6B6A86),
    outlineVariant: escuro ? const Color(0xFF2B2A55) : const Color(0xFFE7E5F5),
  );
  final formaBotao = WidgetStatePropertyAll<OutlinedBorder>(const StadiumBorder());
  const alturaBotao = WidgetStatePropertyAll<Size>(Size.fromHeight(50));
  return ThemeData(
    useMaterial3: true,
    colorScheme: cores,
    scaffoldBackgroundColor: escuro ? const Color(0xFF0F0E22) : const Color(0xFFF3F2FB),
    filledButtonTheme: FilledButtonThemeData(
      style: ButtonStyle(shape: formaBotao, minimumSize: alturaBotao),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: cores.surface,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: BorderSide(color: cores.outlineVariant),
      ),
    ),
  );
}

final temaClaro = _tema(Brightness.light);
final temaEscuro = _tema(Brightness.dark);

/// Caixa arredondada, como os .cartao do site.
class Caixa extends StatelessWidget {
  const Caixa({super.key, required this.child, this.cor});

  final Widget child;
  final Color? cor;

  @override
  Widget build(BuildContext context) {
    final cores = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: cor ?? cores.surface,
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: cores.outlineVariant),
      ),
      child: child,
    );
  }
}

/// Faixa de aviso (erro ou sucesso).
class Faixa extends StatelessWidget {
  const Faixa(this.texto, {super.key, this.erro = true});

  final String texto;
  final bool erro;

  @override
  Widget build(BuildContext context) {
    final cor = erro ? Cores.vermelho : Cores.verde;
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: cor.withValues(alpha: 0.15),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Text(texto, style: TextStyle(color: Color.lerp(cor, Colors.black, 0.3))),
    );
  }
}

/// Trecho do PDF de onde veio o cartão ou o item (sempre à mão, RF08).
class TrechoOrigem extends StatefulWidget {
  const TrechoOrigem(this.trecho, {super.key});

  final Trecho trecho;

  @override
  State<TrechoOrigem> createState() => _TrechoOrigemState();
}

class _TrechoOrigemState extends State<TrechoOrigem> {
  bool _aberto = false;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        InkWell(
          onTap: () => setState(() => _aberto = !_aberto),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Row(
              children: [
                Icon(Icons.find_in_page, size: 18, color: tema.colorScheme.primary),
                const SizedBox(width: 6),
                Text(
                  'Ver no material · página ${widget.trecho.pagina}',
                  style: TextStyle(
                    color: tema.colorScheme.primary,
                    fontWeight: FontWeight.w600,
                    fontSize: 13,
                  ),
                ),
                Icon(_aberto ? Icons.expand_less : Icons.expand_more,
                    size: 18, color: tema.colorScheme.primary),
              ],
            ),
          ),
        ),
        if (_aberto)
          Text(
            widget.trecho.texto,
            style: TextStyle(fontSize: 13, color: tema.colorScheme.onSurfaceVariant),
          ),
      ],
    );
  }
}

/// Rótulo pequeno em maiúsculas ("PERGUNTA", "MÚLTIPLA ESCOLHA").
class Rotulo extends StatelessWidget {
  const Rotulo(this.texto, {super.key});

  final String texto;

  @override
  Widget build(BuildContext context) => Text(
        texto.toUpperCase(),
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.5,
          color: Theme.of(context).colorScheme.onSurfaceVariant,
        ),
      );
}

/// Texto secundário (cinza).
class Suave extends StatelessWidget {
  const Suave(this.texto, {super.key, this.tamanho = 14, this.centro = false});

  final String texto;
  final double tamanho;
  final bool centro;

  @override
  Widget build(BuildContext context) => Text(
        texto,
        textAlign: centro ? TextAlign.center : null,
        style: TextStyle(fontSize: tamanho, color: Theme.of(context).colorScheme.onSurfaceVariant),
      );
}

const titulo = TextStyle(fontSize: 17, fontWeight: FontWeight.w700);

/// Spinner dentro de botão.
const girando = SizedBox(
  width: 20,
  height: 20,
  child: CircularProgressIndicator(strokeWidth: 2.5),
);

/// Lista com puxar-para-atualizar e espaçamento padrão.
class ListaTela extends StatelessWidget {
  const ListaTela({super.key, required this.aoAtualizar, required this.filhos});

  final Future<void> Function() aoAtualizar;
  final List<Widget> filhos;

  @override
  Widget build(BuildContext context) => RefreshIndicator(
        onRefresh: aoAtualizar,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            for (final f in filhos) ...[f, const SizedBox(height: 14)],
          ],
        ),
      );
}

const carregandoCentro = Padding(
  padding: EdgeInsets.only(top: 60),
  child: Center(child: CircularProgressIndicator()),
);
