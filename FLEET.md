# Mega IP — rede de sinalização digital

## Arquitetura
- Um CMS Flask/SQLite na intranet; um executável Windows por computador.
- Identidade persistente por instalação e descoberta de saídas Windows. Aprovação administrativa antes de programação central.
- Destinos: comum, grupo/local, dispositivo, tela individual. A regra mais específica substitui as herdadas; opcionalmente inclui os comerciais comuns na sua lista. O videowall é um destino atômico para preservar sincronismo e os indicadores do IXC.
- A biblioteca existente é reutilizada. Imagens PNG/JPEG são convertidas em clipes silenciosos de 10 segundos; vídeos verticais mantêm até 1080 × 1920. H.264 24 FPS. Nenhum streaming de tela.
- Loop normal em monitores independentes; comerciais periódicos têm prioridade. Sem programação, logo. O videowall preserva os indicadores entre comerciais; sem regra central, usa a programação legada.
- Identidade local em %LOCALAPPDATA%\MegaIP; não copiar esse arquivo entre PCs. Segredo armazenado como hash no servidor. HTTP da rede interna não oferece confidencialidade; usar HTTPS em redes não confiáveis.

## Instalação e operação
1. Atualizar Docker preservando volume. Player existente com auto-update recebe o binário.
2. No novo PC, executar setup.ps1 com o endereço do servidor. O instalador escolhe modo independente para topologias que não sejam de 13 telas. A configuração existente do videowall é preservada.
3. Em Dispositivos e telas, aprovar, renomear e definir grupo (ex.: Corredor).
4. Enviar vídeos/imagens na biblioteca. Após conversão, escolher um destino, montar a lista normal e/ou comerciais e publicar.
5. Remover regra própria restaura herança. Para não reproduzir conteúdo herdado, publicar uma regra vazia.

## Limitações e validação
- Não são capturas físicas. O videowall permanece com sua prévia existente. Cada saída independente tem uma página de prévia autenticada, proporcional ao conteúdo publicado.
- A reprodução de mídias independentes usa um renderer por saída, com cache separado e sem exigir WebView2. Não usar muitas saídas independentes no PC fraco do videowall.
- Comerciais ficam limitados a 120 segundos. Mídias de programação normal permitem até 30 minutos, 512 MiB de origem e 480 MiB após conversão; imagens continuam a 10 segundos. Selecione o tipo na biblioteca antes do upload. Mídia normal não pode ser ativada como comercial legado nem entrar na lista de anúncios. O player independente mantém cache de até 1 GiB por saída; o videowall mantém o limite anterior. A conversão conserva a duração e a orientação, sem áudio como antes. A troca de clipes pode mostrar a logo durante inicialização. Sem rede, a programação permanece válida por até 45 segundos desde o último check-in; após isso, logo ou programação legada. Ainda não há calendário por dia/horário ou reprodução offline prolongada. 
- Referências: https://www.screenly.io/docs/playlists/overview/what-a-playlist-is/ e https://xibosignage.com/training .

O frontend reutiliza o PNG branco anteriormente incorporado ao projeto, sem redesenho da marca. O asset original tem resolução limitada. Backups existentes são de indicadores, não incluem regras e cadastro da frota; faça backup do volume completo.

### Progresso de conversão
A biblioteca mostra o percentual calculado pelo tempo de mídia já codificado e a estimativa restante pela velocidade informada pelo FFmpeg. A interface consulta a API no ciclo existente de 5 segundos. A fase de validação permanece em 99%; somente após verificar e publicar o arquivo o status muda para pronto. Não há captura nem processamento adicional nos players. Se o servidor reiniciar, a conversão pendente é recolocada na fila e seu progresso reinicia.

### Operação e confirmação
Telas e programação mostra uma prévia integrada da saída escolhida e o estado retornado pelo player (download, início, reprodução ou falha). Prévia ao vivo também permite selecionar a tela vertical. A prévia é conteúdo publicado, não captura. O protocolo 3 reporta estado a cada 5 segundos, corrige diferença de relógio em modo independente e permite atualizar o executável mesmo com playlist contínua (reinício breve). Uma playlist normal de uma única mídia utiliza loop nativo, sem recriar o renderer a cada ciclo; comerciais interrompem o loop. O player registra encerramentos e ignora fechamento acidental de janela. ESC continua sendo saída intencional.

### Compatibilidade do Windows
O build Docker usa as assemblies de referência do .NET Framework 4.5, em vez das APIs estendidas do runtime Mono. O pré-teste de atualização e o self-test exercitam a leitura do heartbeat do renderer, evitando instalar binários que chamem overloads incompatíveis. O requisito de sistema gráfico continua sendo Windows compatível com Media Foundation e DirectComposition/D3D11; o alvo de compilação gerenciado não implica suporte a versões antigas do Windows.
