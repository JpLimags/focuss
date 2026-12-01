import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../tema.dart';

/// Enviar PDFs e gerar cartões a partir deles (W04).
class MateriaisTela extends StatefulWidget {
  const MateriaisTela({super.key});

  @override
  State<MateriaisTela> createState() => _MateriaisTelaState();
}

class _MateriaisTelaState extends State<MateriaisTela> {
  List<Documento>? _documentos;
  String? _erro;
  String? _aviso;
  bool _enviando = false;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  Future<void> _carregar() async {
    try {
      final lista = await estado.api.json('GET', '/api/documentos') as List;
      if (mounted) {
        setState(() => _documentos = lista.map((e) => Documento.fromJson(e as Json)).toList());
      }
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _enviar() async {
    final arquivo = await FilePicker.pickFile(type: FileType.custom, allowedExtensions: ['pdf']);
    if (arquivo == null || !mounted) return;
    setState(() {
      _enviando = true;
      _erro = null;
      _aviso = null;
    });
    try {
      final bytes = await arquivo.readAsBytes();
      final doc = Documento.fromJson(await estado.api.enviarPdf(arquivo.name, bytes));
      var texto = 'Material pronto: ${doc.nomeArquivo}.';
      if (doc.paginasSemTexto.isNotEmpty) {
        texto += ' Algumas páginas não têm texto (imagem escaneada?): '
            '${doc.paginasSemTexto.join(', ')}.';
      }
      _aviso = texto;
      await _carregar();
    } catch (erro) {
      _erro = estado.mensagem(erro);
    }
    if (mounted) setState(() => _enviando = false);
  }

  Future<void> _abrir(Widget tela) async {
    await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => tela));
    _carregar();
  }

  @override
  Widget build(BuildContext context) {
    final documentos = _documentos;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Materiais'),
        actions: [
          IconButton(
            tooltip: 'Rascunhos',
            icon: const Icon(Icons.inbox),
            onPressed: () => _abrir(const RascunhosTela()),
          ),
        ],
      ),
      body: ListaTela(
        aoAtualizar: _carregar,
        filhos: [
          if (_erro != null) Faixa(_erro!),
          if (_aviso != null) Faixa(_aviso!, erro: false),
          FilledButton.icon(
            onPressed: _enviando ? null : _enviar,
            icon: _enviando ? girando : const Icon(Icons.upload_file),
            label: Text(_enviando ? 'Lendo o PDF…' : 'Enviar PDF'),
          ),
          if (documentos == null && _erro == null) carregandoCentro,
          if (documentos != null && documentos.isEmpty)
            const Caixa(child: Suave('Nenhum material ainda. Envie o PDF de uma aula ou apostila.')),
          for (final d in documentos ?? <Documento>[])
            InkWell(
              borderRadius: BorderRadius.circular(22),
              onTap: () => _abrir(DocumentoTela(documento: d)),
              child: Caixa(
                child: Row(
                  children: [
                    Icon(Icons.description, color: Theme.of(context).colorScheme.primary, size: 32),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(d.nomeArquivo, style: const TextStyle(fontWeight: FontWeight.w600)),
                          Suave(
                            '${plural(d.numPaginas, 'página', 'páginas')} · '
                            '${plural(d.numTrechos, 'trecho', 'trechos')}',
                            tamanho: 12,
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Um material: gerar cartões (com tópico opcional).
class DocumentoTela extends StatefulWidget {
  const DocumentoTela({super.key, required this.documento});

  final Documento documento;

  @override
  State<DocumentoTela> createState() => _DocumentoTelaState();
}

class _DocumentoTelaState extends State<DocumentoTela> {
  final _topico = TextEditingController();
  bool _gerando = false;
  String? _erro;
  String? _aviso;

  @override
  void dispose() {
    _topico.dispose();
    super.dispose();
  }

  Future<void> _gerar() async {
    setState(() {
      _gerando = true;
      _erro = null;
      _aviso = null;
    });
    final corpo = <String, dynamic>{'quantidade': 5};
    final topico = _topico.text.trim();
    if (topico.isNotEmpty) corpo['topico'] = topico;
    try {
      final r = Geracao.fromJson(
          await estado.api.json('POST', '/api/documentos/${widget.documento.id}/gerar', corpo));
      var texto = '${plural(r.novos, 'rascunho novo', 'rascunhos novos')}. Aprove em Rascunhos.';
      if (r.descartados > 0) {
        texto += ' ${plural(r.descartados, 'cartão foi descartado', 'cartões foram descartados')} '
            'por não seguir o material.';
      }
      _aviso = texto;
    } catch (erro) {
      _erro = estado.mensagem(erro);
    }
    if (mounted) setState(() => _gerando = false);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(widget.documento.nomeArquivo)),
        body: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (_erro != null) Faixa(_erro!),
            if (_aviso != null) Faixa(_aviso!, erro: false),
            Caixa(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Gerar cartões', style: titulo),
                  const SizedBox(height: 6),
                  const Suave('A IA cria perguntas usando só o texto deste PDF. '
                      'Você confere antes de estudar.'),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _topico,
                    decoration: const InputDecoration(
                        labelText: 'Tópico (opcional)', hintText: 'ex.: mapa de Karnaugh'),
                  ),
                  const SizedBox(height: 12),
                  FilledButton(
                    onPressed: _gerando ? null : _gerar,
                    child: _gerando
                        ? const Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                            girando,
                            SizedBox(width: 10),
                            Text('Gerando… pode levar um minuto'),
                          ])
                        : const Text('Gerar 5 cartões'),
                  ),
                  TextButton(
                    onPressed: () => Navigator.of(context)
                        .push(MaterialPageRoute<void>(builder: (_) => const RascunhosTela())),
                    child: const Text('Ver rascunhos para aprovar'),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            const Caixa(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Trilha de conhecimento', style: titulo),
                  SizedBox(height: 6),
                  Suave('Responda itens de múltipla escolha, verdadeiro ou falso e lacuna, '
                      'etapa por etapa. Abra a aba Trilha para montar e jogar.'),
                ],
              ),
            ),
          ],
        ),
      );
}

/// Cartões gerados esperando aprovação (RF09).
class RascunhosTela extends StatefulWidget {
  const RascunhosTela({super.key});

  @override
  State<RascunhosTela> createState() => _RascunhosTelaState();
}

class _RascunhosTelaState extends State<RascunhosTela> {
  List<Cartao>? _cartoes;
  String? _erro;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  Future<void> _carregar() async {
    try {
      final lista = await estado.api.json('GET', '/api/cartoes?status=rascunho') as List;
      if (mounted) setState(() => _cartoes = lista.map((e) => Cartao.fromJson(e as Json)).toList());
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _acao(Future<void> Function() fazer) async {
    try {
      await fazer();
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
    await _carregar();
  }

  Future<void> _aprovarTodos() => _acao(() async {
        for (final c in _cartoes ?? <Cartao>[]) {
          await estado.api.json('POST', '/api/cartoes/${c.id}/aprovar');
        }
      });

  Future<void> _editar(Cartao cartao) async {
    final pergunta = TextEditingController(text: cartao.pergunta);
    final resposta = TextEditingController(text: cartao.resposta);
    final salvar = await showDialog<bool>(
      context: context,
      builder: (contexto) => AlertDialog(
        title: const Text('Editar cartão'),
        content: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            TextField(
                controller: pergunta,
                maxLines: null,
                decoration: const InputDecoration(labelText: 'Pergunta')),
            const SizedBox(height: 12),
            TextField(
                controller: resposta,
                maxLines: null,
                decoration: const InputDecoration(labelText: 'Resposta')),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(contexto, false), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(contexto, true), child: const Text('Salvar')),
        ],
      ),
    );
    if (salvar == true) {
      await _acao(() => estado.api.json('PATCH', '/api/cartoes/${cartao.id}',
          {'pergunta': pergunta.text, 'resposta': resposta.text}));
    }
    pergunta.dispose();
    resposta.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final cartoes = _cartoes;
    return Scaffold(
      appBar: AppBar(title: const Text('Rascunhos')),
      body: ListaTela(
        aoAtualizar: _carregar,
        filhos: [
          if (_erro != null) Faixa(_erro!),
          if (cartoes == null && _erro == null) carregandoCentro,
          if (cartoes != null && cartoes.isEmpty)
            const Caixa(child: Suave('Nenhum rascunho. Gere cartões a partir de um material.')),
          if (cartoes != null && cartoes.isNotEmpty)
            FilledButton.tonal(onPressed: _aprovarTodos, child: const Text('Aprovar todos')),
          for (final c in cartoes ?? <Cartao>[])
            Caixa(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(c.pergunta, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 16)),
                  const SizedBox(height: 6),
                  Text(c.resposta),
                  TrechoOrigem(c.trecho),
                  const SizedBox(height: 8),
                  Row(children: [
                    Expanded(
                      child: FilledButton(
                        style: FilledButton.styleFrom(backgroundColor: Cores.verde),
                        onPressed: () =>
                            _acao(() => estado.api.json('POST', '/api/cartoes/${c.id}/aprovar')),
                        child: const Text('Aprovar'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: FilledButton.tonal(
                          onPressed: () => _editar(c), child: const Text('Editar')),
                    ),
                    const SizedBox(width: 8),
                    IconButton.filledTonal(
                      tooltip: 'Excluir',
                      onPressed: () =>
                          _acao(() => estado.api.json('DELETE', '/api/cartoes/${c.id}')),
                      icon: const Icon(Icons.delete_outline),
                    ),
                  ]),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
