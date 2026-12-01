import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../tema.dart';

/// Nível, sequência, atividade dos últimos 28 dias e conquistas (W05).
class ProgressoTela extends StatefulWidget {
  const ProgressoTela({super.key});

  @override
  State<ProgressoTela> createState() => _ProgressoTelaState();
}

class _ProgressoTelaState extends State<ProgressoTela> {
  Progresso? _progresso;
  String? _erro;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  Future<void> _carregar() async {
    try {
      final p = Progresso.fromJson(await estado.api.json('GET', '/api/progresso'));
      if (mounted) setState(() => _progresso = p);
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = _progresso;
    return Scaffold(
      appBar: AppBar(title: const Text('Progresso')),
      body: ListaTela(
        aoAtualizar: _carregar,
        filhos: [
          if (_erro != null) Faixa(_erro!),
          if (p == null && _erro == null) carregandoCentro,
          if (p != null) ...[_nivel(p), _numeros(p), _atividade(p), _conquistas(p)],
        ],
      ),
    );
  }

  Widget _nivel(Progresso p) => Caixa(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Expanded(
                child: Text('Nível ${p.nivel}',
                    style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w800)),
              ),
              const Icon(Icons.local_fire_department, color: Cores.laranjaTexto),
              Text(plural(p.sequencia, 'dia', 'dias'),
                  style: const TextStyle(color: Cores.laranjaTexto, fontWeight: FontWeight.w700)),
            ]),
            const SizedBox(height: 10),
            LinearProgressIndicator(
                value: p.fracaoDoNivel, minHeight: 10, borderRadius: BorderRadius.circular(5)),
            const SizedBox(height: 8),
            Suave(
              '${p.xpNoNivel} / ${p.xpParaProximoNivel} XP · faltam '
              '${p.xpParaProximoNivel - p.xpNoNivel} para o nível ${p.nivel + 1}',
              tamanho: 12,
            ),
            const Suave('Seu nível nunca diminui, mesmo se você faltar um dia.', tamanho: 12),
          ],
        ),
      );

  // Linhas com altura do conteúdo: uma grade de proporção fixa estoura com fonte maior.
  Widget _numeros(Progresso p) => Column(
        children: [
          Row(children: [
            _numero('${p.xpTotal}', 'XP total'),
            const SizedBox(width: 10),
            _numero('${p.revisoes}', 'revisões'),
          ]),
          const SizedBox(height: 10),
          Row(children: [
            _numero('${p.cartoesAprovados}', 'cartões'),
            const SizedBox(width: 10),
            _numero('${p.cartoesDominados}', 'dominados'),
          ]),
        ],
      );

  Widget _numero(String valor, String rotulo) => Expanded(child: _caixaNumero(valor, rotulo));

  Widget _caixaNumero(String valor, String rotulo) => Caixa(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(valor, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
            Suave(rotulo, tamanho: 12),
          ],
        ),
      );

  /// 4 semanas, uma coluna por dia da semana, do mais antigo para hoje.
  Widget _atividade(Progresso p) {
    final cores = Theme.of(context).colorScheme;
    final maximo = max(1, p.atividade.fold<int>(0, (m, d) => max(m, d.xp)));
    return Caixa(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Últimas 4 semanas', style: titulo),
          const SizedBox(height: 10),
          GridView.count(
            crossAxisCount: 7,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 6,
            crossAxisSpacing: 6,
            children: [
              for (final d in p.atividade)
                Tooltip(
                  message: '${d.data}: ${d.xp} XP',
                  child: Container(
                    decoration: BoxDecoration(
                      color: d.xp == 0
                          ? cores.outlineVariant
                          : cores.primary.withValues(alpha: 0.3 + 0.7 * d.xp / maximo),
                      borderRadius: BorderRadius.circular(6),
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _conquistas(Progresso p) => Caixa(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Conquistas', style: titulo),
            for (final c in p.conquistas)
              Opacity(
                opacity: c.obtida ? 1 : 0.55,
                child: ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(c.obtida ? Icons.emoji_events : Icons.emoji_events_outlined,
                      color: c.obtida ? Cores.ouro : null),
                  title: Text(c.titulo, style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text(c.descricao),
                ),
              ),
          ],
        ),
      );
}
