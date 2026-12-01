import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

/// Erro devolvido pela API (ou falta de conexão, com status 0).
class ErroApi implements Exception {
  const ErroApi(this.status, this.mensagem);

  final int status;
  final String mensagem;

  @override
  String toString() => mensagem;
}

/// Onde o cookie da sessão fica guardado entre aberturas do app.
abstract class ArmazemSessao {
  Future<String?> ler();
  Future<void> gravar(String cookie);
  Future<void> apagar();
}

class ArmazemPreferencias implements ArmazemSessao {
  static const _chave = 'focuss_cookie_sessao';

  @override
  Future<String?> ler() async => (await SharedPreferences.getInstance()).getString(_chave);

  @override
  Future<void> gravar(String cookie) async =>
      (await SharedPreferences.getInstance()).setString(_chave, cookie);

  @override
  Future<void> apagar() async => (await SharedPreferences.getInstance()).remove(_chave);
}

class ArmazemMemoria implements ArmazemSessao {
  String? cookie;

  @override
  Future<String?> ler() async => cookie;

  @override
  Future<void> gravar(String cookie) async => this.cookie = cookie;

  @override
  Future<void> apagar() async => cookie = null;
}

/// Fala com a API do Focuss. A sessão é o cookie "session" do Starlette: guardamos o
/// valor que o servidor manda em Set-Cookie e devolvemos em todo pedido.
class Cliente {
  Cliente({required this.base, http.Client? http, ArmazemSessao? armazem})
      : _http = http ?? _criarHttp(),
        _armazem = armazem ?? ArmazemMemoria();

  final Uri base;
  final http.Client _http;
  final ArmazemSessao _armazem;
  String? _cookie;

  /// Gerar itens com um LLM local pode levar mais de um minuto.
  static const tempoLimite = Duration(seconds: 240);
  static final _padraoSessao = RegExp(r'(?:^|,)\s*session=([^;]*)');

  static http.Client _criarHttp() => http.Client();

  bool get temSessao => _cookie != null;

  Future<void> carregarSessao() async => _cookie = await _armazem.ler();

  Future<void> esquecerSessao() async {
    _cookie = null;
    await _armazem.apagar();
  }

  /// Faz o pedido e devolve o JSON já decodificado (null em 204).
  Future<dynamic> json(String metodo, String caminho, [Map<String, dynamic>? corpo]) async {
    final pedido = http.Request(metodo, base.resolve(caminho));
    if (corpo != null) {
      pedido.headers['Content-Type'] = 'application/json';
      pedido.body = jsonEncode(corpo);
    }
    final resposta = await _executar(pedido);
    if (resposta.bodyBytes.isEmpty) return null;
    return jsonDecode(utf8.decode(resposta.bodyBytes));
  }

  Future<Map<String, dynamic>> enviarPdf(String nome, List<int> bytes) async {
    final pedido = http.MultipartRequest('POST', base.resolve('/api/documentos'))
      ..files.add(http.MultipartFile.fromBytes('arquivo', bytes, filename: nome));
    final resposta = await _executar(pedido);
    return jsonDecode(utf8.decode(resposta.bodyBytes)) as Map<String, dynamic>;
  }

  Future<http.Response> _executar(http.BaseRequest pedido) async {
    final cookie = _cookie;
    if (cookie != null) pedido.headers['Cookie'] = cookie;
    final http.Response resposta;
    try {
      resposta = await http.Response.fromStream(await _http.send(pedido).timeout(tempoLimite));
    } on TimeoutException {
      throw const ErroApi(0, 'O servidor demorou demais para responder. Tente de novo.');
    } on Exception {
      throw const ErroApi(0, 'Não consegui falar com o servidor. Confira se ele está ligado.');
    }
    await _guardarCookie(resposta.headers['set-cookie']);
    if (resposta.statusCode < 200 || resposta.statusCode >= 300) {
      throw ErroApi(resposta.statusCode, mensagemDeErro(resposta.bodyBytes, resposta.statusCode));
    }
    return resposta;
  }

  Future<void> _guardarCookie(String? cabecalho) async {
    if (cabecalho == null) return;
    final achado = _padraoSessao.firstMatch(cabecalho);
    if (achado == null) return;
    final valor = achado.group(1)!.trim();
    // Ao limpar a sessão, o Starlette manda "session=null" com data de 1970.
    if (valor.isEmpty || valor == 'null' || cabecalho.contains('1970')) {
      await esquecerSessao();
      return;
    }
    _cookie = 'session=$valor';
    await _armazem.gravar(_cookie!);
  }

  /// FastAPI responde {"detail": "texto"} ou, na validação, {"detail": [{"msg": ...}]}.
  static String mensagemDeErro(List<int> corpo, int status) {
    try {
      final objeto = jsonDecode(utf8.decode(corpo));
      if (objeto is Map) {
        final detalhe = objeto['detail'];
        if (detalhe is String) return detalhe;
        if (detalhe is List && detalhe.isNotEmpty && detalhe.first is Map) {
          final msg = (detalhe.first as Map)['msg'];
          if (msg is String) return msg;
        }
      }
    } on FormatException {
      // corpo vazio ou não é JSON
    }
    return 'Algo deu errado (erro $status).';
  }
}
