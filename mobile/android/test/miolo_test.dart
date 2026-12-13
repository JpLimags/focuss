import 'package:flutter_test/flutter_test.dart';
import 'package:focuss/miolo.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  for (final humor in Humor.values) {
    testWidgets('Miolo $humor desenha e anima sem erro', (t) async {
      await t.pumpWidget(MaterialApp(home: Scaffold(body: Miolo(humor: humor))));
      await t.pump(const Duration(milliseconds: 400));
      await t.pump(const Duration(milliseconds: 1200));
      expect(find.byType(Miolo), findsOneWidget);
      expect(t.takeException(), isNull);
    });
  }

  testWidgets('com animações desligadas no sistema, o Miolo fica parado', (t) async {
    await t.pumpWidget(const MediaQuery(
      data: MediaQueryData(disableAnimations: true),
      child: MaterialApp(home: Scaffold(body: Miolo(humor: Humor.comemorando))),
    ));
    // parado: nenhuma animação (ticker) rodando
    expect(t.binding.transientCallbackCount, 0);
  });

  testWidgets('no modo foco, o Miolo fica parado', (t) async {
    final antes = estadoModoFoco;
    estadoModoFoco = () => true;
    addTearDown(() => estadoModoFoco = antes);
    await t.pumpWidget(const MaterialApp(home: Scaffold(body: Miolo())));
    expect(t.binding.transientCallbackCount, 0);
  });

  testWidgets('animado normalmente, o ticker roda', (t) async {
    await t.pumpWidget(const MaterialApp(home: Scaffold(body: Miolo())));
    expect(t.binding.transientCallbackCount, greaterThan(0));
  });

  testWidgets('balão de fala mostra o texto', (t) async {
    await t.pumpWidget(const MaterialApp(
      home: Scaffold(body: MioloFala(humor: Humor.dormindo, texto: 'Tudo em dia.')),
    ));
    expect(find.text('Tudo em dia.'), findsOneWidget);
  });
}
