# kliqo-ia-monitor

O kliqo-ia-monitor é um aplicativo desktop de monitoramento local em Python e PySide6. A interface usa português do Brasil e a identidade visual da Kliqo. O aplicativo reúne consumo de tokens, cotas disponíveis e mensalidades cadastradas de Claude Code, Codex e Gemini CLI.

## Onde trabalhar

- Leia `docs/ARCHITECTURE.md` antes de alterar o código. Registre mudanças relevantes no `CHANGELOG.md`; a versão fica em `kliqo/__init__.py`.
- `desktop.py` é o ponto de entrada. `kliqo/app.py` monta as telas, o widget e as preferências salvas com QSettings.
- `kliqo/theme.py` guarda os tokens de cor, a fonte Inter e a folha de estilo. `kliqo/ui.py` reúne os componentes (Button, Icon, Chip, Switch, SettingRow, EmptyState, Toast). `kliqo/shell.py` tem a barra de título e a barra lateral; `kliqo/about.py`, a página Sobre; `kliqo/native.py`, os ajustes de janela do macOS.
- `kliqo/usage.py` lê os registros locais, trata duplicatas e normaliza eventos de uso e metadados de conversa.
- `kliqo/insights.py` agrega os tokens por data, ferramenta e modelo. `kliqo/conversations.py` usa os eventos locais para ordenar conversas no período escolhido.
- `kliqo/claude_session.py` consulta as cotas do Claude com a chave fornecida pelo usuário. `kliqo/claude_status.py` reúne utilitários de leitura de dados locais do Claude.
- `kliqo/widget_position.py` define a faixa lateral e sua posição em relação ao monitor. Os logos e ícones estão em `kliqo/assets`.

## Identidade visual

- O visual segue o Kliqo Downloader (`../kliqo-downloader/src/assets/main.css`). Use os tokens de `theme.py` e os componentes de `ui.py`; não escreva cores soltas nem folhas de estilo locais, exceto a cor de cada ferramenta (`theme.PROVIDER_COLORS`).
- Ícones são Lucide, em `kliqo/assets/icons`, coloridos por token. Títulos de página usam o cabeçalho criado por `Window.page()`; configurações usam `SettingRow` dentro de cartões com `card_header`.

## Comportamentos do produto

- Diferencie a contagem de tokens dos registros locais dos percentuais de cota da assinatura. Use a janela de 5 horas ou semanal da fonte ao mostrar uma cota. Uma cota indisponível deve aparecer como indisponível, sem exibir zero como substituto.
- A semana começa na segunda-feira, no horário local. Ao filtrar uma conversa por data, some somente o consumo registrado no intervalo escolhido. Exiba projeto e título quando estiverem disponíveis nos metadados e preserve a identificação da ferramenta de origem.
- Mantenha o widget resumido a ferramentas, cotas e horários de renovação disponíveis. As contagens de tokens ficam no painel, em Insights e em Conversas.
- Preserve a seleção independente de ferramentas no painel e no widget, os modos flutuante e de borda e a posição salva. Mantenha independentes os intervalos de atualização dos registros locais e das cotas do Claude. A ação manual **Atualizar** deve funcionar com a coleta automática desativada.
- Faça a leitura de arquivos e as consultas de rede fora da thread da interface. Mantenha seletores, gráficos e listas responsivos em janelas estreitas e nos temas claro e escuro.
- Use a `sessionKey` fornecida pelo usuário somente na consulta de uso do Claude. No macOS, preserve o armazenamento no Chaves do macOS. Nos demais sistemas, a chave fica em memória durante a execução. Mantenha a chave fora do `.env`, de logs, mensagens de erro e dados de teste. Use apenas os metadados e as contagens necessários ao monitoramento.

## Executar, verificar e empacotar

- Use Python 3.10 ou superior. Instale as dependências com `python -m pip install -r requirements.txt` e execute `python desktop.py` na raiz.
- Instale as ferramentas de teste com `python -m pip install -r requirements-dev.txt`. Verifique com `python -m compileall -q kliqo desktop.py` e `python -m pytest`; os testes usam pastas e preferências temporárias e não podem ler registros reais nem a sessionKey. Para mudanças de coleta, verifique registros de exemplo com dados ausentes e duplicados. Para mudanças na interface, verifique os controles afetados e os fluxos relacionados, incluindo a prévia do widget quando aplicável.
- Consulte a seção **Gerar o pacote local** do README e os comentários do `.env` para os comandos por sistema. Execute o PyInstaller no sistema de destino, com Python da arquitetura desejada.
- Gere os artefatos diretamente em `dist`, sem subpastas por versão ou funcionalidade. O caminho de entrega no macOS é `dist/kliqo-ia-monitor.app`. No Windows e no Linux, o pacote inclui a pasta `dist/kliqo-ia-monitor` com as dependências.
- Ao entregar um build, verifique sua abertura e informe o sistema e a arquitetura efetivamente testados. O histórico de validação deste projeto é macOS Intel.
