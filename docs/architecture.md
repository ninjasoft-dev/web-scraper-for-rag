# Arquitetura

O NinjaSoft Crawler separa coleta, preparação documental e interface. Essa divisão
mantém a execução por linha de comando reutilizável e permite testar a validação
da GUI sem abrir uma janela ou acessar a rede.

## Componentes

| Módulo | Responsabilidade |
| --- | --- |
| `config.py` | Carregar opções genéricas do ambiente e aplicar valores seguros. |
| `extrator.py` | Navegar, limitar o alcance, extrair conteúdo e salvar documentos. |
| `app.py` | Validar o formulário, acompanhar a execução e apresentar resultados. |
| `extrator_menu_dinamico.py` | Extrair conteúdo de árvores carregadas por JavaScript. |
| `transforma_pdfs_md.py` | Converter PDFs locais para Markdown. |
| `metadados_documentos.py` | Inferir metadados estruturais sem depender de uma instituição. |
| `validador_metadados.py` | Conferir consistência e campos obrigatórios. |
| `refinador.py` | Deduplicar e refinar documentos, com LLM opcional. |
| `rebuild_manifest.py` | Reconstruir o manifesto dos documentos processados. |

## Fluxo de coleta

1. A configuração é carregada do ambiente e combinada com argumentos da CLI ou
   valores da interface.
2. O crawler valida URL e limites antes de criar qualquer pasta de saída.
3. Uma fila em largura mantém cada URL junto da profundidade em que foi
   descoberta.
4. Redirecionamentos e URLs canônicas são conferidos novamente para impedir que
   a navegação saia do escopo permitido.
5. O conteúdo principal é normalizado e gravado de forma atômica. PDFs passam
   por limite de tamanho e verificação de assinatura antes de serem mantidos.
6. O resumo informa páginas visitadas, documentos criados, falhas e motivo de
   encerramento.

## Decisões de segurança e privacidade

- Os padrões usam `example.com`; nenhum domínio operacional faz parte do código.
- `.env`, documentos, PDFs, logs e artefatos temporários ficam fora do Git.
- URLs com usuário ou senha embutidos são recusadas.
- `robots.txt`, domínio único, limite de páginas e atraso estão habilitados por
  padrão ou possuem valores conservadores.
- O download usa arquivo parcial e só substitui o destino após a validação.
- Integrações com LLM são opcionais e não participam do caminho básico de coleta.

## Extensão

Para atender um site com marcação incomum, prefira tornar seletores e regras
parâmetros de configuração. Não adicione domínio, credencial, conteúdo coletado
ou lógica exclusiva de uma organização ao repositório público.
