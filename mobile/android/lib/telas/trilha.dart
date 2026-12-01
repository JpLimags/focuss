import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../tema.dart';
import 'jogo_etapa.dart';

/// Lista das trilhas: um caminho de etapas por material.
class TrilhaTela extends StatefulWidget {
  const TrilhaTela({super.key});

  @override
  State<TrilhaTela> createState() => _TrilhaTelaState();
}

class _TrilhaTelaState extends State<TrilhaTela> {
  List<Trilha>? _trilhas;
  String? _erro;
  int? _montando;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  Future<void> _carregar() async {
    try {
      final lista = await estado.api.json('GET', '/api/trilha') as List;
      if (!mounted) return;
      setState(() {
        _trilhas = lista.map((e) => Trilha.fromJson(e as Json)).toList();
        _erro = null;
      });
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _montar(Trilha trilha) async {
    setState(() => _montando = trilha.documentoId);
    try {
      await estado.api.json('POST', '/api/documentos/${trilha.documentoId}/trilha');
      await _carregar();
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
    if (mounted) setState(() => _montando = null);
  }

  Future<void> _abrir(Etapa etapa, String nomeArquivo) async {
    await Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => EtapaTela(etapa: etapa, nomeArquivo: nomeArquivo),
    ));
    _carregar();
  }

  @override
  Widget build(BuildContext context) {
    final trilhas = _trilhas;
    return Scaffold(
      appBar: AppBar(title: const Text('Trilha')),
      body: ListaTela(
        aoAtualizar: _carregar,
        filhos: [
          if (_erro != null) Faixa(_erro!),
          if (trilhas == null && _erro == null) carregandoCentro,
          if (trilhas != null && trilhas.isEmpty)
            const Caixa(
                child: Suave('Envie um material na aba Materiais para montar sua primeira trilha.')),
          for (final t in trilhas ?? <Trilha>[]) _bloco(t),
        ],
      ),
    );
  }

  Widget _bloco(Trilha trilha) => Caixa(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(child: Text(trilha.nomeArquivo, style: titulo)),
                if (trilha.etapas.isNotEmpty)
                  Suave('${trilha.concluidas}/${trilha.etapas.length}'),
              ],
            ),
            const SizedBox(height: 8),
            if (trilha.etapas.isEmpty) ...[
              const Suave('Divida o material em etapas curtas, na ordem do conteúdo.'),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: FilledButton.tonal(
                  onPressed: _montando != null ? null : () => _montar(trilha),
                  child: _montando == trilha.documentoId ? girando : const Text('Montar trilha'),
                ),
              ),
            ] else
              for (final e in trilha.etapas) _linha(e, trilha.nomeArquivo),
          ],
        ),
      );

  Widget _linha(Etapa etapa, String nomeArquivo) {
    final cores = Theme.of(context).colorScheme;
    final cor = etapa.concluida
        ? Cores.verde
        : etapa.liberada
            ? cores.primary
            : cores.outlineVariant;
    final icone = etapa.concluida
        ? Icons.check
        : etapa.liberada
            ? Icons.play_arrow
            : Icons.lock;
    return ListTile(
      contentPadding: EdgeInsets.zero,
      enabled: etapa.liberada,
      onTap: etapa.liberada ? () => _abrir(etapa, nomeArquivo) : null,
      leading: CircleAvatar(
        backgroundColor: cor,
        child: Icon(icone, color: etapa.liberada ? Colors.white : cores.onSurfaceVariant, size: 20),
      ),
      title: Text(etapa.titulo, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text(_detalhe(etapa)),
      trailing: etapa.liberada ? const Icon(Icons.chevron_right) : null,
    );
  }

  String _detalhe(Etapa e) {
    if (!e.liberada) return 'Conclua a etapa anterior para liberar';
    if (e.melhorAcertos != null && e.melhorTotal != null) {
      return 'Melhor resultado: ${e.melhorAcertos} de ${e.melhorTotal}';
    }
    if (e.itensAprovados > 0) return plural(e.itensAprovados, 'item pronto', 'itens prontos');
    if (e.rascunhos > 0) return plural(e.rascunhos, 'rascunho para aprovar', 'rascunhos para aprovar');
    return 'Ainda sem itens';
  }
}

/// Uma etapa: gerar e aprovar itens, depois jogar.
class EtapaTela extends StatefulWidget {
  const EtapaTela({super.key, required this.etapa, required this.nomeArquivo});

  final Etapa etapa;
  final String nomeArquivo;

  @override
  State<EtapaTela> createState() => _EtapaTelaState();
}

class _EtapaTelaState extends State<EtapaTela> {
  static const _minimoParaJogar = 3;

  List<Item>? _itens;
  String? _erro;
  String? _aviso;
  bool _gerando = false;

  int get _etapaId => widget.etapa.id;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  Future<void> _carregar() async {
    try {
      final lista = await estado.api.json('GET', '/api/etapas/$_etapaId/itens') as List;
      if (mounted) setState(() => _itens = lista.map((e) => Item.fromJson(e as Json)).toList());
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _acao(Future<void> Function() fazer) async {
    try {
      await fazer();
      await _carregar();
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _gerar() async {
    setState(() {
      _gerando = true;
      _erro = null;
      _aviso = null;
    });
    await _acao(() async {
      final r = Geracao.fromJson(
          await estado.api.json('POST', '/api/etapas/$_etapaId/gerar', {'quantidade': 6}));
      var texto = '${plural(r.novos, 'rascunho novo', 'rascunhos novos')}. Confira antes de aprovar.';
      if (r.descartados > 0) {
        texto += ' ${plural(r.descartados, 'item foi descartado', 'itens foram descartados')} '
            'por não seguir o material.';
      }
      _aviso = texto;
    });
    if (mounted) setState(() => _gerando = false);
  }

  Future<void> _jogar() async {
    await Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => JogoEtapaTela(etapaId: _etapaId),
      fullscreenDialog: true,
    ));
    _carregar();
  }

  @override
  Widget build(BuildContext context) {
    final itens = _itens;
    final aprovados = itens?.where((i) => i.aprovado).toList() ?? [];
    final rascunhos = itens?.where((i) => !i.aprovado).toList() ?? [];
    return Scaffold(
      appBar: AppBar(title: Text(widget.etapa.titulo)),
      body: ListaTela(
        aoAtualizar: _carregar,
        filhos: [
          if (_erro != null) Faixa(_erro!),
          if (_aviso != null) Faixa(_aviso!, erro: false),
          Caixa(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Suave(widget.nomeArquivo),
                const SizedBox(height: 4),
                Text(plural(aprovados.length, 'item aprovado', 'itens aprovados'), style: titulo),
                const SizedBox(height: 12),
                if (aprovados.length >= _minimoParaJogar)
                  FilledButton(onPressed: _jogar, child: const Text('Começar etapa'))
                else
                  const Suave('Aprove pelo menos $_minimoParaJogar itens para começar.'),
                const SizedBox(height: 10),
                FilledButton.tonal(
                  onPressed: _gerando ? null : _gerar,
                  child: _gerando
                      ? const Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                          girando,
                          SizedBox(width: 10),
                          Text('Gerando… pode levar um minuto'),
                        ])
                      : const Text('Gerar itens com IA'),
                ),
              ],
            ),
          ),
          if (itens == null && _erro == null) carregandoCentro,
          if (rascunhos.isNotEmpty)
            Row(
              children: [
                const Expanded(child: Text('Rascunhos', style: titulo)),
                TextButton(
                  onPressed: () =>
                      _acao(() => estado.api.json('POST', '/api/etapas/$_etapaId/aprovar-todos')),
                  child: const Text('Aprovar todos'),
                ),
              ],
            ),
          for (final i in rascunhos)
            ItemRevisao(
              item: i,
              aoAprovar: () => _acao(() => estado.api.json('POST', '/api/itens/${i.id}/aprovar')),
              aoExcluir: () => _acao(() => estado.api.json('DELETE', '/api/itens/${i.id}')),
            ),
          if (aprovados.isNotEmpty) const Text('Aprovados', style: titulo),
          for (final i in aprovados)
            ItemRevisao(
              item: i,
              aoExcluir: () => _acao(() => estado.api.json('DELETE', '/api/itens/${i.id}')),
            ),
        ],
      ),
    );
  }
}

/// Item com gabarito, para conferir antes de aprovar.
class ItemRevisao extends StatelessWidget {
  const ItemRevisao({super.key, required this.item, this.aoAprovar, required this.aoExcluir});

  final Item item;
  final VoidCallback? aoAprovar;
  final VoidCallback aoExcluir;

  @override
  Widget build(BuildContext context) {
    final alternativas = item.alternativas;
    return Caixa(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Rotulo(item.tipo.rotulo),
          const SizedBox(height: 6),
          Text(item.enunciado, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 16)),
          const SizedBox(height: 8),
          if (alternativas != null)
            for (final (i, alt) in alternativas.indexed)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 2),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      '$i' == item.gabarito ? Icons.check_circle : Icons.radio_button_unchecked,
                      size: 18,
                      color: '$i' == item.gabarito ? Cores.verde : null,
                    ),
                    const SizedBox(width: 6),
                    Expanded(child: Text(alt)),
                  ],
                ),
              )
          else
            Text('Resposta: ${item.gabaritoTexto}',
                style: const TextStyle(color: Cores.verde, fontWeight: FontWeight.w700)),
          TrechoOrigem(item.trecho),
          const SizedBox(height: 8),
          Row(
            children: [
              if (aoAprovar != null) ...[
                Expanded(
                  child: FilledButton(
                    style: FilledButton.styleFrom(backgroundColor: Cores.verde),
                    onPressed: aoAprovar,
                    child: const Text('Aprovar'),
                  ),
                ),
                const SizedBox(width: 10),
              ],
              Expanded(
                child: FilledButton.tonal(onPressed: aoExcluir, child: const Text('Excluir')),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
