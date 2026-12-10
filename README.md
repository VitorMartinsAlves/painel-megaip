# Painel Mega IP

Sinalização digital interna: 12 monitores mensais Full HD e um painel consolidado 4K. Um único formulário web publica todos os indicadores de forma atômica; o player nativo consulta o servidor uma vez a cada 5 segundos e redesenha apenas os painéis afetados.

## 1. Servidor (em outra máquina, recomendado)

Na rede interna, copie `.env.example` para `.env`, defina uma senha administrativa forte e execute:

```sh
docker compose up -d --build
```

Abra `http://IP_DO_SERVIDOR:8080/admin` no seu PC. O banco SQLite fica no volume `painel-data`. Não exponha a porta à internet. HTTP é adequado somente a uma rede interna confiável; para redes não confiáveis use HTTPS via proxy reverso e configure COOKIE_SECURE=1. A leitura dos indicadores é pública na LAN; somente a edição exige login.

Alternativa Windows sem Docker: instale Python 3.12, copie `.env.example` para `.env`, ajuste a senha, e execute `powershell -ExecutionPolicy Bypass -File windows/start-server.ps1`. Permita TCP 8080 no firewall somente para a rede privada autorizada. O servidor deve preferencialmente ficar em outro computador da LAN. O Windows das TVs executa somente o player; não precisa de Docker, Python, Git ou navegador.

## 2. Windows conectado às 13 telas

Configure o Windows para **Estender estes vídeos**, mantenha a disposição física e as resoluções atuais. Copie apenas a pasta `windows` para o computador das TVs (ou baixe o artefato `megaip-windows-player` do GitHub Actions). O player é um único executável WinForms/GDI+ para Windows 10/11 com .NET Framework 4.x, sem navegador, Python, Docker ou dependências NuGet. Se usar o artefato, não precisa compilar. Caso use o código-fonte, execute:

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

Cada mês possui instalações, cancelamentos principais e adicionais opcionais. O saldo parcial é instalações menos os cancelamentos informados; valores ausentes são omitidos desse cálculo. Campos vazios não são presumidos como zero; um mês sem instalações aparece como pendente. O painel 1 mostra os dois meses escolhidos, os totais informados e o restante da meta anual bruta (meta menos instalações, mínimo zero). Se nenhum cancelamento foi informado, o total correspondente fica indisponível; totais refletem os dados lançados, não uma auditoria do IXC. Os gráficos usam SVG na prévia web e GDI+ no Windows, sem CDN. O ano é configurável; não há histórico anual separado nesta versão. Não há integração IXC nesta versão: a entrada é manual, a distribuição é automática. Sem meta definida ou sem instalações informadas, o gráfico anual fica neutro para não sugerir 100% de cumprimento.

## Operação

- /admin: login, edição dos 12 meses e meta, seleção de meses e slogan, prévia de todas as telas. Se a sessão expirar durante edição, autentique-se novamente na mesma aba para recuperar o rascunho; não feche/recarregue a aba. A revisão de conteúdo evita sobrescrever um banco restaurado que tenha a mesma versão numérica.
- /display/1 a /display/13: visualizações de somente leitura.
- /healthz: verificação do servidor.
- Em falha de rede, o player preserva os últimos dados recebidos, indica desconexão e tenta novamente; o cache também permite iniciar sem rede após uma carga bem-sucedida.
- Faça backup consistente do SQLite com o serviço parado (volume painel-data ou pasta data local). Preserve o arquivo e a senha em local seguro.
- Testes do servidor: `python -m pip install -r requirements.txt` e `python -m unittest discover -s tests -v`. O CI Windows compila o executável, testa protocolo, cache, invalidação, desenho das 13 telas em bitmaps de teste, loop de mensagens com desconexão/reconexão simulada e comunicação HTTP real com a API Flask. Não substitui o teste físico com as 13 saídas.

O sistema inicia sem números comerciais; preencha os valores oficiais. As fotos contêm números divergentes entre painéis, portanto não foram importados automaticamente.
