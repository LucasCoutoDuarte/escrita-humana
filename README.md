<p align="center">
  <img src="imagens/capa.png" alt="Parágrafo de 56 palavras com o enfeite riscado, ao lado da versão revisada de 22 palavras com os mesmos números" width="100%">
</p>

<p align="center">
  <a href="https://github.com/LucasCoutoDuarte/escrita-humana/actions/workflows/testes.yml"><img src="https://github.com/LucasCoutoDuarte/escrita-humana/actions/workflows/testes.yml/badge.svg" alt="Situação dos testes automatizados"></a>
  <img src="https://img.shields.io/badge/Python-3.8%2B-257de0" alt="Python 3.8 ou mais novo">
  <img src="https://img.shields.io/badge/depend%C3%AAncias-0-0a7d1c" alt="Nenhuma dependência">
  <img src="https://img.shields.io/badge/formatos-docx%20%7C%20pptx%20%7C%20md%20%7C%20txt-59636e" alt="Lê docx, pptx, md e txt">
  <img src="https://img.shields.io/badge/licen%C3%A7a-CC%20BY--SA%204.0-59636e" alt="Licença CC BY-SA 4.0">
</p>

# Escrita humana

Skill para assistentes de IA, com um verificador em Python, que revisa textos em português e tira deles a cara de texto de IA. Ela separa o que o texto informa, reescreve a partir disso e confere por código se algum dado se perdeu ou foi inventado.

| 163,6 mil palavras | 120 expressões | 27 famílias | 0 dependências |
|:---:|:---:|:---:|:---:|
| analisadas para calibrar, entre humanas e de IA | regulares escritas para o português | de fórmulas típicas, com peso próprio | além da biblioteca padrão do Python |

**Navegue:** [Vantagens](#o-que-seu-texto-ganha) · [Como funciona](#como-funciona) · [Medição](#o-que-os-dados-mostram) · [Decisões técnicas](#decisões-técnicas) · [Testes](#testes) · [Instalação](#instalação) · [Uso](#como-usar) · [Limites](#limites)

## O que seu texto ganha

Um modelo de linguagem escreve o que é mais provável para qualquer assunto. O detalhe raro some, e no lugar dele entra um elogio que serviria para tudo: a praga que levou 40% da lavoura vira "um desafio significativo para o setor". O leitor termina o parágrafo sem saber o que aconteceu.

| Seu texto | Sem revisão | Com a skill |
|---|---|---|
| Artigo ou TCC | Afirmação sem fonte passa escondida em "estudos recentes mostram" | A frase sem citação é apontada, e as citações são cruzadas com a lista de referências |
| Relatório ou plano de negócio | O resultado fica soterrado em "avanços" e "desafios" | O número vem primeiro, e o que falta vira pergunta para você |
| E-mail | O pedido aparece na quarta linha | O pedido abre a mensagem |
| Post | Gancho, emoji e moral da história | O caso que só você viveu |
| Texto colado do chatbot | Sobram `oaicite`, `turn0search0`, asteriscos e campos vazios | Texto limpo, com aviso de onde uma fonte se perdeu |

A sua voz tem prioridade. Se você mandar textos seus, a revisão segue o seu jeito de escrever. Se o texto já está bom, ela diz isso e não mexe.

## Como funciona

```mermaid
flowchart TB
    A[Texto original] --> B[Varredura<br/>Python]
    B --> C{Densidade<br/>de sinais}
    C -->|até 15| D[Correção pontual]
    C -->|15 a 45| E[Reescrita das<br/>frases marcadas]
    C -->|acima de 45| F[Reescrita a partir<br/>das informações]
    D --> G[Comparação<br/>Python]
    E --> G
    F --> G
    G -->|dado sumiu ou apareceu| H[Corrigir]
    H --> G
    G -->|confere| I[Texto revisado<br/>e lista do que conferir]
```

O modelo de linguagem faz o que exige julgamento: entender, cortar, reescrever. O código faz o que precisa dar sempre o mesmo resultado: contar, comparar, validar.

### A conferência que pega o erro da própria IA

Uma IA que revisa também pode inventar. Aqui a revisão foi alterada de propósito, com oito erros. O comando mostra a citação falsa, a fala adulterada, o "m²" que virou "ha", o "pode reduzir" que virou certeza e a negação que sumiu:

<img src="imagens/terminal-comparar.png" alt="Saída do comando comparar, com número, citação, nome e trecho entre aspas que apareceram ou sumiram, unidade trocada e queda de ressalvas e negações" width="100%">

<details>
<summary>Ver a análise do texto original</summary>

<img src="imagens/terminal-analisar.png" alt="Saída do comando analisar, com três fórmulas localizadas, ritmo das frases e densidade" width="100%">

</details>

Os dois arquivos estão em [`exemplos/`](exemplos), com dados fictícios, para você repetir o teste.

## O que os dados mostram

As listas de palavras mais conhecidas saíram de estudos em inglês, e lista traduzida não funciona automaticamente em português. Por isso cada sinal foi contado em 116,7 mil palavras escritas por pessoas antes de 2022 (jornal, artigo científico, notícia institucional e literatura) e em 46,9 mil geradas por IA.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="imagens/sinais-escuro.png">
  <img src="imagens/sinais-claro.png" alt="Barras comparando oito sinais em textos de IA e de pessoas. Gerúndio de arremate: 18,3 contra 1,5 por 10 mil palavras" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="imagens/densidade-escuro.png">
  <img src="imagens/densidade-claro.png" alt="Pontos mostrando a densidade de sinais de 338 trechos humanos, quase todos abaixo de 15, e de 138 textos de IA, espalhados até 174" width="100%">
</picture>

A medição também contrariou um conselho comum. A variação no tamanho das frases da IA (0,33 a 0,40) ficou na mesma faixa da de artigos científicos e notícias institucionais escritos por gente (0,40 e 0,39). Embaralhar frases curtas e longas não deixa o texto mais humano, e a skill não faz isso.

Os gráficos descrevem a amostra usada para criar as regras, e não um teste independente. Parte dos sinais foi escrita depois de ler esses textos de IA, o que favorece o lado da IA nos números. A tabela completa e as ressalvas estão no [catálogo de sinais](escrita-humana/references/catalogo-de-sinais.md).

## Decisões técnicas

```mermaid
flowchart TB
    subgraph Entrada
        T[.txt e .md]
        W[.docx<br/>XML do Word]
        S[.pptx<br/>XML dos slides]
    end
    T --> M[Blocos: título, item,<br/>parágrafo, tabela]
    W --> M
    S --> M
    M --> R[Sinais e resíduos<br/>120 expressões]
    M --> Q[Ritmo e forma]
    M --> C[Citações, ISBN e DOI]
    R --> N[Densidade por mil palavras]
    Q --> O[Relatório em texto ou JSON]
    C --> O
    N --> O
```

| Problema | Solução |
|---|---|
| Termo técnico parece vício de IA ("diferença significativa", "potencial hídrico") | Filtro de contexto descarta o uso técnico antes de contar |
| "Ca+2" tem o formato de um resíduo do ChatGPT ("Wikipedia+1") | A expressão exige nome próprio com quatro letras ou mais |
| "(SILVA; SOUZA, 2019)" é uma obra, "(SILVA, 2018; SOUZA, 2019)" são duas | O analisador agrupa autores até encontrar o ano |
| A citação usa a sigla e a lista traz o nome por extenso (IRGA, SOSBAI) | A sigla é casada com as letras do nome, na ordem |
| Instalar biblioteca nem sempre é possível onde a IA roda | `.docx` e `.pptx` são lidos direto do XML, só com a biblioteca padrão |
| Instrução longa ocupa a memória de trabalho do modelo | O `SKILL.md` é curto, e catálogo, gêneros e exemplos só são abertos quando necessários |

Testado em cinco artigos publicados, o cruzamento de referências achou divergência real em dois: ano trocado, nome de autor grafado de dois jeitos e citação sem referência. Um texto de 13 mil palavras é analisado em cerca de 0,25 segundo.

```text
escrita-humana/
├── SKILL.md                        instruções principais
├── references/
│   ├── catalogo-de-sinais.md       todos os sinais, com exemplos e medição
│   ├── generos.md                  o que muda em cada tipo de texto
│   └── exemplos.md                 casos completos de antes e depois
└── scripts/
    └── varredura.py                verificador
```

## Testes

A cada commit, o GitHub Actions roda 30 testes em Linux (Python 3.8, 3.11 e 3.13), Windows e macOS. Eles cobrem as decisões da tabela acima, a leitura de `.docx` e `.pptx`, os erros plantados em `exemplos/` e o `escrita-humana.zip`, que precisa ser idêntico à pasta da skill.

Para rodar no seu computador, sem instalar nada além do Python:

```bash
python -m unittest discover -s tests -v
```

## Instalação

Baixe o arquivo [escrita-humana.zip](https://github.com/LucasCoutoDuarte/escrita-humana/raw/main/escrita-humana.zip). Ele serve para os aplicativos. Para as ferramentas de terminal e editores, clone o repositório:

```bash
git clone https://github.com/LucasCoutoDuarte/escrita-humana.git
cd escrita-humana
```

Os menus mudam com frequência. Os caminhos abaixo foram conferidos em dezembro de 2026, na documentação de cada produto ou em resumos dela.

### ChatGPT

1. Na barra lateral, abra **Plugins** e depois a aba **Skills**.
2. Clique em **Add** e em **Upload from your computer**.
3. Envie o `escrita-humana.zip`.

A OpenAI informa que skills pessoais estão disponíveis em geral nos planos Business, Enterprise, Healthcare e Edu. Se a opção não aparecer na sua conta, veja [Qualquer outra IA](#qualquer-outra-ia).

### Claude

1. Em **Settings > Capabilities**, confirme que a execução de código e criação de arquivos está ligada.
2. Na barra lateral, abra **Plugins**, clique em **Add** e em **Upload plugin**. Se a sua barra ainda mostrar **Customize**, vá em **Customize > Skills**, clique em **+**, **Create skill** e **Upload a skill**.
3. Envie o `escrita-humana.zip`.

### Gemini

1. No computador, entre em [gemini.google.com](https://gemini.google.com).
2. Abra **Customize > Skills** (pode estar dentro de **More**).
3. Clique em **Create** e depois em **Upload**.
4. Escolha o `escrita-humana.zip`, revise e clique em **Create**.

É preciso ter 18 anos ou mais.

### Ferramentas de terminal e editores

Copie a pasta `escrita-humana`, a que contém o `SKILL.md`, para a pasta de skills da ferramenta:

| Ferramenta | Pasta para todos os projetos | Pasta de um projeto só |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Cursor | `~/.agents/skills/` | `.agents/skills/` |
| GitHub Copilot | `~/.copilot/skills/` | `.github/skills/` |
| Antigravity | `~/.gemini/config/skills/` | `.agents/skills/` |

Exemplo para o Codex e o Cursor, em Linux ou macOS:

```bash
mkdir -p ~/.agents/skills
cp -r escrita-humana ~/.agents/skills/
```

No Windows, com PowerShell:

```powershell
New-Item -ItemType Directory -Force "$HOME\.agents\skills"
Copy-Item -Recurse escrita-humana "$HOME\.agents\skills\"
```

Para outra ferramenta, troque a pasta de destino. Reinicie a ferramenta se a skill não aparecer.

### Qualquer outra IA

Serve para ferramentas sem suporte a skills ou para contas em que a opção não aparece. Crie um projeto ou assistente personalizado, cole o conteúdo do [SKILL.md](escrita-humana/SKILL.md) nas instruções e anexe os três arquivos de `references`. Se as instruções tiverem limite de tamanho, anexe também o `SKILL.md` e escreva: "Siga o arquivo SKILL.md em toda revisão de texto". Sem execução de código, a IA faz a conferência pela leitura.

## Como usar

Peça do seu jeito:

- "Tira a cara de IA desta introdução e não mexe nas citações."
- "Esse post está robótico, deixa mais natural."
- "Limpa este texto que copiei do chatbot para eu colar no Word."
- "Este trecho parece feito por IA? Só aponta os sinais."

Se você mandar junto dois ou três textos seus, a revisão segue a sua voz.

O verificador também roda sozinho, com Python 3.8 ou mais novo, em arquivos .txt, .md, .docx e .pptx:

```bash
python3 escrita-humana/scripts/varredura.py analisar texto.docx
python3 escrita-humana/scripts/varredura.py comparar original.docx revisado.docx
```

## Limites

- **Não é detector.** Na medição, 37 de 138 textos de IA ficaram abaixo do limite do script, e 6 de 338 trechos humanos passaram dele. Não use o resultado para acusar ninguém.
- **Não garante nada em detector de IA**, e não foi feita para isso. A exigência de declarar o uso de IA em revista, banca ou edital continua valendo depois da revisão.
- **Não confirma que uma fonte é verdadeira.** Ela aponta o que parece errado. Abrir a referência continua sendo tarefa de quem assina.
- **A amostra medida é pequena** e não inclui posts de rede social.

## Fonte e licença

Autor: Lucas Duarte ([@LucasCoutoDuarte](https://github.com/LucasCoutoDuarte)).

Adaptado do ensaio [Wikipédia:Sinais de texto gerado por inteligência artificial](https://pt.wikipedia.org/wiki/Wikip%C3%A9dia:Sinais_de_texto_gerado_por_intelig%C3%AAncia_artificial), escrito por colaboradores da Wikipédia em português (revisão 73274816). Como o original, este trabalho está sob a licença [Creative Commons Atribuição-CompartilhaIgual 4.0 Internacional](https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br): você pode usar, adaptar e redistribuir, desde que dê o crédito e mantenha a mesma licença.
