# Central de telas — React + TypeScript

A administração em /admin é compilada pelo Vite, com React, TypeScript estrito e componentes separados por domínio. O servidor Flask e o banco SQLite permanecem os mesmos. O Docker compila e serve os assets localmente, sem CDN. Os endpoints /display e /fleet-display continuam leves e independentes do CMS, preservando o player Windows. /admin/legacy é a interface anterior para recuperação durante a migração; não é o fluxo padrão.

## Fluxo diário
- Visão geral: estado da rede e ações frequentes.
- Telas: aprovar, editar nome/local, abrir prévia e escolher programação.
- Programação: escolher destino, selecionar mídias da biblioteca, ordenar, publicar; confirmação reportada pelo player ao lado da prévia. Regras comuns e específicas continuam respeitando o backend.
- Biblioteca: separar conteúdo padrão de comerciais antes do upload; acompanhar conversão e prévia.
- Prévia ao vivo: escolher destino, painel individual ou videowall.
- Indicadores e administração separados da operação de sinalização.

As prévias não capturam a saída física. A confirmação do player é independente. Sem mudança no executável, no mapeamento ou no volume de dados.

## Desenvolvimento
Node 22: cd frontend; npm install; npm run build. Execute Flask normalmente; /admin usa os assets compilados. Sem build, o servidor usa a interface legada (útil no ambiente de teste Python).

## Referências de UX
- Nielsen Norman Group: https://www.nngroup.com/articles/ten-usability-heuristics/ (visibilidade, prevenção de erros, reconhecimento).
- https://www.screenly.io/docs/get-started/first-screen/create-your-first-playlist/ (biblioteca, playlist, destino).
- https://xibosignage.com/cms (controle central, gestão de telas).

Não foi realizada pesquisa com usuários reais da Mega IP; decisões de design devem ser validadas na operação.

A biblioteca gera miniaturas JPEG no servidor para novas mídias, sem decodificar todos os vídeos no navegador; arquivos antigos continuam com ícone até novo envio. A prévia geral conserva as páginas individuais para os indicadores e, durante comerciais publicados, usa uma única superfície de vídeo sincronizada, sem controles e sem captura. O player Windows não é alterado. Os testes de navegador cobrem cadastro/aprovação, upload, programação, prévia e edição de indicador.

### Destinos de programação
Seletor visual por categoria: telões, TVs/monitores, grupos e todas as telas. O destino fixo Telão principal usa a regra wall-default, entregue por /api/state mesmo sem registro do PC. Sem essa regra, a rotação antiga permanece. Para videowalls cadastrados, regras individuais prevalecem sobre wall-default, que prevalece sobre grupo/comum. O telão principal pode incluir comerciais comuns explicitamente. TVs independentes nunca herdam wall-default. A prévia não confirma a reprodução física.

### Programação dos telões
Em **Telas → Telão principal → Programar telão** (ou em **Programação → Telões**), escolha um de três modos:

- **Só indicadores:** vendas e cancelamentos sem interrupções.
- **Indicadores e vídeos:** escolha a duração dos indicadores (10 segundos a 4 horas) entre cada mídia; os vídeos são reproduzidos completos, na ordem da playlist.
- **Só vídeos e imagens:** escolha uma ou várias mídias; ao final, a sequência recomeça automaticamente. Um único vídeo utiliza loop nativo sem reiniciar o decoder.

O editor permite buscar, selecionar várias mídias (inclusive comerciais já existentes), alterar a ordem e remover arquivos. O resumo calcula a duração de um ciclo; a prévia mostra o conteúdo publicado, não o rascunho. A mudança é aplicada pelo servidor após publicação, com 15 segundos de antecedência para cache. Regras antigas com comerciais por intervalo são mantidas até que o operador escolha um modo novo. A regra própria de outro videowall continua a prevalecer. TVs independentes não herdam a programação do telão.

A organização usa como referência o padrão de playlists e seleção de destino do [ScreenCloud](https://help.screencloud.com/en/articles/10120006-screencloud-studio-playlists) e [Yodeck](https://www.yodeck.com/docs/user-manual/how-to-create-content-for-your-yodeck-screens-a-comprehensive-guide/), adaptado aos três casos de uso da Mega IP. Não foi validada com operadores reais.
