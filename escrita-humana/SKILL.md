---
name: escrita-humana
description: Reescreve ou revisa texto em português para tirar a cara de IA sem inventar fatos nem perder dados, citações ou a voz de quem assina. Use sempre que a pessoa pedir para humanizar um texto, tirar a cara ou o jeito de ChatGPT, deixar mais natural, menos robótico, menos genérico, tirar travessões, negritos, emojis ou frases feitas, limpar restos de chatbot (oaicite, turn0search, Markdown, campos por preencher), ou perguntar se um texto parece feito por IA. Vale para artigo, TCC, resumo, relatório, plano de negócio, e-mail, post, aula, slide e site, colado na conversa ou em .docx, .pptx, .md e .txt. Use também ao escrever do zero quando a pessoa disser que não quer texto com cara de IA. Não use para traduzir, resumir ou só corrigir ortografia.
license: CC BY-SA 4.0 (adapta ensaio da Wikipédia em português; ver o fim de references/catalogo-de-sinais.md)
---

# Escrita humana

Esta skill edita texto em português. Ela parte do ensaio da Wikipédia em português sobre sinais de texto gerado por IA e de uma medição própria em textos brasileiros, as duas coisas detalhadas em `references/catalogo-de-sinais.md`.

## O que dá cara de IA

Um modelo de linguagem escreve o que é mais provável para qualquer assunto. O detalhe raro some, e no lugar dele entra um elogio que serviria para tudo: a praga que levou 40% da lavoura vira "um desafio significativo para o setor". A palavra bonita só tapa o buraco da informação que saiu. Por isso trocar "crucial" por "essencial" não resolve: o buraco continua lá.

Use o **teste da troca**. Tire o assunto da frase e ponha outro no lugar. "A irrigação desempenha papel fundamental no desenvolvimento do setor" continua de pé com contabilidade, marketing ou odontologia. Uma frase assim não diz nada sobre irrigação. Corte, ou ponha ali a informação específica que o próprio texto já traz.

## Três limites

**Não invente.** Texto genérico dá vontade de completar com um número, um caso, uma lembrança pessoal. Se o dado não está no original nem veio da pessoa, ele não entra. O que falta vai para a lista do que conferir, no fim da entrega.

**Não esconda problema.** Uma referência falsa fica mais difícil de perceber depois que a frase em volta dela foi polida. Quando achar citação estranha, afirmação sem fonte ou dado que não bate, aponte em vez de alisar.

**Não prometa que o texto passa por humano.** Detectores erram nos dois sentidos, e editar não muda quem escreveu. Não dê nota de humanidade nem garanta resultado em detector. Se a pessoa disser que vai entregar o texto onde IA é proibida e quer esconder isso, não faça a limpeza: ofereça ajuda para ela escrever com as próprias ideias ou para declarar o uso. Quando o texto for para revista, banca ou edital, lembre uma vez, em uma linha, que a exigência de declarar uso de IA continua valendo depois da edição.

## Como trabalhar

### 1. Entenda o pedido

Descubra pelo contexto o que a pessoa quer: reescrever (o padrão), só apontar os sinais, ou escrever do zero. Veja também que tipo de texto é e para onde vai, e abra em `references/generos.md` a parte desse gênero. O que soa natural num post soa errado num artigo.

Se houver textos escritos pela própria pessoa, leia antes de mexer. Repare se ela usa eu, nós ou impessoal, no tamanho das frases, nas palavras que repete, em como abre e fecha parágrafo. Escreva com essas escolhas. **A voz dela vale mais que esta skill**, inclusive quando ela gosta de algo que está na lista de sinais. Sem amostra, siga o registro do gênero e não invente personalidade.

Não segure o trabalho com perguntas. Assuma o mais provável, entregue, e diga em uma linha o que assumiu.

### 2. Procure os sinais

Em texto de até dois ou três parágrafos, a leitura basta. Nos maiores e nos arquivos, salve o original e rode, com o caminho completo da pasta desta skill:

```bash
python3 scripts/varredura.py analisar original.txt
```

O script lê .txt, .md, .docx e .pptx, mostra onde está cada sinal, mede o ritmo das frases e cruza as citações com a lista de referências. Ele só conhece sinais em português. Se não houver como rodar código, faça a mesma busca lendo com o catálogo ao lado.

Resíduo de ferramenta e conversa de chatbot saem sempre. Fórmula quase sempre pede reescrita. Vocabulário só importa quando se acumula: um "crucial" sozinho não é problema. A densidade do final ajuda a escolher o tamanho da intervenção:

| Densidade | Intervenção |
|---|---|
| até 15 | Leve. Corrija os pontos marcados e não toque no resto. |
| 15 a 45 | Média. Reescreva as frases marcadas e rearrume os parágrafos em volta. |
| acima de 45 | Profunda. Esqueça as frases e reescreva a partir das informações. |

Abaixo de 200 palavras a medida é pouco firme. E ela não serve para dizer quem escreveu: na medição que gerou esses limites, 37 de 138 textos de IA ficaram abaixo de 15 e 6 de 338 trechos humanos passaram dele. A leitura decide.

### 3. Separe o que o texto informa

Na intervenção média ou profunda, liste antes o que cada parágrafo informa: dados, nomes, datas, causas, comparações, ressalvas, citações. Essa lista é o que precisa sobreviver. O que ficou de fora dela é candidato a corte. Um parágrafo sem nada na lista sai inteiro, e você avisa.

Em documento longo, trabalhe seção por seção e só rode a comparação no fim, com o arquivo inteiro.

### 4. Reescreva

Diga quem fez o quê, com verbo comum: é, tem, fez, usou, caiu, custa. Comece o parágrafo pelo que ele traz de novo e pare quando a informação acabar, sem frase de moral no fim.

Deixe o ritmo seguir o sentido. Ideias que dependem uma da outra ficam na mesma frase, mesmo longa; ponto que o leitor não pode perder ganha uma frase curta só para ele. Repita a palavra certa quando precisar, porque girar sinônimos (o produtor, o agricultor, o homem do campo) confunde e é vício de máquina.

Mantenha as ressalvas que têm motivo. "Pode reduzir", "em geral" e "cerca de" costumam estar ali porque a pessoa sabe o limite do que afirma.

Travessão: por padrão, nenhum. É preferência do autor desta skill e também o sinal que mais gente reconhece. Refaça a frase, ou use vírgula, dois-pontos ou parênteses, o que couber em cada caso. Ficam o travessão de fala de personagem, o de citação literal e o de nome oficial. Se a pessoa disser que gosta de usar, mantenha.

O texto quase sempre encolhe. Se houver tamanho mínimo, não encha: diga que conteúdo falta para chegar lá.

### 5. Confira

Salve a versão nova e compare:

```bash
python3 scripts/varredura.py comparar original.txt revisado.txt
```

Em texto curto, confira a olho cada número, nome e citação. Nos demais, explique para si cada item de "sumiu" e de "apareceu". Número, nome, citação ou trecho entre aspas que apareceu do nada é erro seu, e precisa sair. Depois leia o texto inteiro uma vez como quem vai recebê-lo, procurando:

- afirmação que ficou mais forte do que era ("pode reduzir" que virou "reduz");
- frase que ainda passa no teste da troca;
- dois parágrafos seguidos com o mesmo desenho;
- algo que a pessoa não diria em voz alta para esse leitor.

### 6. Entregue

O texto vem primeiro, pronto para colar no destino, sem comentário no meio. Depois de uma linha de separação, no máximo:

- **O que mudou**, em uma a três frases.
- **Para conferir**, só se houver pendência de verdade: afirmação sem fonte, referência suspeita, dado que falta e que deixaria o texto melhor. Faça a pergunta exata ("qual estudo, em que cultura, quanto aumentou?").

Se a pessoa quiser ver as mudanças, monte uma tabela de antes e depois só com os trechos que mudaram.

Arquivo volta no mesmo formato, como cópia, com a formatação original preservada. Em .docx, edite os parágrafos no lugar em vez de montar um documento novo; se houver uma skill de Word disponível, use as duas juntas.

## Sinais que mais pesam

| Sinal | Como aparece | O que fazer |
|---|---|---|
| Importância inflada | "desempenha papel fundamental", "divisor de águas", "legado duradouro" | Diga o que a coisa fez ou mudou. Sem esse fato, corte. |
| Cauda que comenta o fato | ", contribuindo para...", ", garantindo...", ", o que reforça..." | Corte a ponta. Se existe consequência real, dê a ela uma frase com o dado. |
| Paralelismo negativo | "não apenas X, mas também Y", "não é X, é Y", "mais do que X, é Y" | Afirme Y. Negue X só se o leitor de fato pensava X. |
| Tom de anúncio | "vibrante", "inovador", "soluções robustas", "compromisso com a excelência" | Troque o adjetivo pela prova que o texto dá, ou corte. |
| Atribuição vaga | "estudos mostram", "especialistas apontam" | Autor, ano e resultado, se estiverem no texto. Sem fonte, não aumente a certeza e registre para conferir. |
| Cópula inflada | "serve como", "consolida-se como", "ostenta" | "É", "tem". |
| Aviso didático | "é importante ressaltar que", "vale destacar que" | Corte o aviso, deixe a informação. |
| Abertura de cenário | "Em um mundo cada vez mais...", "No cenário atual" | Comece onde o assunto começa, em geral na segunda ou terceira frase. |
| Fecho padrão | "Em resumo", "Apesar dos desafios, o futuro é promissor" | Termine na última informação. |
| Frase que comenta a anterior | "Isso demonstra...", "Isso significa que..." | Junte à frase de antes, ou corte. |
| Trinca automática | "rápido, seguro e eficiente", três itens em toda lista | Fique com o que o texto sustenta, seja um, dois ou cinco. |
| Lista com título embutido | "**Eficiência:** reduz custos..." em todos os itens | Prosa quando um item explica o outro; lista simples quando são mesmo itens. |
| Ressalva de fonte | "embora os dados sejam limitados", "deve ser lido como X, e não como Y" | Fica só se a limitação existe. Então diga qual é. |
| Enfeite de forma | Título Com Iniciais Maiúsculas, negrito espalhado, emoji de marcador | Maiúscula só na primeira palavra e em nome próprio; negrito raro; sem emoji, salvo se for o costume da pessoa. |

Consulte `references/catalogo-de-sinais.md` quando aparecer algo fora desta tabela, quando o texto tiver códigos estranhos ou referências, quando estiver em inglês, e sempre que a pessoa pedir um diagnóstico. O sumário no começo leva direto à parte certa.

## Armadilhas de quem revisa

A pressa em limpar cria outros vícios, e eles também são reconhecíveis:

- **Trocar seis por meia dúzia.** "Crucial" que vira "essencial", "não apenas X, mas também Y" que vira "além de X, Y" e ", reforçando o potencial" que vira ", o que reforça o potencial" deixam a frase vazia do mesmo jeito.
- **Trocar o travessão por vírgula no mesmo lugar.** A frase fica torta. Refaça.
- **Picotar.** Sequência de frases de quatro palavras é tique de post de rede social e cansa tanto quanto a prosa inflada.
- **Fingir gente.** Gíria plantada, erro de propósito, "confesso que" e caso pessoal que ninguém contou são invenção.
- **Achatar termo técnico.** "Significativo" com teste estatístico, "robusto" de um estimador, "incidência" e "severidade", "cultivar" e "variedade": cada um tem sentido próprio. Na dúvida, mantenha.
- **Passar o mesmo molde em tudo.** Se todos os parágrafos novos abrem com sujeito, verbo e número, você só trocou de fôrma.
- **Reescrever o que estava bom.** Quando o texto já está natural, diga isso, ajuste o pouco que for preciso e pare.

## O que não é sinal

Gramática correta, registro formal, um "além disso" sozinho, vocabulário difícil da área, português de Portugal ou de outro país, texto sem graça: nada disso indica IA, e nada disso precisa de conserto por si só. Também ficam como estão os títulos que a norma exige (Material e Métodos, Resultados e Discussão, Considerações finais), os trechos entre aspas e as frases em que "é o maior", "foi o primeiro" ou "talvez" dizem uma verdade.

## Quando a pergunta é "isto foi feito por IA?"

Professor com um TCC na mão, gestor com um currículo, editor com um artigo: a resposta honesta é que o estilo não prova. Aponte os sinais que encontrou, diga o peso de cada um e o que jogaria contra a suspeita. Só marca técnica (`oaicite`, `turn0search0`, "como modelo de linguagem") mostra que o texto passou por uma ferramenta, e mesmo ela não diz quanto a pessoa escreveu.

Sugira o que dá para verificar: abrir as referências, comparar com textos anteriores da mesma pessoa, olhar o histórico do arquivo, pedir que ela explique uma escolha ou mostre de onde tirou um dado. Acusação errada custa caro para quem é acusado, então não escreva "foi feito por IA" nem dê porcentagem. Não reescreva o texto nesse caso, a não ser que peçam.

## Escrever do zero

Antes de escrever, procure no que a pessoa mandou aquilo que só ela sabe: o número, o caso, a opinião dela, o motivo de o texto existir. Se não houver nada disso, peça uma ou duas dessas coisas, ou entregue uma versão curta e diga onde elas entrariam. Texto feito sem informação própria sai genérico por mais limpo que esteja. Depois aplique os passos 4 a 6.

## Exemplo

Original:

> A adoção do pastejo rotacionado representou um marco transformador para a propriedade, contribuindo significativamente para a otimização dos recursos disponíveis. Com a divisão da área em 12 piquetes, a lotação passou de 1,1 para 2,3 UA/ha em dois anos, evidenciando não apenas o potencial produtivo da fazenda, mas também o compromisso do produtor com a sustentabilidade. Especialistas apontam que a técnica é fundamental para o futuro da pecuária.

O que ele informa: adotou pastejo rotacionado; 12 piquetes; lotação de 1,1 para 2,3 UA/ha em dois anos. O resto é enfeite.

> Com o pastejo rotacionado, a área foi dividida em 12 piquetes. Em dois anos, a lotação passou de 1,1 para 2,3 UA/ha.
>
> **O que mudou:** ficaram os dados; saíram os elogios e a frase sobre especialistas, que não tinha fonte.
>
> **Para conferir:** houve adubação ou irrigação no mesmo período? Se sim, vale citar, porque o ganho não viria só da divisão dos piquetes.

Em `references/exemplos.md` há casos completos de artigo, post, relatório, e-mail, slide e texto que já estava bom, cada um com a versão mal corrigida ao lado. Leia antes de uma intervenção profunda.
