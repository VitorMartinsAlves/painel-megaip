# Comerciais em vídeo

A animação natalina foi retirada. O Docker contém FFmpeg e FFprobe; não há download de imagens no build. A biblioteca e os arquivos ficam em /data/commercials (volume painel-data), separados dos indicadores.

## Operação
1. Abra **Comerciais em vídeo** na administração.
2. Selecione um ou mais arquivos (MP4, MOV, MKV e outros formatos que o FFmpeg consiga ler). Envie. A conversão roda em fila, um arquivo por vez.
3. Quando estiver pronto, use Prévia, Renomear, Habilitar e as setas de ordem.
4. Configure o intervalo (15 minutos por padrão), marque Reprodução automática e salve. Cada intervalo toca um vídeo completo; a ordem é circular. O primeiro começa depois de um intervalo. Exibir agora tem 15 segundos de antecedência para cache. Parar e desativar retorna aos indicadores.
5. A programação inicia desativada na migração. Nenhum vídeo é publicado automaticamente.

## Player
O Windows continua usando as 13 janelas e o mapeamento existentes. O vídeo é baixado e verificado por SHA-256 antes de ser exibido. O cache é limitado a aproximadamente 500 MB e a antecipação da próxima mídia é de até três minutos. O player executa um renderer C++ nativo incorporado ao executável: Media Foundation, Direct3D 11 e uma única swap chain DXGI compartilhada pelas 13 árvores DirectComposition. Não utiliza PowerShell, WPF, WARP, nem 13 decodificadores. O comercial é uma única imagem contínua distribuída pelas 12 telas inferiores, sem espelhamento. O painel 01 exibe a logo branca da Mega IP sobre preto durante a reprodução, sem decodificar vídeo. O mapa físico usa painel 01 centralizado acima da grade 4×3 (ordem 4,8,9,6 / 5,10,7,12 / 3,2,11,13), em coordenadas de referência 1920×810 para a grade inferior. Cada janela recebe seu recorte por ID de painel, independentemente da posição no desktop Windows. O preenchimento central preserva a proporção do vídeo e pode cortar as bordas; o painel superior é independente. Recomenda-se conteúdo produzido para essa proporção e manter textos/logos na área visível. Som desligado. Não precisa instalar codecs externos quando o Windows suporta H.264, mas instalações Windows N podem precisar do Media Feature Pack. O browser usa HTML video recortado pelo mesmo mapa físico, com pré-carregamento; não oferece a mesma garantia de cache local que o player nativo.

A conversão limita a reprodução a 1080p/24 FPS, H.264, yuv420p, sem áudio, até 5 Mb/s. Originais de até 8K são aceitos se válidos e dentro dos limites. Arquivos existentes continuam válidos, inclusive a 30 FPS; não é necessário reenviá-los. A resolução de saída dos monitores não muda: cada região do quadro 1080p é ampliada pelo compositor para a resolução de sua tela, sem fallback 480p. O renderer requer Windows 8+ com DirectComposition e drivers Direct3D 11 compatíveis. Se a GPU não inicializar, a memória cair abaixo do limite ou não houver avanço de quadros, retorna aos indicadores. Telemetria mostra a taxa de submissão à swap chain, não FPS físico de cada monitor. A conversão não garante fluidez em qualquer equipamento: GPU, drivers, largura de banda, carga de composição de 13 saídas e codecs do Windows devem ser validados. A reprodução com erro, sem arquivo ou sem avanço retorna aos indicadores, sem travar o loop principal. Não há renderização natalina.

## Atualização
Na pasta do servidor:
    git pull
    docker compose up -d --build

Não execute docker compose down -v. Preserve o volume de dados. O player automático existente baixa o novo executável do servidor quando estiver ocioso, desde que auto_update esteja habilitado e o servidor seja confiável. Caso não esteja, reinstale apenas o executável atualizado preservando player.json. Atualização pode fechar e reabrir as janelas; programe a mudança fora do horário crítico.

## Teste de aceitação na sala
Envie vídeos de 15 e 30 segundos, incluindo um arquivo 4K. Verifique a conversão, teste manualmente, depois teste duas rotações. Confira os 13 monitores, consumo de CPU/GPU, ausência de travamentos, retorno aos indicadores, perda de rede e reinício do servidor. O CI não reproduz a GPU e a topologia física da instalação.

## Atualização sem intervenção no PC
O binário nativo de 32 bits é incorporado em MegaIP.Player.exe, compatível com o limite de 4 MB do atualizador existente. A atualização verifica a presença e inicialização do helper antes da troca. Na primeira exibição, o helper é extraído para a pasta de cache local com SHA-256. Nenhum runtime externo ou instalação de codec é incluído; depende da Media Foundation já presente no Windows. O CI verifica compilação e execução do helper, mas o suporte real da GPU e dos adaptadores do videowall só pode ser medido no PC de destino.

A tela de diagnóstico exibe os quadros submetidos, descartes por fila ocupada e o último resultado do renderer, inclusive após voltar aos indicadores. Não confundir esses contadores com medição de FPS de cada saída física. O smoke test de vídeo executa em GPU compatível quando disponível no CI; caso contrário informa explicitamente que foi ignorado.

O mapa físico reutiliza as medidas aproximadas do layout anterior, sem calibração de bordas presencial. A resolução efetiva de cada recorte é inferior à do arquivo inteiro; um único vídeo 1080p distribuído pela parede não equivale a 1080p por monitor. A qualidade foi mantida nesse limite por causa do hardware de destino.

## Prévia administrativa
Em Prévia dos telões, Todos os painéis abre /display/0, que incorpora as 13 páginas reais /display/1 a /display/13 em iframes na disposição física. Clicar em um painel mostra somente sua página. Não há vídeo adicional simulando a parede, captura física nem streaming do Windows. Os comerciais nas páginas seguem o relógio do servidor e não exibem controles de reprodução. O custo de decodificação das 12 páginas durante um comercial fica no navegador administrativo; as páginas incorporadas não fazem pré-cache do próximo vídeo. Fechar a prévia libera os iframes. A prévia não comprova a saída física do player nativo. Em Comerciais em vídeo, Prévia abre uma simulação local com reprodução, pausa, busca e seleção de todos ou um painel. A grade inferior é 64:27; o preenchimento proporcional corta as bordas de vídeos de outras proporções. A simulação nunca ativa a programação.

A logo comercial foi reconstruída em vetor a partir do símbolo branco já embutido no projeto, evitando ampliar diretamente o PNG de 195 × 118. O vetor é uma reconstrução, não o arquivo-mestre oficial da empresa.

## Playlists do telão
O Telão principal e videowalls cadastrados podem exibir somente indicadores, alternar indicadores com mídias completas ou repetir continuamente uma playlist da biblioteca. O painel superior conserva a logo durante cada mídia; as 12 telas inferiores continuam compartilhando uma única superfície. Não há mudança no mapeamento. Mídias de conteúdo padrão de até 30 minutos são suportadas (a classificação Comercial continua limitada a 120 segundos para a rotação antiga). A biblioteca aceita até 200 mídias, sujeita ao orçamento de disco existente de 3 GB e espaço livre; a playlist pode usar toda a biblioteca.

Para novos modos, atualize primeiro o Docker e deixe o player Windows ocioso para receber a versão de protocolo 4. Se a atualização automática não estiver habilitada, atualize o executável sem alterar player.json. Enquanto uma playlist contínua estiver rodando, atualizações do executável continuam esperando uma pausa: selecione Só indicadores antes de uma futura atualização. O player usa cache de aproximadamente 1 GB, pré-baixa os próximos arquivos sem abrir outro decoder e continua usando H.264 1080p/24 FPS. No caso de indisponibilidade ou falha de mídia, os indicadores continuam como retorno seguro. Trocas entre mídias podem ter uma breve transição por inicialização do decoder; loop de um único vídeo não reinicia o processo. O consumo sustentado de GPU deve ser medido no computador físico.
