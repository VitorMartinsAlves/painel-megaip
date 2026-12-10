# Painel Mega IP

Sinalização digital interna: 12 monitores mensais Full HD e um painel consolidado 4K. Um único formulário web publica todos os indicadores de forma atômica; os players consultam o servidor a cada 3 segundos, sem recarregar a página.

## 1. Servidor (Docker, recomendado)

Na rede interna, copie `.env.example` para `.env`, defina uma senha administrativa forte e execute:

```sh
docker compose up -d --build
```

Abra `http://IP_DO_SERVIDOR:8080/admin` no seu PC. O banco SQLite fica no volume `painel-data`. Não exponha a porta à internet. HTTP é adequado somente a uma rede interna confiável; para redes não confiáveis use HTTPS via proxy reverso e configure COOKIE_SECURE=1. A leitura dos indicadores é pública na LAN; somente a edição exige login.

Alternativa Windows sem Docker: instale Python 3.12, copie `.env.example` para `.env`, ajuste a senha, e execute `powershell -ExecutionPolicy Bypass -File windows/start-server.ps1`. Permita TCP 8080 no firewall somente para a rede privada autorizada. O servidor e o player podem ficar em computadores diferentes ou no mesmo.

## 2. Windows conectado às 13 telas

Configure o Windows para **Estender estes vídeos**, mantenha a disposição física e as resoluções atuais. Instale Python 3.12, clone/copie este projeto e, na raiz, execute:

```powershell
powershell -ExecutionPolicy Bypass -File windows/install-player.ps1
Copy-Item windows/player.example.json windows/player.json
powershell -ExecutionPolicy Bypass -File windows/start-player.ps1 -Identify
```

O modo de identificação mostra o nome real de cada saída Qt/Windows em tela cheia. Compare com a posição física e ajuste as chaves de `windows/player.json` caso sejam diferentes. O número lógico do Windows nem sempre coincide com DISPLAYn; **confirme visualmente**. ESC encerra o identificador. Defina `server` com o endereço real do servidor (ou http://127.0.0.1:8080 se local).

```powershell
powershell -ExecutionPolicy Bypass -File windows/start-player.ps1
```

O player abre 13 janelas independentes em tela cheia. ESC encerra o player inteiro; execute novamente após alterações de topologia. Não há dependência de posição absoluta. Para inicializar no login do usuário Windows, depois de validar o mapeamento:

```powershell
powershell -ExecutionPolicy Bypass -File windows/install-autostart.ps1
```

A sessão gráfica deve permanecer ativa. Desative suspensão e desligamento automático das telas de acordo com a política da empresa. O atalho inicia após login, não antes. Para remover, apague o atalho Painel Mega IP da pasta shell:startup.

## Mapeamento inicial (foto)

| Janeiro | Fevereiro | Março | Abril |
|---|---|---|---|
| 4 | 8 | 9 | 6 |
| 5 (Maio) | 10 (Junho) | 7 (Julho) | 12 (Agosto) |
| 3 (Setembro) | 2 (Outubro) | 11 (Novembro) | 13 (Dezembro) |

Monitor 1: gráfico consolidado. A associação pode ser alterada no arquivo do player. As páginas podem ser abertas manualmente em /display/1 até /display/13 para prévia.

## Regras de cálculo

Cada mês possui instalações, cancelamentos principais e adicionais opcionais. O saldo parcial é instalações menos os cancelamentos informados; valores ausentes são omitidos desse cálculo. Campos vazios não são presumidos como zero; um mês sem instalações aparece como pendente. O painel 1 mostra os dois meses escolhidos, os totais informados e o restante da meta anual bruta (meta menos instalações, mínimo zero). Se nenhum cancelamento foi informado, o total correspondente fica indisponível; totais refletem os dados lançados, não uma auditoria do IXC. Os gráficos usam SVG, sem CDN. O ano é configurável; não há histórico anual separado nesta versão. Não há integração IXC nesta versão: a entrada é manual, a distribuição é automática.

## Operação

- /admin: login, edição dos 12 meses e meta, seleção de meses e slogan, prévia de todas as telas.
- /display/1 a /display/13: visualizações de somente leitura.
- /healthz: verificação do servidor.
- Em falha de rede após a primeira carga, o display preserva os últimos dados e indica desconexão; se não conseguir abrir inicialmente, o player tenta novamente.
- Faça backup consistente do SQLite com o serviço parado (volume painel-data ou pasta data local). Preserve o arquivo e a senha em local seguro.
- Testes: `python -m pip install -r requirements.txt` e `python -m unittest discover -s tests -v`.

O sistema inicia sem números comerciais; preencha os valores oficiais. As fotos contêm números divergentes entre painéis, portanto não foram importados automaticamente.
