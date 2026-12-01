import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api/cliente.dart';
import 'api/modelos.dart';

/// Estado global: quem está logado. As telas buscam o resto na API.
class Estado extends ChangeNotifier {
  Estado(this.api);

  final Cliente api;
  Usuario? usuario;
  bool carregando = true;

  /// Tema escolhido em Ajustes (salvo no aparelho). system = automático.
  ThemeMode tema = ThemeMode.system;
  static const _chaveTema = 'focuss_tema';

  Future<void> definirTema(ThemeMode novo) async {
    tema = novo;
    notifyListeners();
    (await SharedPreferences.getInstance()).setString(_chaveTema, novo.name);
  }

  Future<void> iniciar() async {
    final salvo = (await SharedPreferences.getInstance()).getString(_chaveTema);
    tema = ThemeMode.values.asNameMap()[salvo] ?? ThemeMode.system;
    await api.carregarSessao();
    if (api.temSessao) {
      try {
        usuario = Usuario.fromJson(await api.json('GET', '/api/eu'));
      } on ErroApi {
        usuario = null;
      }
    }
    carregando = false;
    notifyListeners();
  }

  Future<void> entrar(String email, String senha) async {
    usuario = Usuario.fromJson(
      await api.json('POST', '/api/login', {'email': email, 'senha': senha}),
    );
    notifyListeners();
  }

  Future<void> cadastrar(String nome, String email, String senha) async {
    usuario = Usuario.fromJson(
      await api.json('POST', '/api/cadastro', {'nome': nome, 'email': email, 'senha': senha}),
    );
    notifyListeners();
  }

  Future<void> pedirNovaSenha(String email) =>
      api.json('POST', '/api/senha/esqueci', {'email': email});

  Future<void> atualizarUsuario() async {
    try {
      usuario = Usuario.fromJson(await api.json('GET', '/api/eu'));
      notifyListeners();
    } on ErroApi {
      // mantém o que já tinha; a próxima tela mostra o erro
    }
  }

  Future<void> definirModoFoco(bool ligado) async {
    usuario = Usuario.fromJson(await api.json('PATCH', '/api/eu', {'modo_foco': ligado}));
    notifyListeners();
  }

  Future<void> sair() async {
    try {
      await api.json('POST', '/api/logout');
    } on ErroApi {
      // sem conexão: esquece o cookie mesmo assim
    }
    await api.esquecerSessao();
    usuario = null;
    notifyListeners();
  }

  Future<void> contaExcluida() async {
    await api.esquecerSessao();
    usuario = null;
    notifyListeners();
  }

  /// Mensagem para a tela. Se a sessão expirou (401), volta para o login.
  String mensagem(Object erro) {
    if (erro is ErroApi) {
      if (erro.status == 401) {
        api.esquecerSessao();
        usuario = null;
        notifyListeners();
      }
      return erro.mensagem;
    }
    return 'Algo deu errado. Tente de novo.';
  }
}

/// Único estado do app, criado no main().
late final Estado estado;
