<p align="center">
  <img src="assets/ninjasoft-logo.png" alt="NinjaSoft" width="180">
</p>

# NinjaSoft Crawler

[![Qualidade](https://github.com/ninjasoft-dev/ninja-crawler/actions/workflows/tests.yml/badge.svg)](https://github.com/ninjasoft-dev/ninja-crawler/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-7C3AED.svg)](LICENSE)

Web crawler responsável para transformar conteúdo público em datasets de RAG.
O **NinjaSoft Crawler**, projeto aberto da [NinjaSoft](https://ninjasoft.com.br/),
combina navegação com Playwright, extração de conteúdo principal e uma etapa
opcional de refinamento por LLM.

![Interface escura do NinjaSoft Crawler](docs/assets/ninja-crawler-escuro.png)

## Por que um crawler, e não apenas um scraper?

Além de extrair uma página, a aplicação percorre links em largura, controla a
profundidade e mantém rastreabilidade da origem. O resultado pode ser salvo como
texto simples ou Markdown com *front matter*, pronto para indexação posterior.

- Interface desktop clara e escura no padrão visual NinjaSoft.
- Limites independentes de profundidade, páginas e intervalo entre acessos.
- Respeito a `robots.txt` e restrição ao domínio inicial habilitados por padrão.
- Conteúdo principal limpo com Readability, Beautiful Soup e Markdownify.
- Download opcional de PDFs, com validação de assinatura e limite de tamanho.
- Utilitário configurável para árvores e menus carregados por AJAX.
- Conversão, metadados, validação e deduplicação para bases documentais.
- Refinamento opcional com Gemini ou Ollama; a coleta não depende de uma LLM.

## Uso responsável

Use a ferramenta apenas em conteúdo que você pode acessar e coletar. Confira os
termos do site, direitos autorais, proteção de dados e legislação aplicável. Não
desative `robots.txt`, o limite de domínio ou o intervalo entre requisições sem
entender o impacto. O operador é responsável pelas URLs e pelos dados coletados.

O NinjaSoft Crawler não tenta contornar autenticação, CAPTCHA, bloqueios ou controles
de acesso. Credenciais embutidas em URLs são rejeitadas.

## Requisitos

- Python 3.10 ou superior;
- Chromium instalado pelo Playwright;
- cerca de 1 GB de espaço livre para o navegador e o ambiente Python;
- acesso permitido ao site que será processado.

Uma GPU dedicada **não é necessária** para coletar, limpar ou converter
documentos. Caso use o refinamento local com Ollama, memória RAM e GPU dependem
do modelo escolhido. Provedores em nuvem executam a inferência fora da máquina,
mas exigem credencial e podem gerar custos.

## Instalação

```bash
git clone https://github.com/ninjasoft-dev/ninja-crawler.git
cd ninja-crawler
python -m venv .venv
```

Ative o ambiente no Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

No Linux ou macOS:

```bash
source .venv/bin/activate
```

Instale as dependências e o navegador:

```bash
python -m pip install -r requirements.txt
playwright install chromium
```

## Interface gráfica

```bash
python app.py
```

Informe a URL, escolha as pastas de saída e limite o alcance da coleta. A
interface mostra o progresso e permite solicitar uma parada cooperativa: a
navegação atual termina antes de o navegador ser fechado.

Depois de instalar o projeto com `python -m pip install .`, a interface também
pode ser iniciada com `ninja-crawler-gui`.

<details>
<summary>Ver tema claro</summary>

![Interface clara do NinjaSoft Crawler](docs/assets/ninja-crawler-claro.png)

</details>

## Linha de comando

Exemplo responsável no domínio fictício reservado para documentação:

```bash
python extrator.py \
  --base-url https://example.com \
  --max-depth 1 \
  --max-pages 20 \
  --output-format md \
  --politeness-delay 1.0
```

Use `python extrator.py --help` para consultar todas as opções. A profundidade
`0` processa somente a URL inicial; profundidade `1` inclui seus links diretos.

### Menus dinâmicos

Os seletores são parâmetros e não estão vinculados a um site específico:

```bash
python extrator_menu_dinamico.py \
  --url https://example.com \
  --content-selector "main" \
  --item-selector ".tree-item"
```

Consulte `python extrator_menu_dinamico.py --help` para configurar expansores,
título, pré-clique e dropdown.

## Configuração

Copie [`.env.example`](.env.example) para `.env` e altere apenas o necessário.
O `.env` local, os documentos gerados e os PDFs são ignorados pelo Git.

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `DEFAULT_BASE_URL` | `https://example.com` | URL sugerida na interface |
| `MAX_DEPTH` | `2` | Profundidade máxima da fila |
| `MAX_PAGES` | `100` | Limite de páginas por execução |
| `OUTPUT_DIR` | `data/0_extracao_bruta` | Pasta dos documentos |
| `PDF_OUTPUT_DIR` | `pdf/originais` | Pasta dos PDFs |
| `OUTPUT_FORMAT` | `txt` | Formato `txt` ou `md` |
| `SAME_DOMAIN_ONLY` | `true` | Impede a saída do domínio inicial |
| `RESPECT_ROBOTS_TXT` | `true` | Aplica as regras publicadas pelo site |
| `POLITENESS_DELAY` | `1.0` | Intervalo mínimo, em segundos |
| `DOWNLOAD_PDFS` | `true` | Habilita o download de PDFs encontrados |
| `MAX_PDF_SIZE_MB` | `50` | Tamanho máximo de cada PDF |
| `CRAWLER_USER_AGENT` | `NinjaCrawler/1.0` | Identificação enviada ao servidor |

Variáveis opcionais para Gemini e Ollama estão documentadas no próprio arquivo
de exemplo. Nunca publique chaves de API.

## Preparação do dataset

O repositório mantém ferramentas pequenas e independentes para as etapas após a
coleta:

```text
Web ──> extrator ──> TXT/Markdown ──> metadados ──> validação ──> refinamento
                 └─> PDFs ─────────> conversão ────┘
```

```bash
python transforma_pdfs_md.py
python metadados_documentos.py --input-dir data/0_extracao_bruta
python validador_metadados.py --root data/0_extracao_bruta
python refinador.py --provider none
```

Para habilitar provedores opcionais:

```bash
python -m pip install -r requirements-llm.txt
python refinador.py --provider google
# ou: python refinador.py --provider ollama
```

Veja [a arquitetura e as decisões do projeto](docs/architecture.md) para entender
as responsabilidades de cada módulo.

## Desenvolvimento

```bash
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m unittest discover -s tests -v
```

Os testes usam páginas fictícias servidas localmente; não coletam conteúdo de
terceiros. A integração contínua também verifica segredos e vulnerabilidades
conhecidas nas dependências.

Leia [CONTRIBUTING.md](CONTRIBUTING.md) antes de enviar alterações e use o canal
descrito em [SECURITY.md](SECURITY.md) para vulnerabilidades.

## Licença

Distribuído sob a [licença MIT](LICENSE). Ela permite usar, modificar e
redistribuir o código, desde que o aviso de copyright e a licença sejam mantidos.
Sites e documentos coletados continuam sujeitos aos direitos de seus titulares.
