# Mega IP — rede de sinalização digital

## Arquitetura
- Um CMS Flask/SQLite na intranet; um executável Windows por computador.
- Identidade persistente por instalação e descoberta de saídas Windows. Aprovação administrativa antes de programação central.
- Destinos: comum, grupo/local, dispositivo, tela individual. A regra mais específica substitui integralmente as herdadas. O videowall é um destino atômico para preservar sincronismo e os indicadores do IXC.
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
- Não são capturas físicas. O videowall permanece com sua prévia existente.
- A reprodução de mídias independentes usa um renderer por saída, com cache separado e sem exigir WebView2. Não usar muitas saídas independentes no PC fraco do videowall.
- Os clipes ficam limitados a 120 segundos; imagens a 10 segundos. A troca de clipes pode mostrar a logo durante inicialização. Sem rede, a programação permanece válida por até 45 segundos desde o último check-in; após isso, logo ou programação legada. Ainda não há calendário por dia/horário ou reprodução offline prolongada. 
- Referências: https://www.screenly.io/docs/playlists/overview/what-a-playlist-is/ e https://xibosignage.com/training .
