# Escrita humana

Skill para assistentes de IA que revisa textos em português e tira deles a cara de texto de IA, sem inventar fatos e sem perder dados, citações ou a voz de quem assina.

Funciona com artigo, TCC, relatório, plano de negócio, e-mail, post, aula, slide e site.

- [Por que isso importa](#por-que-isso-importa)
- [Antes e depois](#antes-e-depois)
- [O que ela faz](#o-que-ela-faz)
- [Instalação](#instalação)
- [Como usar](#como-usar)
- [Limites](#limites)
- [Fonte e licença](#fonte-e-licença)

## Por que isso importa

Um modelo de linguagem escreve o que é mais provável para qualquer assunto. O detalhe raro some, e no lugar dele entra um elogio que serviria para tudo. A praga que levou 40% da lavoura vira "um desafio significativo para o setor".

Quem perde é o leitor. Ele termina o parágrafo sem saber o que aconteceu, onde, quanto e segundo quem. Num relatório, isso atrapalha uma decisão. Num artigo, esconde afirmação sem fonte. Num e-mail, enterra o pedido na quarta linha.

Trocar "crucial" por "essencial" não conserta nada, porque o buraco de informação continua lá. Esta skill parte do que o texto informa e reescreve a partir disso. O que falta vira pergunta para o autor.

Há também o problema da língua. As listas de palavras mais conhecidas saíram de estudos em inglês, e lista traduzida não funciona automaticamente em português. Por isso os sinais usados aqui foram contados em 117 mil palavras escritas por pessoas e 47 mil geradas por IA, todas em português. Os números e as ressalvas estão no [catálogo de sinais](escrita-humana/references/catalogo-de-sinais.md).

## Antes e depois

> A adoção do pastejo rotacionado representou um marco transformador para a propriedade, contribuindo significativamente para a otimização dos recursos disponíveis. Com a divisão da área em 12 piquetes, a lotação passou de 1,1 para 2,3 UA/ha em dois anos, evidenciando não apenas o potencial produtivo da fazenda, mas também o compromisso do produtor com a sustentabilidade.

Depois:

> Com o pastejo rotacionado, a área foi dividida em 12 piquetes. Em dois anos, a lotação passou de 1,1 para 2,3 UA/ha.

E a pergunta que acompanha a entrega: houve adubação ou irrigação no mesmo período? Se sim, vale citar, porque o ganho não viria só da divisão dos piquetes.

Há mais casos em [exemplos.md](escrita-humana/references/exemplos.md), cada um com a versão mal corrigida ao lado.

## O que ela faz

- Reescreve frases feitas, elogio vazio, travessão em excesso, negrito espalhado e lista com rótulo em todo item.
- Limpa restos de chatbot, como `oaicite`, `turn0search0`, Markdown exposto e campos por preencher.
- Compara original e revisado e mostra número, citação ou nome que sumiu ou apareceu.
- Cruza as citações do texto com a lista de referências e confere o dígito dos ISBN.
- Adapta a revisão ao gênero: o que soa natural num post soa errado num artigo.
- Deixa quieto o texto que já está bom.

```text
escrita-humana/
├── SKILL.md                        instruções principais
├── references/
│   ├── catalogo-de-sinais.md       todos os sinais, com exemplos e medição
│   ├── generos.md                  o que muda em cada tipo de texto
│   └── exemplos.md                 casos completos de antes e depois
└── scripts/
    └── varredura.py                verificador, só com a biblioteca padrão do Python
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
