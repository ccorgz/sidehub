<p align="center"><img src="app/icon-192.png" alt="SideHub" width="96"></p>

<p align="center">
  <img src="docs/cover.jpg" alt="SideHub em um tablet: o mapa dos projetos, desenhado como um cérebro" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/macOS-14%2B-101316?style=for-the-badge&logo=apple&logoColor=white" alt="macOS 14+">
  <img src="https://img.shields.io/badge/Android-tablet-101316?style=for-the-badge&logo=android&logoColor=white" alt="Android tablet">
  <img src="https://img.shields.io/badge/Claude%20Code-desktop%20%2B%20terminal-D97757?style=for-the-badge" alt="Claude Code">
  <a href="https://github.com/alexistb2904/DashHub"><img src="https://img.shields.io/badge/built%20on-DashHub-10A37F?style=for-the-badge" alt="Built on DashHub"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6F6B62?style=for-the-badge" alt="MIT"></a>
</p>

<p align="center">
  <b>Transforme um tablet Android parado no copiloto de mesa do seu Mac e do Claude Code.</b><br>
  Uma olhada de lado e você sabe o que o Claude está fazendo, o que espera por você e o que está tocando.
</p>

<p align="center">
  <a href="README.md">English</a> · Português
</p>

---

> **O SideHub funciona em cima do [DashHub](https://github.com/alexistb2904/DashHub), de [Alexis Thierry-Bellefond](https://github.com/alexistb2904).**
> O DashHub é o aplicativo que liga o tablet ao computador, desenha as telas e executa as ações. O SideHub não é um fork e não inclui o DashHub: ele acrescenta uma extensão, um tema e três telas prontas, e pode montar uma cópia do seu DashHub instalado com o nome e o ícone do SideHub. Se gostou, [dê uma estrela ao DashHub](https://github.com/alexistb2904/DashHub) também.

## O que ele faz

### O Claude de relance

Uso do plano (sessão de 5 horas, semana e limites por modelo), sessões rodando, pedidos esperando você e os tokens por dia em um gráfico 3D que gira com dois dedos.

<img src="docs/claude.jpg" alt="Tela do Claude: uso do plano, sessões, gráfico de tokens e um pedido esperando" width="100%">

### Um mapa dos seus projetos

Todas as conversas dos últimos 7 dias, agrupadas por projeto. Toque em um projeto para ver as conversas e abra qualquer uma no Mac.

<table>
  <tr>
    <td width="50%"><img src="docs/map.jpg" alt="Mapa com quatro projetos de exemplo"></td>
    <td width="50%"><img src="docs/project.jpg" alt="Um projeto aberto, com as conversas em cartões"></td>
  </tr>
</table>

### Mac e música

<img src="docs/music.jpg" alt="Tela de música: janelas abertas, player, uso do sistema, atalhos e volumes" width="100%">

- **Música:** toque na capa para tocar ou pausar, arraste para os lados para trocar de faixa e toque no nome da música para ver a letra. A cor da capa se espalha atrás do player.
- **Atalhos que focam a aba já aberta** no Firefox, em vez de abrir outra.
- **Janelas abertas**, CPU, memória, GPU e armazenamento, com cores que mudam conforme o uso sobe.
- **Dois volumes:** um do Mac e um só do Firefox (opcional).
- **Botão de microfone** que liga o ditado do Claude.
- **Organize tudo pelo tablet:** segure um bloco ou toque em *Organizar*.

*Os nomes, os números e a capa destas imagens são inventados.*

## O que precisa

| | |
|---|---|
| **Mac** | macOS 14 ou mais novo (14.4 para o volume só do Firefox), com as ferramentas de linha de comando da Apple (`xcode-select --install`) |
| **[DashHub](https://github.com/alexistb2904/DashHub)** | Feito e testado com a versão 0.5.7 |
| **[Claude Alerta](https://github.com/ccorgz/claude-alerta)** | Coleta o uso do plano, os tokens por dia e os pedidos pendentes |
| **Claude Code** | App Desktop ou terminal. O mapa lê as conversas do app Desktop |
| **Tablet** | Android 5 ou mais novo com o [app DashHub Companion](https://github.com/alexistb2904/DashHub/blob/main/docs/screens/android.md), na mesma rede Wi-Fi. Feito em um Samsung Galaxy Tab A7 |
| **Firefox** | Só para os atalhos de abas e o volume separado |

## Instalar com um agente de IA

É o jeito mais fácil. Cole isto no Claude Code, ou em outro agente que rode comandos **no Mac em que você quer instalar**:

````text
Instale o SideHub neste Mac: https://github.com/ccorgz/sidehub

O SideHub é uma extensão, um tema e três telas para o DashHub (https://github.com/alexistb2904/DashHub), que mostra um painel em um tablet Android. Leia primeiro o README do SideHub e depois siga estes passos na ordem. Depois de cada um, me diga em uma linha o que fez e como conferiu.

Regras
- Antes de instalar algo ou mudar qualquer coisa fora das pastas clonadas, diga o que é e espere o meu ok.
- Leia um script de instalação antes de rodá-lo. Nunca use sudo sem eu concordar.
- Não conceda permissões do macOS, não digite senhas e não pareie o tablet por mim. Diga exatamente onde clicar e espere.
- Se o DashHub já estiver instalado, mantenha minhas telas e ajustes. Nunca substitua nem apague o deck.json.
- Se um passo falhar, pare, mostre o erro e sugira uma correção. Não pule em silêncio.

1. Confira o Mac: macOS 14 ou mais novo (sw_vers), ferramentas de linha de comando (xcode-select -p), python3, git e o Claude Code. Se faltarem as ferramentas, rode xcode-select --install e espere eu terminar o instalador.
2. DashHub: procure /Applications/DashHub.app ou ~/Applications/DashHub.app. Se não existir, instale com o script oficial descrito em https://github.com/alexistb2904/DashHub/blob/main/docs/getting-started/install.md. Abra o app e peça para eu concluir o assistente inicial. Esta pasta precisa existir antes de continuar: ~/Library/Application Support/com.dashhub.desktop
3. Claude Alerta: se ~/.claude-alerta/bin/alerta não existir, clone https://github.com/ccorgz/claude-alerta, leia macos/README.md e rode: bash macos/instalar.sh
   Ele abre no login e acrescenta hooks em ~/.claude/settings.json, sem mexer no resto do arquivo: me avise disso antes de pedir o ok.
   Depois confira se ~/.claude-alerta/uso.json e ~/.claude-alerta/atividade.json apareceram. Se não, rode "~/.claude-alerta/bin/alerta uso" e "~/.claude-alerta/bin/alerta atividade".
4. SideHub: clone https://github.com/ccorgz/sidehub e entre na pasta. Encerre o DashHub com osascript -e 'quit app "DashHub"' e espere o processo sumir. Rode python3 sidehub.py app, que monta o SideHub.app ao lado do DashHub.app sem alterá-lo, e depois python3 sidehub.py install.
5. Abra com open -a SideHub. Ele usa as mesmas telas e ajustes do DashHub, então nunca rode os dois ao mesmo tempo.
6. Tema e telas: rode python3 sidehub.py theme e depois python3 sidehub.py layout. Cada um salva antes uma cópia das minhas telas e mostra o caminho: me passe esse caminho. O passo das telas também liga a extensão "Tocando agora" do DashHub.
7. Pergunte se eu uso o Firefox e quero um volume só para ele. Se sim, e se o macOS for 14.4 ou mais novo, rode: bash music-volume/install.sh
   Se não, avise que posso remover o controle "Música" no editor do DashHub.
8. Permissões: peça para eu ligar o SideHub em Ajustes do Sistema > Privacidade e Segurança > Acessibilidade. É necessário para as abas do Firefox e o botão de microfone. Se instalei o volume da música, o macOS também pede permissão para capturar áudio no primeiro uso.
9. Tablet: me ajude a instalar o app DashHub Companion e a parear, seguindo https://github.com/alexistb2904/DashHub/blob/main/docs/screens/android.md. O Mac e o tablet precisam estar na mesma rede Wi-Fi.
10. Confira o resultado: leia a porta em ~/Library/Application Support/com.dashhub.desktop/settings.json, confirme que http://127.0.0.1:PORTA/api/manifest responde, que o deck.json tem as telas shclaude, shmapa e shmac, e que o dashhub.log mostra "alerta" em "Extensions on". Depois peça para eu confirmar no tablet que as três telas aparecem.
11. Ofereça trocar os atalhos da tela "Mac e música" pelos sites e apps que eu uso. Eles podem ser editados no editor do DashHub, pelas ações "Focar aba do Firefox" e "Trazer um app para a frente".

Termine com o que está funcionando, o que não está e o que ainda falta eu fazer.
````

## Instalar à mão

1. Instale o [DashHub](https://github.com/alexistb2904/DashHub/blob/main/docs/getting-started/install.md) e abra uma vez.
2. Instale o Claude Alerta:

   ```sh
   git clone https://github.com/ccorgz/claude-alerta.git
   bash claude-alerta/macos/instalar.sh
   ```

3. Encerre o DashHub, monte o SideHub.app e instale a extensão:

   ```sh
   git clone https://github.com/ccorgz/sidehub.git
   cd sidehub
   python3 sidehub.py app
   python3 sidehub.py install
   ```

4. Abra o **SideHub** em Aplicativos e aplique o tema e as telas:

   ```sh
   python3 sidehub.py theme
   python3 sidehub.py layout
   ```

5. Ligue o **SideHub** em **Ajustes do Sistema → Privacidade e Segurança → Acessibilidade**.
6. Pareie o tablet com o [app DashHub Companion](https://github.com/alexistb2904/DashHub/blob/main/docs/screens/android.md).
7. Opcional, para o volume só do Firefox: `bash music-volume/install.sh`

As suas telas continuam onde estão. Cada mudança salva uma cópia delas em `~/Library/Application Support/com.dashhub.desktop/`, com o nome `deck.before-sidehub-….json`.

**Atualizar:** `git pull`, encerre o SideHub, rode `python3 sidehub.py app` e `python3 sidehub.py install` de novo e abra. Depois de uma atualização do próprio DashHub, o `app` traz o nome SideHub de volta; o macOS então pede para ligar a Acessibilidade de novo.
**Remover:** `python3 sidehub.py uninstall`, apague as três telas no editor, encerre o SideHub, mova o SideHub.app para a Lixeira e volte a abrir o DashHub.

## Deixe com a sua cara

- **Atalhos:** no editor do DashHub, selecione um botão e troque a ação. *Focar aba do Firefox* pede o nome e o endereço do site; *Trazer um app para a frente* pede um aplicativo do Mac.
- **Ícones:** as telas usam os ícones do próprio DashHub. Você pode enviar as suas imagens pelo editor.
- **Posição e tamanho:** segure qualquer bloco no tablet ou toque em *Organizar*.

## Privacidade

Tudo acontece entre o seu Mac e o seu tablet, na sua rede.

- A extensão lê arquivos locais do Claude Code e do Claude Alerta. O tablet recebe títulos, estados e resumos curtos das suas conversas, então **quem olhar para ele consegue lê-los**.
- Para focar uma aba, ela lê os títulos e endereços das abas abertas no Firefox. Só o site pedido é usado, e nada é guardado.
- Quando uma música vem sem capa, o título e o artista são procurados no iTunes e no Deezer. Dá para desligar nos ajustes da extensão. As letras vêm do DashHub, que as procura na internet.

## Limites conhecidos

- **O ditado fora do Claude** precisa de uma versão do Claude Alerta com voz, que ainda não foi publicada. Dentro do app do Claude, o botão de microfone funciona sem ela.
- O macOS informa uma fonte de áudio por navegador. Se outra aba do Firefox tocar um som, ela toma o lugar da música até a música voltar a tocar.
- Os atalhos de abas funcionam só com o Firefox.
- O app do Android do DashHub mantém o nome e o ícone dele, DashHub Companion. O `android/rebrand.py` transforma uma cópia do código dele em um app SideHub, que você mesmo gera com o SDK do Android. O logotipo original ainda aparece por um instante enquanto o app do Mac abre.
- Uma atualização do DashHub pode mudar algo de que a extensão depende. Se um bloco parar de funcionar, [abra uma issue](https://github.com/ccorgz/sidehub/issues) com a sua versão do DashHub.

## O que tem aqui

| Pasta | |
|---|---|
| `extension/alerta/` | A extensão do DashHub: sessões, mapa, gráfico, microfone, abas e gestos da música |
| `theme/` | Cores, fundo e fonte |
| `layout/` | As três telas |
| `music-volume/` | Pequeno app em Swift que muda só o volume do Firefox |
| `app/` | Logotipo e ícones do SideHub |
| `android/` | Opcional: coloca o nome e o ícone do SideHub no app Android do DashHub |
| `sidehub.py`, `rebrand.py` | Instalador, e o passo que monta o SideHub.app |

## Créditos e licença

- **[DashHub](https://github.com/alexistb2904/DashHub)**, © 2026 Alexis Thierry-Bellefond, MIT. É ele que torna tudo isto possível. A licença está em [`licenses/DashHub-MIT.txt`](licenses/DashHub-MIT.txt).
- **[Inter](https://github.com/rsms/inter)**, © The Inter Project Authors, SIL Open Font License 1.1, em [`licenses/Inter-OFL.txt`](licenses/Inter-OFL.txt).
- O SideHub é um projeto pessoal, sob a [licença MIT](LICENSE). Não tem vínculo com o DashHub, a Anthropic nem as outras marcas citadas, e não é endossado por eles. Claude é marca da Anthropic.
