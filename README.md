# Painel Mega IP

Sinalização digital interna: 12 monitores mensais Full HD e um painel consolidado 4K. Cada painel pode ser publicado ou ocultado individualmente; o player nativo consulta o servidor uma vez a cada 5 segundos e redesenha apenas os painéis afetados.

## 1. Servidor (em outra máquina, recomendado)

Na rede interna, copie `.env.example` para `.env`, defina uma senha administrativa forte e execute:

```sh
docker compose up -d --build
```

Abra `http://IP_DO_SERVIDOR:8080/admin` no seu PC. O banco SQLite fica no volume `painel-data`. Não exponha a porta à internet. HTTP é adequado somente a uma rede interna confiável; para redes não confiáveis use HTTPS via proxy reverso e configure COOKIE_SECURE=1. A leitura dos indicadores é pública na LAN; somente a edição exige login.

Alternativa Windows sem Docker: instale Python 3.12, copie `.env.example` para `.env`, ajuste a senha, e execute `powershell -ExecutionPolicy Bypass -File windows/start-server.ps1`. Permita TCP 8080 no firewall somente para a rede privada autorizada. O servidor deve preferencialmente ficar em outro computador da LAN. O Windows das TVs executa somente o player; não precisa de Docker, Python, Git ou navegador.

## 2. Windows conectado às 13 telas

### Instalação em um clique (Mega IP)

Baixe o artefato `megaip-windows-player` de uma execução aprovada da main, extraia todos os arquivos para uma pasta permanente (por exemplo `C:\MegaIP`) e execute **Instalar-MegaIP.cmd** na sessão do usuário das TVs. Não execute de dentro do ZIP. O instalador verifica o servidor padrão `http://192.168.99.150:8080`, detecta as 13 saídas independentes, identifica a 4K e associa os 12 meses pela grade 4 × 3 (não pela numeração DISPLAYn), grava `player.json`, instala o atalho de inicialização e abre o player. Não altera resolução, projeção, disposição ou monitor principal. Não precisa de acesso administrativo, Git, Python ou Docker no Windows das TVs.

Se a topologia não corresponder à referência, interrompe sem gravar configuração. Para outro servidor, use `powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Server http://IP:8080`. Em uma reinstalação, feche o player com ESC; o script preserva o mapeamento já salvo se válido (use `-Remap` para recalcular). `-NoStart` e `-NoAutostart` permitem verificar/configurar sem iniciar ou cadastrar o atalho. O atalho depende da pasta extraída permanecer no mesmo local. Valide visualmente as 13 telas na primeira instalação.

### Instalação manual / diagnóstico

**Mantenha a configuração de vídeo atual do Windows.** Não altere o modo de projeção (Win+P), a disposição, o monitor principal ou as resoluções para instalar o player. Ele utiliza somente as saídas independentes que o Windows já disponibiliza via `Screen.AllScreens`, posicionando as janelas pelos limites existentes (`Screen.Bounds`). A disposição original da Mega IP, com os 12 monitores em grade 4 × 3 e a tela 1 à direita, é compatível desde que as 13 saídas estejam ativas e acessíveis individualmente. Se houver espelhamento ou um controlador que exponha várias TVs como uma única saída lógica, o player não consegue separá-las automaticamente. Confira as saídas sem modificar a configuração, no PowerShell da sessão local:

```powershell
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Screen]::AllScreens | Select-Object DeviceName, Primary, Bounds
```

A numeração `DISPLAYn` deve ser conferida com o identificador; não assuma que coincide com os números mostrados nas configurações do Windows.

 Copie apenas a pasta `windows` para o computador das TVs (ou baixe o artefato `megaip-windows-player` do GitHub Actions). O player é um único executável WinForms/GDI+ para Windows 10/11 com .NET Framework 4.x, sem navegador, Python, Docker ou dependências NuGet. Se usar o artefato, não precisa compilar. Caso use o código-fonte, execute:

```powershell
powershell -ExecutionPolicy Bypass -File windows/install-player.ps1
```

Da raiz do projeto (ou ajuste os caminhos se copiou apenas a pasta):

```powershell
Copy-Item windows/player.example.json windows/player.json
powershell -ExecutionPolicy Bypass -File windows/start-player.ps1 -Identify
```

Confirme visualmente os nomes DISPLAYn; a numeração do Windows nem sempre coincide. ESC encerra o identificador. Edite `windows/player.json` com o endereço real do servidor e o mapeamento. O intervalo é ajustável de 3 a 120 segundos (padrão 5). Por padrão o player solicita ao Windows que mantenha a sessão e os monitores ativos enquanto estiver rodando; defina `keep_display_awake: false` no JSON para desativar essa solicitação. Políticas corporativas e desligamento físico ainda podem prevalecer. Depois, execute `MegaIP.Player.exe` diretamente ou:

```powershell
powershell -ExecutionPolicy Bypass -File windows/start-player.ps1
powershell -ExecutionPolicy Bypass -File windows/install-autostart.ps1
```

O player é um processo único, faz uma requisição pequena por intervalo para todas as telas, usa um thread de rede separado da interface e desenha texto/gráficos diretamente no dispositivo de cada tela na resolução configurada. Não usa 13 navegadores, imagens 4K decodificadas, buffers de tela inteira próprios ou animações. As janelas são redesenhadas ao mudar o conteúdo, a conexão, a topologia ou quando o Windows solicita pintura. Os dados anteriores ficam em cache local (%LOCALAPPDATA%\\MegaIP\\state.json) após a primeira publicação recebida. Se uma saída mapeada ficar ausente, as demais continuam funcionando e o player tenta reconstruir as janelas quando a topologia mudar; confira o mapeamento caso o Windows renumere saídas. ESC fecha o player inteiro; Alt+F4 não fecha uma tela isoladamente. Janelas minimizadas, ocultadas ou deslocadas pelo Windows são restauradas na próxima verificação de topologia. Se as saídas ainda não estiverem disponíveis no login, o player permanece ativo e as detecta depois. Diagnóstico de conexão e topologia em `%LOCALAPPDATA%\\MegaIP\\player.log`. Após trocar cabos/adaptadores, valide novamente os nomes DISPLAYn: saídas Full HD renumeradas não são distinguíveis apenas pela resolução.

A sessão gráfica deve permanecer ativa. Desative suspensão e desligamento automático das telas de acordo com a política da empresa. O atalho inicia após login, não antes. Para remover, apague o atalho Painel Mega IP da pasta shell:startup. Para migrar da versão anterior, encerre o player Python antigo antes de iniciar o novo. A pasta .player-venv antiga pode ser excluída, se não for utilizada por outro programa. Não é necessário apagar o banco do servidor.

A prévia web mantém SVG; o player nativo usa GDI+ e pode apresentar pequenas diferenças tipográficas. O consumo real depende das placas/adaptadores, do driver e do compositor do Windows; não foi medido no computador físico.

## Mapeamento inicial (foto)

| Janeiro | Fevereiro | Março | Abril |
|---|---|---|---|
| 4 | 8 | 9 | 6 |
| 5 (Maio) | 10 (Junho) | 7 (Julho) | 12 (Agosto) |
| 3 (Setembro) | 2 (Outubro) | 11 (Novembro) | 13 (Dezembro) |

Monitor 1: gráfico consolidado. A associação pode ser alterada no arquivo do player. As páginas podem ser abertas manualmente em /display/1 até /display/13 para prévia.

## Regras de cálculo

Cada mês possui instalações, cancelamentos principais e adicionais opcionais. O saldo parcial é instalações menos os cancelamentos informados; valores ausentes são omitidos desse cálculo. Campos vazios não são presumidos como zero; um mês sem instalações aparece como pendente. O painel 1 segue a composição original: o primeiro mês selecionado alimenta o gráfico esquerdo (instalações e cancelamentos do mesmo mês) e o contador central de cancelamentos; o segundo mês alimenta o contador central de instalações. O gráfico direito mostra três segmentos: instalações acumuladas, cancelamentos acumulados e restante da meta anual bruta (meta menos instalações, mínimo zero). São três volumes, não uma porcentagem de cumprimento da meta; cancelamentos não reduzem a meta bruta. O slogan destaca MEGA/MEGA IP em verde e os números após hífen no rodapé aparecem em verde, conforme a imagem original; o rodapé tem área delimitada e não invade o foguete. Os textos e valores continuam dinâmicos. Se nenhum cancelamento foi informado, o total correspondente fica indisponível; totais refletem os dados lançados, não uma auditoria do IXC. Os gráficos usam SVG na prévia web e GDI+ no Windows, sem CDN. O ano é configurável; não há histórico anual separado nesta versão. O modo manual é padrão. A integração IXC opcional permite atualizar os resultados mensais a partir das datas contratuais; veja abaixo. Se uma categoria do gráfico estiver indisponível, o anel correspondente fica neutro, preservando as legendas e os valores conhecidos; zero explícito é diferente de ausência. O painel anual não altera o significado da meta já cadastrada.

## Operação

- /admin: login, edição dos 12 meses e meta, seleção de meses e slogan, prévia de todas as telas. Se a sessão expirar durante edição, autentique-se novamente na mesma aba para recuperar o rascunho; não feche/recarregue a aba. A revisão de conteúdo evita sobrescrever um banco restaurado que tenha a mesma versão numérica.
- /display/1 a /display/13: visualizações de somente leitura.
- /healthz: verificação do servidor.
- Em falha de rede, o player preserva os últimos dados recebidos, indica desconexão e tenta novamente; o cache também permite iniciar sem rede após uma carga bem-sucedida.
- Faça backup consistente do SQLite com o serviço parado (volume painel-data ou pasta data local). Preserve o arquivo e a senha em local seguro.
- Testes do servidor: `python -m pip install -r requirements.txt` e `python -m unittest discover -s tests -v`. O CI Windows compila o executável, testa protocolo, cache, invalidação, desenho das 13 telas em bitmaps de teste, loop de mensagens com desconexão/reconexão simulada e comunicação HTTP real com a API Flask. Não substitui o teste físico com as 13 saídas.

O sistema inicia sem números comerciais; preencha os valores oficiais. As fotos contêm números divergentes entre painéis, portanto não foram importados automaticamente.

## Integração IXC opcional

Sem configuração adicional, o modo **Manual** funciona exatamente como antes, sem chamadas ao IXC. Para habilitar o modo **Automático — IXC**:

1. Crie um usuário/token de API dedicado com permissão somente de listagem de `cliente_contrato`, conforme a [documentação oficial](https://api-provedor.ixcsoft.com.br/).
2. Configure `IXC_URL=https://seu-ixc.exemplo` (também aceita o sufixo `/webservice/v1`), `IXC_TOKEN=id:hash` e, opcionalmente, `IXC_SYNC_MINUTES=15` (5 a 1440) no .env do servidor. Não publique o token no Git. Reinicie/recrie o serviço (Docker: `docker compose up -d --build`; Windows: reinicie o servidor). O token permanece no ambiente do servidor; não é retornado ao navegador.
3. Em /admin → Fonte de dados, teste a conexão, selecione Automático — IXC e clique Aplicar modo. A sincronização inicial é imediata; depois, o servidor consulta a cada intervalo configurado. Sincronizar agora solicita uma execução adicional. A integração não altera o IXC.
4. Compare os números com o relatório oficial da empresa **antes de usar o modo automático em produção**. As contagens representam ativações (`data_ativacao`) e todos os cancelamentos (`data_cancelamento`) de contratos, não OS de instalação, clientes únicos ou categorias específicas. Como a classificação dos cancelamentos adicionais não foi definida, eles ficam em branco no modo IXC, sem dupla contagem. Meses futuros ficam em branco. Meta anual, comparação, slogan e rodapé permanecem manuais. Para trocar o ano, volte ao modo manual.
5. Voltar ao modo Manual restaura os resultados mensais manuais anteriores à ativação e interrompe novas consultas automáticas. Uma coleta já em andamento pode concluir suas requisições, mas nunca publica após a troca de modo. O modo fica salvo no SQLite.

A consulta usa GET + `ixcsoft: listar`, filtro de datas e `rp=1`, com autenticação Basic, TLS validado, timeout, sem redirecionamentos e fechamento de cada conexão. São até 24 consultas sequenciais por ciclo (dois totais por mês). Nenhum cadastro de cliente é salvo. A publicação é atômica: se uma consulta falhar, os últimos números válidos permanecem nas telas; o status de erro fica no painel administrativo. O teste confirma conectividade e uma consulta; não substitui a conferência das regras de negócio. Não há alteração no protocolo do player Windows. O servidor padrão usa um único processo; não inicie múltiplos processos do worker apontando para o mesmo banco.

## Tipografia dos painéis mensais

Os nomes dos meses e números são desenhados com os mesmos contornos vetoriais no SVG e no player GDI+. O desenho usa Inter Black (The Inter Project Authors, [SIL OFL 1.1](https://github.com/rsms/inter/blob/master/LICENSE.txt)) como referência, com o numeral 1 e o ponto adaptados ao painel original. Não são distribuídos arquivos de fonte nem é necessário instalar fontes no Windows. Junho e julho usam caixa alta conforme a referência. O tamanho reduz proporcionalmente em números mais longos, sem esticar as letras ou invadir a logo.

## Publicação individual

No /admin, cada um dos 13 painéis possui Publicar e Ocultar (?). Publicar grava apenas o mês selecionado ou as configurações do consolidado; outros rascunhos permanecem na aba. Ocultar altera somente a visibilidade e mantém os valores no banco. Os totais do consolidado continuam incluindo meses ocultos; ocultar não significa excluir dados comerciais. O IXC atualiza os valores conforme o modo selecionado sem reativar telas ocultas. Bancos existentes mantêm a visibilidade original. O player Windows anterior ignora a nova propriedade de visibilidade: atualize o executável com o artefato novo, preservando player.json, para os telões respeitarem Ocultar. O player novo também aceita respostas antigas.

## Campanhas / Video Wall de Natal

A seção Campanha de Natal permite prévia independente, ativação temporária (1, 5, 15, 30 ou 60 minutos) e retorno aos indicadores. A campanha não altera os dados comerciais, as visibilidades nem a revisão dos indicadores. O comando é armazenado no SQLite; expira pelo horário UTC e os players voltam aos indicadores automaticamente. O player nativo também retorna aos indicadores se perder comunicação. Use o player atualizado; versões antigas ignoram a campanha. Não há confirmação de reprodução física no servidor.

O mapa físico, baseado na foto, é separado do mapa de saídas Windows: painel 1 centralizado acima da grade 4 × 3, largura estimada de 1,6 monitores mensais; 12 painéis inferiores na ordem 4,8,9,6 / 5,10,7,12 / 3,2,11,13. A composição virtual tem 1920 × 1266 pixels (topo 768 × 432 em x=576; grade de tiles 480 × 270 a partir de y=456). O player desenha uma única composição GDI+ reutilizável a cerca de 8 quadros/s e distribui os recortes, sem navegador, decodificador ou alteração de resolução. A escala foi escolhida para limitar a carga; a nitidez e fluidez reais precisam ser verificadas na máquina. O mapa físico é aproximado, não uma calibração de molduras ou medidas. A prévia web reproduz a composição; os indicadores continuam usando seus renderizadores originais.

## Importação e exportação

Em /admin → Importar e exportar:

- **JSON:** backup portátil dos indicadores publicados, ano, meta, meses de comparação, slogan, rodapé, visibilidade e fonte de dados. Se o modo era IXC, inclui também os valores manuais anteriores. Por padrão a restauração mantém os números exibidos no backup e muda para modo manual; pode-se escolher os valores manuais originais ou reativar o IXC do backup, se configurado e com ano válido. Reativar IXC pode substituir os números pela próxima coleta. Não inclui segredos do .env, contas, senhas, configuração Windows local ou comandos de campanha ativos.
- **CSV:** exporta 12 meses com cabeçalho ano;mes;instalacoes;cancelamentos;cancelamentos_adicionais, UTF-8 com BOM, separador ponto e vírgula. Edite em Excel ou outro programa e importe os 12 meses (1–12, ano único). Aceita também vírgula como delimitador. Números inteiros sem separador de milhar; branco significa indisponível e zero é explícito. CSV preserva meta, textos, comparação e visibilidade; importa somente em modo manual.
- **Validar e visualizar** não grava nada. Revise os números e confirme **Importar e publicar dados**. A restauração é atômica, exige autenticação/CSRF e revisão válida. A cópia anterior é salva no SQLite na mesma transação e fica disponível para download; somente a última importação é mantida, portanto exporte-a antes de uma nova restauração. Rascunhos não publicados não são exportados. O player existente não precisa ser atualizado para este recurso.

Limite de arquivo de 16 KB. Este backup lógico não substitui o backup do volume SQLite e do .env (armazenados com segurança). Não reativa campanhas anteriores; a campanha corrente, se houver, continua até o encerramento. A configuração de vídeo do Windows não é alterada.

## Atualização automática do player pelo Docker

O Docker compila o executável Windows em uma etapa isolada (Mono); a imagem final contém apenas o binário e o servidor Python. O CI testa no Windows o próprio executável compilado no Docker.

1. No servidor, atualize o repositório e execute `docker compose up -d --build`.
2. Encerre o player antigo com ESC, substitua somente o executável pelo novo artefato aprovado e abra-o novamente. Preserve `player.json` e o atalho de inicialização. Não é necessário cadastrar chave. O player da versão anterior, que exigia chave, precisa desta substituição manual. Arquivos de chave antigos são ignorados.
3. Nas atualizações futuras, basta `git pull origin main` e `docker compose up -d --build` no servidor. O player verifica atualizações após cerca de 30 segundos online e depois a cada cinco minutos. Confere tamanho, cabeçalho executável e SHA-256, faz um pré-teste, fecha suas próprias janelas, substitui atomicamente o executável e reinicia. Se a nova versão não confirmar a inicialização, tenta restaurar a versão anterior e bloqueia novas tentativas para aquele hash. A configuração de monitores permanece intocada.

O atualizador roda somente quando o player está ativo, online e sem campanha em reprodução. Não reinicia automaticamente depois de um ESC normal. A opção `--config` personalizada não habilita o auto-update. Para desabilitar, defina `"auto_update": false` em `player.json` e reinicie o player. Em caso de recuperação manual, mantenha `MegaIP.Player.previous.exe` e consulte `%LOCALAPPDATA%\MegaIP\player.log`.

**Segurança:** a versão sem chave confia no servidor configurado localmente. HTTP é permitido para endereços IP privados RFC1918, IPv6 ULA ou loopback; para outros endereços e nomes DNS, utilize HTTPS com certificado válido. SHA-256 não autentica o servidor HTTP e não protege contra um invasor que altere o manifesto e o binário juntos. Restrinja a intranet por firewall/VLAN, mantenha o Docker confiável e não exponha o endpoint à internet. HTTPS é recomendado. Um reinício breve é esperado quando o binário muda. Falhas de energia, permissões e desempenho físico não são eliminadas pela automação.

## Motor declarativo e programação de eventos

A campanha de Natal é uma composição vetorial em código, em `campaigns/christmas.json`, sem GIF ou vídeo. O logo existente aparece no monitor 01; a grade física 4 × 3 recebe texto, árvores, presentes, estrelas e neve. O motor nativo e a prévia SVG interpretam as mesmas camadas. Não há execução de código arbitrário recebido pelo player. A composição usa um bitmap compartilhado de 1920 × 1266, 8 FPS, e transição de cerca de 2 segundos via escurecimento suave (indicadores → preto → campanha e inverso). Dados comerciais continuam atualizados em segundo plano. A saída automática é determinada pelo relógio do servidor/cliente; sincronize seus relógios. Em caso de desconexão volta aos indicadores em cache.

A primeira implantação cria programação habilitada de 14/12/2026 a 26/12/2026 00h (UTC-3), 30 segundos a cada 15 minutos. Ajuste campanha, datas, intervalo (5–240 min) e duração (10–120 s) em Campanhas e eventos; o horário do formulário é local ao navegador. A agenda é persistente, não é reativada automaticamente depois de desabilitada. Exibir agora tem prioridade temporária; Parar e desativar programação desliga a agenda. A publicação pode chegar até um intervalo de consulta após o início; não é garantia de reprodução física. O player atualizado é necessário uma única vez; o auto-update existente o distribui pelo Docker, quando online e fora de campanha.

Para adicionar eventos, crie outro arquivo JSON em `campaigns/` com id único, title e scene {version:1,loop_seconds,layers}. Use o Natal como modelo. Tipos: gradient, rect, ellipse, polygon, text, logo, snow e star; pulse opcional (speed em segundos e amount 0–0,5) aplicado a ellipse/text/logo/star; snow usa speed nominal, count e size. Coordenadas da tela virtual são as mesmas para todos os eventos. Limites de 160 camadas, 256 partículas e 24 KB por cena. Validação no servidor e no cliente; sem scripts, URLs externas ou plugins. Depois de atualizar/reconstruir somente o Docker, o novo evento aparecerá na lista do painel e poderá ser programado. Novas primitivas exigem atualizar o motor, mas novas composições que usam as primitivas existentes não exigem recompilar manualmente nem reiniciar o player. A agenda não faz parte do backup lógico de indicadores; mantenha backup do volume SQLite. Apenas uma programação recorrente por vez.

### Natal — direção visual

A composição natalina usa o bitmap verde existente no projeto (mesmo recurso mensal, sem redesenho), tipografia serifada, iluminação radial, curvas douradas animadas, neve em duas profundidades, ornamentos e três atos em 28 segundos. As mensagens ficam nos centros dos painéis para evitar cortes nas molduras. Novas camadas declarativas: glow, ribbon, variant (brand/white), font (serif/sans), opacity, from/until/fade e sway. O motor continua limitado a 160 camadas, 256 partículas e 8 FPS. Os novos recursos exigem a atualização automática do motor uma vez.

## Reprodução otimizada dos telões (nativa)

O Docker gera as três artes do Natal em JPEG de alta qualidade diretamente em 1920×1080 por painel mensal e 3840×2160 no painel 01, não mais um recorte ampliado de 480×270. A composição usa o logo original existente (bitmap 195×118; a qualidade dessa imagem específica depende do arquivo original). A prévia administrativa usa as mesmas artes do pacote. Novos eventos declarativos são rasterizados no build automaticamente; artes procedurais especiais podem ser adicionadas no estágio de geração.

O player baixa o pacote MIP3 antecipadamente, valida SHA-256, prepara a cena atual/próxima em background e só troca quando o conjunto completo de tiles está pronto. Um relógio monotônico por campanha determina a fase, com troca conjunta das janelas e wipe de aproximadamente 0,85 s; o DWM recebe o lote antes da troca seguinte. O movimento contínuo é uma varredura luminosa de 20 FPS alvo em regiões pequenas, não a animação integral de neve/curvas em todos os pixels. Em condições de atraso, a próxima fase é determinada pelo relógio comum e quadros intermediários podem ser descartados. A sincronização lógica não é genlock físico entre placas/monitores. Sem pacote válido ou quando desconectado, o player mantém/retorna aos indicadores. Dois conjuntos decodificados podem consumir aproximadamente 200 MB de RAM, mais overhead; validar no hardware real. O desempenho depende também do driver e do controlador de vídeo.

O novo executável é distribuído pelo auto-update. Não altere o modo de vídeo ou o player.json. Se o player antigo ainda estiver sofrendo com a campanha, use Parar e desativar programação antes de atualizar; reative depois que o player receber a nova versão. Não é necessário baixar o release manualmente se o atualizador já estiver instalado.

O renderizador da arte especial de Natal vetoriza os contornos das cores do bitmap original de 195×118 no build (Potrace), sem alterar o PNG ou redesenhar a marca. Isso suaviza as bordas na tela 4K; a precisão continua limitada pelos detalhes existentes no original.

## Navegação administrativa

A interface /admin possui seis áreas acessíveis pelo menu lateral (menu horizontal em dispositivos estreitos). A página inicial exibe os resultados mensais e resumo dos dados publicados. Consolidado, prévias, campanhas, IXC e backups têm páginas independentes, com links por hash e suporte a voltar/avançar do navegador. Rascunhos permanecem na aba durante a navegação, com contagem e filtro por mês. As prévias só carregam quando a área correspondente está aberta. Nenhuma alteração ao banco, à API ou ao player é necessária para a interface.

## Diagnóstico e controle adaptativo do Video Wall

Em /admin → Diagnóstico dos telões, o player atualizado envia telemetria aproximadamente a cada 10 s: saídas detectadas, pixels ativos, CPU do processo normalizada pelo número de núcleos lógicos, RAM residente, RAM disponível, tempo de preparação de cena, tempo médio/máximo de apresentação e lotes/s. A leitura exige login; o envio é limitado à intranet, sem autenticação do dispositivo (telemetria não confiável para fins de segurança). Dados ficam em memória, até 16 origens, expiram em uma hora e são marcados como antigos após 35 s. Não alteram o banco de indicadores. Lotes/s não é FPS físico nem garantia de sincronização de scanout.

As imagens nativas usam DIB 24 bits com cópia BitBlt quando disponível e fallback GDI+. Não há duplicação permanente do bitmap. O governador comum reduz efeitos de 20 para 10, 5 ou 0 FPS quando os lotes excedem o orçamento ou a CPU do processo fica elevada; em níveis baixos, as transições tornam-se cortes sincronizados. A resolução não é reduzida. Com menos de 256 MB livres, suspende campanhas e retorna aos indicadores; volta a permitir campanhas após 384 MB livres. Não é um limite de memória rígido, pois a decodificação e o Windows também alocam memória. A primeira coleta também testa a criação de um dispositivo Direct3D 11 por hardware no adaptador padrão, liberando-o imediatamente; isso não valida os outros adaptadores nem ativa o Direct3D na reprodução. A GPU dedicada/Direct3D não é implementada nesta etapa: BitBlt pode se beneficiar do driver/compositor, mas não garante aceleração por GPU. O CI inclui teste sintético de 13 tiles e 60 iterações offscreen (33.177.600 pixels por lote completo), teste de cores/corte, política adaptativa e telemetria HTTP; não simula 13 saídas físicas nem valida FPS real.

### Nitidez da marca na campanha e prévias

O asset estático static/megaip-campaign.svg contém a órbita traçada do bitmap original e os contornos tipográficos refinados manualmente. O build insere os paths diretamente na arte antes de rasterizar em 4K; o fallback web usa o mesmo SVG. Não há ampliação do bitmap na arte especial. É uma reconstrução vetorial baseada no original, não um arquivo vetorial oficial fornecido pela empresa. As prévias individuais no Docker usam os mesmos JPEGs nativos presentes no pacote do player, identificados pelo hash, sem ampliar a antiga cena de baixa resolução. As prévias sem pacote (desenvolvimento local) continuam usando o renderizador declarativo de fallback. Não há mudança no código do executável, no agendamento ou na configuração dos monitores.
