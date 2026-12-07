# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões seguem [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado
- Filtro de período **Hoje** em Conversas e Insights; o intervalo aparece como "Hoje · dd/mm/aaaa".

### Alterado
- O aplicativo passa a se chamar **kliqo-ia-monitor**: barra de título, barra lateral, widget, página Sobre e pacote (`dist/kliqo-ia-monitor.app`, `kliqo-ia-monitor.exe`). As preferências salvas e a sessionKey no Chaves do macOS são mantidas.

## [0.1.0] - 2026-12-03

### Adicionado
- Identidade visual do Kliqo Downloader: tokens de cor (paleta neutra fria com destaque índigo), fonte Inter empacotada, cantos de 12 px e componentes no padrão shadcn (cartões, indicadores, selos, interruptores, linhas de configuração, estados vazios e avisos breves).
- Barra de título integrada: no macOS os botões da janela ficam sobre a barra superior.
- Barra lateral com ícones Lucide, grupos **Monitor** e **Configuração**, rodapé com estado da última leitura e versão. Recolhe para 68 px com ⌘B / Ctrl+B e automaticamente em janelas com menos de 960 px.
- Página **Sobre** com versão, fontes de dados detectadas, compromissos de privacidade e informações do sistema.
- Ícone do aplicativo e logotipo no estilo do Downloader.
- Testes automatizados (pytest) para coleta, duplicatas, dados ausentes, agregação por data, posição do widget, validação da sessionKey e um teste de fumaça da interface.
- CI no GitHub Actions para Linux, Windows, macOS Intel e Apple Silicon.
- Documentação em `docs/` (arquitetura, desenvolvimento e roteiro), licença MIT e este changelog.

### Alterado
- `app.py` dividido em módulos: `theme`, `ui`, `shell`, `charts`, `native`, `about` e `formatting`.
- Tema padrão para novas instalações passa a seguir o sistema e acompanha a troca de tema do sistema em tempo real.
- Cores das ferramentas legíveis nos dois temas (Claude Code, Codex e Gemini CLI).
- Navegação da barra lateral também responde ao acionamento por acessibilidade (VoiceOver).

### Removido
- Fundo com brilhos e grade e o estilo de vidro da versão anterior.
