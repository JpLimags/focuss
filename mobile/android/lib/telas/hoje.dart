import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../miolo.dart';
import '../tema.dart';
import 'materiais.dart';
import 'revisao.dart';
import 'trilha.dart';

/// Tela inicial: o que fazer hoje (W02).
class HojeTela extends StatefulWidget {
  const HojeTela({super.key});

  @override
  State<HojeTela> createState() => _HojeTelaState();
}

class _HojeTelaState extends State<HojeTela> {
  Hoje? _hoje;
  List<Missao> _missoes = [];
  List<Trilha> _trilhas = [];
  String? _erro;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  Future<void> _carregar() async {
    try {
      final r = await Future.wait([
        estado.api.json('GET', '/api/hoje'),
        estado.api.json('GET', '/api/missoes'),
        estado.api.json('GET', '/api/trilha'),
      ]);
      if (!mounted) return;
      setState(() {
        _hoje = Hoje.fromJson(r[0] as Json);
        _missoes = (r[1] as List).map((e) => Missao.fromJson(e as Json)).toList();
        _trilhas = (r[2] as List).map((e) => Trilha.fromJson(e as Json)).toList();
        _erro = null;
      });
      estado.atualizarUsuario();
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _abrir(Widget tela, {bool cheia = false}) async {
    await Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => tela,
      fullscreenDialog: cheia,
    ));
    _carregar();
  }

  @override
  Widget build(BuildContext context) {
    final hoje = _hoje;
    return Scaffold(
      appBar: AppBar(title: Text('Oi, ${estado.usuario?.primeiroNome ?? ''}')),
      body: ListaTela(
        aoAtualizar: _carregar,
        filhos: [
          if (_erro != null) Faixa(_erro!),
          if (hoje == null && _erro == null) carregandoCentro,
          if (hoje != null) ...[
            _fichas(hoje),
            _recado(hoje),
            _revisao(hoje),
            ?_proximaTrilha(),
            if (_missoes.isNotEmpty) _listaMissoes(),
          ],
        ],
      ),
    );
  }

  /// O Miolo fala o que fazer agora (mesmos recados do site).
  Widget _recado(Hoje h) {
    final minutos = (h.pendentes * 1.2).round().clamp(1, 999);
    final temEtapa = _trilhas.any((t) => t.proxima != null);
    final (humor, texto) = h.pendentes > 0
        ? (Humor.feliz,
            'Bora? ${plural(h.pendentes, 'cartão te espera', 'cartões te esperam')}. '
                'Uns $minutos min e pronto.')
        : temEtapa
            ? (Humor.feliz, 'Fila de cartões zerada! Que tal uma etapa da trilha?')
            : (Humor.dormindo, 'Tudo em dia. Vou tirar um cochilo até a próxima revisão.');
    return MioloFala(humor: humor, texto: texto);
  }

  Widget _fichas(Hoje h) => Wrap(
        spacing: 16,
        runSpacing: 8,
        children: [
          _ficha(Icons.star, 'Nível ${h.nivel}', Theme.of(context).colorScheme.primary),
          _ficha(Icons.auto_awesome, '${h.xpTotal} XP', Cores.ouro),
          _ficha(Icons.local_fire_department, plural(h.sequencia, 'dia', 'dias'), Cores.laranjaTexto),
        ],
      );

  Widget _ficha(IconData icone, String texto, Color cor) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icone, color: cor, size: 20),
          const SizedBox(width: 4),
          Text(texto, style: TextStyle(color: cor, fontWeight: FontWeight.w700)),
        ],
      );

  Widget _revisao(Hoje h) {
    final minutos = (h.pendentes * 1.2).round().clamp(1, 999);
    return Caixa(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Revisão de hoje', style: titulo),
          const SizedBox(height: 8),
          if (h.pendentes > 0) ...[
            Suave('${plural(h.pendentes, 'cartão', 'cartões')} esperando por você. '
                'Leva uns $minutos min.'),
            const SizedBox(height: 12),
            FilledButton(
              onPressed: () => _abrir(const RevisaoTela(), cheia: true),
              child: const Text('Começar sessão'),
            ),
          ] else
            const Suave('Nada para revisar agora. Bom trabalho!'),
          if (h.rascunhos > 0)
            TextButton.icon(
              onPressed: () => _abrir(const RascunhosTela()),
              icon: const Icon(Icons.inbox),
              label: Text('${plural(h.rascunhos, 'rascunho', 'rascunhos')} para aprovar'),
            ),
        ],
      ),
    );
  }

  Widget? _proximaTrilha() {
    for (final trilha in _trilhas) {
      final etapa = trilha.proxima;
      if (etapa == null) continue;
      return InkWell(
        borderRadius: BorderRadius.circular(22),
        onTap: () => _abrir(EtapaTela(etapa: etapa, nomeArquivo: trilha.nomeArquivo)),
        child: Caixa(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('Trilha de conhecimento', style: titulo),
              Suave(trilha.nomeArquivo),
              const SizedBox(height: 6),
              Text('Próxima: ${etapa.titulo}',
                  style: TextStyle(
                      color: Theme.of(context).colorScheme.primary, fontWeight: FontWeight.w700)),
              const SizedBox(height: 8),
              LinearProgressIndicator(
                value: trilha.etapas.isEmpty ? 0 : trilha.concluidas / trilha.etapas.length,
                borderRadius: BorderRadius.circular(4),
              ),
            ],
          ),
        ),
      );
    }
    return null;
  }

  Widget _listaMissoes() => Caixa(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Missões de hoje', style: titulo),
            const SizedBox(height: 8),
            for (final m in _missoes)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  children: [
                    Icon(m.concluida ? Icons.check_circle : Icons.radio_button_unchecked,
                        color: m.concluida ? Cores.verde : null, size: 20),
                    const SizedBox(width: 8),
                    Expanded(child: Text(m.titulo)),
                    Suave('${m.progresso.clamp(0, m.meta)}/${m.meta}'),
                  ],
                ),
              ),
          ],
        ),
      );
}
