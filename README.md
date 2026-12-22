# Painel Mega IP

**Comerciais em vídeo:** consulte [o guia de operação e atualização](COMMERCIALS.md). O modo de animação natalina foi descontinuado.


Sinalização digital interna: 12 monitores mensais Full HD e um painel consolidado 4K. Cada painel pode ser publicado ou ocultado individualmente; o player nativo consulta o servidor uma vez a cada 5 segundos e redesenha apenas os painéis afetados.

## 1. Servidor (em outra máquina, recomendado)

Na rede interna, copie `.env.example` para `.env`, defina uma senha administrativa forte e execute:

```sh
docker compose up -d --build
```

Abra `http://IP_DO_SERVIDOR:8080/admin` no seu PC. O banco SQLite fica no volume `painel-data`. Não exponha a porta à internet. HTTP é adequado somente a uma rede interna confiável; para redes não confiáveis use HTTPS via proxy reverso e configure COOKIE_SECURE=1. A leitura dos indicadores e o conteúdo servido aos players continuam públicos na LAN para compatibilidade com os telões; as operações administrativas exigem login e permissões. Use HTTPS para proteger as credenciais e sessões dos usuários da empresa.

Alternativa Windows sem Docker: instale Python 3.12, copie `.env.example` para `.env`, ajuste a senha, e execute `powershell -ExecutionPolicy Bypass -File windows/start-server.ps1`. Permita TCP 8080 no firewall somente para a rede privada autorizada. O servidor deve preferencialmente ficar em outro computador da LAN. O Windows das TVs executa somente o player; não precisa de Docker, Python, Git ou navegador.

### Usuários, grupos e permissões

Após atualizar o servidor, entre em `/admin` com o usuário **admin** e a senha já configurada em `ADMIN_PASSWORD`. A senha sem nome de usuário deixa de funcionar. Essa conta principal é protegida: somente a configuração do servidor altera sua senha.

1. Em **Usuários e grupos → Grupos e permissões → Novo grupo**, crie um grupo (por exemplo RH).
2. Marque as áreas e ações desejadas: consulta, alteração, exclusão quando aplicável. A edição inclui consulta. Programação permite consultar a lista de telas, mídias e prévia necessárias para programar. Importar backup permite restaurar indicadores e a fonte IXC; excluir mídia remove também suas referências nas programações.
3. Em **Usuários → Novo usuário**, informe o nome, usuário, senha inicial (mínimo 12 caracteres) e selecione os grupos. Cada pessoa pode pertencer a vários grupos; as permissões são somadas.
4. A pessoa entra com suas próprias credenciais e altera a senha em **Minha conta**. Desativar, excluir ou redefinir a senha revoga as sessões existentes; alterar grupos ou permissões vale nas próximas requisições. Administradores de acessos podem conceder qualquer permissão: reserve esta opção à TI.

As contas e grupos ficam no SQLite existente; a migração cria tabelas sem apagar dados. O backup completo do volume inclui as contas e hashes de senha; o backup JSON/CSV de indicadores não inclui contas. O login tem limite de tentativas por IP, senhas com hash scrypt, sessões de 12 horas e proteção CSRF. Para uso por equipes, configure HTTPS no servidor ou no proxy e `COOKIE_SECURE=1`. Não exponha os endpoints públicos dos telões para redes não autorizadas. O login não é necessário no player Windows, que permanece inalterado.

O Docker já compila a interface moderna. Se executar diretamente com Python, instale Node.js 22 no **servidor** e rode `npm --prefix frontend install` e `npm --prefix frontend run build` antes de iniciar. A interface legada de recuperação é exclusiva do administrador principal.

### Qualidade de reprodução e diagnóstico

Cada novo upload gera, **no servidor**, versões H.264 a 24 FPS de até 1080p (1920×1080), 900p (1600×900) e 720p (1280×720), respeitando a orientação e a resolução de origem (sem ampliar vídeos menores). A versão original convertida em 1080p mantém o comportamento anterior. Em Programação, selecione a qualidade individualmente para cada item de conteúdo padrão ou comercial, no seletor da biblioteca ou depois de adicioná-lo à playlist. O player baixa somente a versão escolhida, pelo hash existente, e a prévia usa a mesma versão. A rotação legada direta mantém o arquivo anterior.

Ao atualizar, o servidor verifica os arquivos existentes em segundo plano, gera versões ausentes e, caso necessário, uma versão 1080p padronizada separada. O arquivo/hash já publicado permanece intacto; as programações antigas continuam usando-o até que uma nova qualidade seja selecionada. Os originais de uploads antigos já foram removidos, portanto as variantes são derivadas do arquivo existente. Se faltar espaço ou a conversão falhar, a versão já pronta permanece utilizável e a Biblioteca permite tentar gerar as restantes. As três versões ocupam mais disco e exigem mais tempo de conversão; o limite global da biblioteca continua em 3 GiB. O worker transcodifica uma por vez.

O Diagnóstico mostra resolução decodificada, perfil, FPS esperado/entregue, envios descartados e tempo de envio dos quadros ao compositor. O player do telão também coleta em segundo plano CPU do renderizador, utilização do motor de GPU mais ocupado e de decodificação, memória dedicada/compartilhada e evidência de decodificação por hardware quando os contadores WDDM estiverem disponíveis. Caso contrário, indica indisponível; GPU de hardware não implica que o decoder esteja acelerado. Os números de FPS/descartes são do compositor, não prova da sincronização física dos monitores. A textura compartilhada e a cadência de apresentação do renderizador permanecem inalteradas.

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

## Comerciais em vídeo

Consulte [COMMERCIALS.md](COMMERCIALS.md) para biblioteca, programação, cache e reprodução.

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

Em **Diagnóstico → Versões dos players** e nos cartões de **Telas**, compare o código de cada executável em execução com a versão disponível no servidor. O código mostra os primeiros 12 caracteres do SHA-256 (a comparação usa o hash completo). Verde = atualizado e conectado; amarelo = atualização disponível ou versão não informada; offline = última versão conhecida. Players anteriores a esse recurso precisam atualizar uma vez para informar o hash. Não há novos pedidos de rede: o hash é calculado uma vez no worker de check-in existente.

Na mesma seção, **Atualizador automático** informa a última e a próxima verificação, a versão consultada, etapas de download/validação/pré-teste, motivos de espera ou bloqueio e falha técnica. A última instalação (sucesso, reversão ou falha de recuperação) é registrada em `update.result.json` na pasta do player, para sobreviver ao reinício; o arquivo não contém credenciais. Players antigos precisam atualizar o EXE uma vez para reportar o diagnóstico. A telemetria usa o check-in já existente, sem modificar a política de reinício ou o renderizador.

O atualizador roda somente quando o player está ativo, online e sem campanha em reprodução. Não reinicia automaticamente depois de um ESC normal. A opção `--config` personalizada não habilita o auto-update. Para desabilitar, defina `"auto_update": false` em `player.json` e reinicie o player. Em caso de recuperação manual, mantenha `MegaIP.Player.previous.exe` e consulte `%LOCALAPPDATA%\MegaIP\player.log`.

**Segurança:** a versão sem chave confia no servidor configurado localmente. HTTP é permitido para endereços IP privados RFC1918, IPv6 ULA ou loopback; para outros endereços e nomes DNS, utilize HTTPS com certificado válido. SHA-256 não autentica o servidor HTTP e não protege contra um invasor que altere o manifesto e o binário juntos. Restrinja a intranet por firewall/VLAN, mantenha o Docker confiável e não exponha o endpoint à internet. HTTPS é recomendado. Um reinício breve é esperado quando o binário muda. Falhas de energia, permissões e desempenho físico não são eliminadas pela automação.

## Navegação administrativa

A interface /admin possui seis áreas acessíveis pelo menu lateral (menu horizontal em dispositivos estreitos). A página inicial exibe os resultados mensais e resumo dos dados publicados. Consolidado, prévias, campanhas, IXC e backups têm páginas independentes, com links por hash e suporte a voltar/avançar do navegador. Rascunhos permanecem na aba durante a navegação, com contagem e filtro por mês. As prévias só carregam quando a área correspondente está aberta. Nenhuma alteração ao banco, à API ou ao player é necessária para a interface.

## Diagnóstico dos telões

A administração exibe telemetria de CPU, memória, conexões e estado do player. A reprodução de vídeo tem watchdog e retorna aos indicadores se falhar. Consulte [COMMERCIALS.md](COMMERCIALS.md) para validar o desempenho real.

### Diagnóstico do telão e novo layout

O instalador reconhece a disposição de 13 saídas: painel 01 (4K) centralizado acima da grade, ou a disposição legada à direita. Mantém as resoluções e coordenadas do Windows; a grade é mapeada de cima para baixo:

```
       [       01       ]
[04] [08] [09] [06]
[05] [10] [07] [12]
[03] [02] [11] [13]
```

Para recalcular o mapeamento salvo ao trocar a disposição, feche o player com ESC e execute na pasta do pacote atualizado:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -Remap
```

Em **Diagnóstico > Eventos e logs**, a TI pode filtrar por computador, gravidade ou texto, e exportar o histórico exibido. O player envia até 10 eventos por lote a cada 15 segundos, somente quando há eventos pendentes; não transmite quadros, mídias ou credenciais. O servidor guarda até 3.000 eventos recentes por até 7 dias. A janela mostra os 300 últimos. Com a rede indisponível, os eventos pendentes ficam em memória (até 128) e os arquivos locais são limitados em `%LOCALAPPDATA%\MegaIP\player.log` e `setup.log`. Se o computador ou processo parar abruptamente, consulte esses arquivos locais também. Instale o pacote atualizado completo e atualize o servidor antes de testar a coleta de eventos.
