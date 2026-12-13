# Focuss para iPhone (SwiftUI)

App nativo para iOS 17+. Conversa com a mesma API do site (`src/focuss/api`); não tem
lógica de negócio própria: SM-2, XP, correção da trilha e geração com IA ficam no servidor.

## Rodar no Mac

1. Suba a API na raiz do repositório:
   ```bash
   uvicorn focuss.api.app:criar_app --factory --host 0.0.0.0 --port 8000
   ```
2. Gere o projeto do Xcode (o `.xcodeproj` não fica no git):
   ```bash
   brew install xcodegen
   cd mobile/ios
   xcodegen
   open Focuss.xcodeproj
   ```
3. Escolha um simulador de iPhone e aperte ⌘R. Testes: ⌘U.

No simulador, `http://127.0.0.1:8000` já é o próprio Mac. Num iPhone de verdade, troque
`FOCUSS_API_URL` no `project.yml` pelo IP do Mac na rede (ex.: `http://192.168.0.10:8000`),
rode `xcodegen` de novo e use o `--host 0.0.0.0` na API.

## Telas

| Aba | O que faz |
|---|---|
| Abertura | Carregamento de 2 s enquanto confere o login; um toque pula |
| Entrar | Login, criar conta, "Esqueci minha senha" (o link chega por e-mail e abre no site) |
| Hoje | Nível, XP, sequência, revisão do dia, próxima etapa da trilha, missões |
| Trilha | Etapas por material; gerar e aprovar itens; jogar a etapa com correção na hora |
| Materiais | Enviar PDF, gerar cartões (com tópico opcional), aprovar/editar/excluir rascunhos |
| Progresso | Barra do nível, números, atividade de 4 semanas, conquistas |
| Ajustes | Modo foco, aparência (automático/claro/escuro), sair, excluir conta |

O **Miolo** (o mascote, um cerebrozinho) aparece no login, na tela Hoje, na correção dos
itens e nos resultados: flutua e pisca, pula no acerto, inclina no erro e dorme com a fila
zerada. Ele fica parado no modo foco e com "Reduzir movimento" ligado no iPhone.
O desenho é o mesmo do site, convertido para `Canvas` em `Focuss/Miolo.swift`.

## Organização

```
Focuss/
  FocussApp.swift     entrada, abas e troca login/app
  Estado.swift        usuário logado (@Observable)
  Tema.swift          cores do site, estilos de botão e peças comuns
  Api/Cliente.swift   URLSession + cookie da sessão + mensagens de erro da API
  Api/Modelos.swift   structs iguais aos esquemas de src/focuss/api/esquemas.py
  Telas/              uma view por tela
FocussTests/          decodificação do JSON e mensagens de erro
```

## Limitações conhecidas

- `NSAllowsArbitraryLoads` está ligado para aceitar a API em `http` durante o desenvolvimento.
  Em produção, sirva a API em `https` e remova isso do `project.yml`.
- Redefinir a senha acontece no site (o link do e-mail abre o navegador).
