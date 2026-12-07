# Arquitetura

```
desktop.py ──▶ kliqo/app.py (Window: monta telas, timers, preferências e widget)
                 │
                 ├─ Interface
                 │    theme.py     tokens de cor, fonte Inter, folha de estilo, sinal de troca de tema
                 │    ui.py        componentes: Button, Icon, Chip, Switch, SettingRow, EmptyState, Toast…
                 │    shell.py     Titlebar e Sidebar (barra lateral retrátil)
                 │    charts.py    Plot (base) e DailyChart
                 │    insights.py  página Insights (Calendar, Trends) e funções de agregação
                 │    conversations.py  página Conversas e ranking por intervalo de datas
                 │    about.py     página Sobre
                 │    widget_position.py  posição na borda, RailGrip e QuotaButton
                 │    native.py    ajustes de janela no macOS (painel não ativável, barra de título sobreposta)
                 │
                 └─ Dados (sem interface)
                      usage.py          leitura dos registros locais, duplicatas e metadados
                      claude_session.py consulta das cotas do Claude e Chaves do macOS
                      claude_status.py  leitura do status line do Claude Code
                      formatting.py     números no padrão brasileiro
```

## Interface
- **Tokens**: `theme.LIGHT` e `theme.DARK` são os mesmos do Kliqo Downloader (`src/assets/main.css`), convertidos de OKLCH. Não use cores soltas no código: leia `theme.current()` ou use os papéis da folha de estilo.
- **Papéis de texto**: `ui.label(texto, papel)` com `pageTitle`, `pageSubtitle`, `cardTitle`, `stat`, `field`, `muted`, `body`, `caption`, `value`, `code`, `group`.
- **Botões**: `ui.Button(texto, ícone, variante)` com `outline` (padrão), `primary`, `secondary` e `ghost`; tamanhos `sm` e `icon`.
- **Ícones**: Lucide em `assets/icons`, coloridos por token (`ui.Icon("clock", "muted_foreground")`). Para um ícone novo, gere o SVG a partir do pacote `lucide` e salve com `stroke="currentColor"`.
- **Troca de tema**: `theme.apply(dark)` aplica paleta e folha de estilo e emite `theme.bus().changed`; componentes pintados à mão se conectam a esse sinal.
- **Layout responsivo**: `Window.reflow()` recolhe a barra lateral abaixo de 960 px, empilha colunas e ajusta margens. `SettingRow` empilha rótulo e controle abaixo de 560 px.

## Dados
- Toda leitura de arquivos (`usage.collect`) e a consulta ao Claude rodam em `ThreadPoolExecutor`; a thread da interface só consulta o resultado (`Window.poll`).
- `collect()` devolve, por ferramenta, `(eventos, fonte_disponível, arquivos_com_falha, cotas)`. Fonte ausente fica `False`; a interface mostra "Indisponível" ou "—", nunca zero inventado.

## Segurança e privacidade
- A `sessionKey` só é enviada para `claude.ai/api`, sem redirecionamentos. No macOS fica no Chaves; nos demais sistemas, em memória.
- Nenhum outro dado sai do dispositivo. Os títulos e projetos vêm dos metadados locais e não são copiados.
