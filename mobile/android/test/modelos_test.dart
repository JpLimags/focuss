import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:focuss/api/modelos.dart';

/// Confere que o app entende o JSON da API (mesmos nomes de src/focuss/api/esquemas.py).
void main() {
  test('usuário', () {
    final u = Usuario.fromJson(jsonDecode(
        '{"id":1,"nome":"Ana Souza","email":"a@ex.com","modo_foco":false,'
        '"nivel":2,"xp_total":130,"sequencia":3}') as Json);
    expect(u.xpTotal, 130);
    expect(u.primeiroNome, 'Ana');
  });

  test('trilha e próxima etapa', () {
    final lista = jsonDecode('''
      [{"documento_id":7,"nome_arquivo":"bio.pdf","etapas":[
        {"id":1,"ordem":0,"titulo":"Etapa 1 · página 1","liberada":true,"concluida":true,
         "itens_aprovados":6,"rascunhos":0,"melhor_acertos":5,"melhor_total":6},
        {"id":2,"ordem":1,"titulo":"Etapa 2 · páginas 2 a 3","liberada":true,"concluida":false,
         "itens_aprovados":0,"rascunhos":2,"melhor_acertos":null,"melhor_total":null}
      ]}]''') as List;
    final trilha = Trilha.fromJson(lista.first as Json);
    expect(trilha.proxima?.id, 2);
    expect(trilha.concluidas, 1);
  });

  test('início de etapa com os três tipos de item', () {
    final inicio = InicioEtapa.fromJson(jsonDecode('''
      {"tentativa_id":3,"etapa_id":2,"titulo":"Etapa 2","acertos_para_passar":3,"itens":[
        {"id":1,"tipo":"multipla","enunciado":"O que é?","alternativas":["a","b","c","d"]},
        {"id":2,"tipo":"vf","enunciado":"A célula tem núcleo.","alternativas":null},
        {"id":3,"tipo":"lacuna","enunciado":"A ___ produz energia.","alternativas":null}
      ]}''') as Json);
    expect(inicio.itens.map((i) => i.tipo), [TipoItem.multipla, TipoItem.vf, TipoItem.lacuna]);
    expect(inicio.itens.first.alternativas, hasLength(4));
  });

  test('progresso: fração do nível', () {
    final p = Progresso.fromJson(jsonDecode('''
      {"nivel":2,"xp_total":150,"xp_no_nivel":50,"xp_para_proximo_nivel":200,"sequencia":1,
       "descanso_disponivel":true,"documentos":1,"cartoes_aprovados":4,"cartoes_dominados":0,
       "revisoes":9,"conquistas":[],"atividade":[{"data":"2026-11-30","xp":40}]}''') as Json);
    expect(p.fracaoDoNivel, 0.25);
    expect(p.atividade.single.xp, 40);
  });

  test('plural', () {
    expect(plural(1, 'dia', 'dias'), '1 dia');
    expect(plural(3, 'dia', 'dias'), '3 dias');
  });
}
