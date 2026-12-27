#!/usr/bin/env python3
"""Varredura de sinais de texto gerado por IA em português.

Uso:
  python3 varredura.py analisar TEXTO [--json] [--trechos N]
  python3 varredura.py comparar ORIGINAL REVISADO [--json]

TEXTO pode ser .txt, .md, .docx, .pptx ou "-" para ler da entrada padrão.
Só usa a biblioteca padrão do Python (3.8 ou mais novo).

O resultado é uma lista de pistas para quem edita. Não prova que um texto foi
escrito por IA e não substitui a leitura.
"""

import argparse
import json
import re
import statistics
import sys
import unicodedata
import zipfile
from collections import Counter, OrderedDict
from pathlib import Path
from xml.etree import ElementTree as ET

TRAVESSAO = "\u2014"
MEIA_RISCA = "\u2013"

# ---------------------------------------------------------------------------
# 1. Leitura dos arquivos
# ---------------------------------------------------------------------------


class Bloco:
    """Um pedaço do documento: título, item de lista, parágrafo ou célula."""

    __slots__ = ("bruto", "texto", "tipo", "nivel", "negritos", "n")

    def __init__(self, bruto, tipo, n, nivel=0, negritos=None, texto=None):
        self.bruto = bruto
        self.texto = limpar_marcacao(bruto) if texto is None else texto
        self.tipo = tipo
        self.nivel = nivel
        self.negritos = negritos or []
        self.n = n


def limpar_marcacao(s):
    s = re.sub(r"^\s{0,3}#{1,6}\s+", "", s)
    s = re.sub(r"^\s*(?:[-*+\u2022\u25aa\u25e6\u00b7]|\d{1,3}[.)])\s+", "", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", s)
    return s.strip()


RE_ITEM = re.compile(r"^\s*(?:[-*+\u2022\u25aa\u25e6\u00b7\u2013]|\d{1,3}[.)])\s+\S")
RE_TITULO_MD = re.compile(r"^\s{0,3}(#{1,6})\s+(\S.*)$")


def juntar_linhas_quebradas(linhas):
    """Refaz parágrafos de textos com quebra fixa de coluna (cerca de 80)."""
    saida, i = [], 0
    while i < len(linhas):
        j = i
        while j < len(linhas) and linhas[j].strip():
            j += 1
        trecho = linhas[i:j]
        comuns = [l for l in trecho if not RE_ITEM.match(l) and not RE_TITULO_MD.match(l)]
        cheias = comuns[:-1]
        quebrado = (
            len(comuns) >= 3
            and len(comuns) == len(trecho)
            and all(45 <= len(l) <= 110 for l in cheias)
            and sum(l.rstrip()[-1:] in ".!?:;" for l in cheias) <= len(cheias) / 2
        )
        if quebrado:
            saida.append((i + 1, " ".join(l.strip() for l in trecho)))
        else:
            saida.extend((i + 1 + k, l) for k, l in enumerate(trecho))
        if j < len(linhas):
            saida.append((j + 1, ""))
        i = j + 1
    return saida


def ler_texto_puro(conteudo):
    conteudo = conteudo.replace("\r\n", "\n").replace("\r", "\n")
    linhas = juntar_linhas_quebradas(conteudo.split("\n"))
    blocos, em_codigo = [], False
    for k, (n, linha) in enumerate(linhas):
        s = linha.strip()
        if not s:
            continue
        if s.startswith("```"):
            em_codigo = not em_codigo
            blocos.append(Bloco(s, "codigo", n, texto=""))
            continue
        if em_codigo:
            blocos.append(Bloco(s, "codigo", n, texto=""))
            continue
        negritos = [a or b for a, b in re.findall(r"\*\*(.+?)\*\*|__(.+?)__", s)]
        m = RE_TITULO_MD.match(s)
        if m:
            blocos.append(Bloco(s, "titulo", n, nivel=len(m.group(1)), negritos=negritos))
        elif s.startswith("|") and s.endswith("|"):
            blocos.append(Bloco(s, "tabela", n, negritos=negritos))
        elif RE_ITEM.match(s):
            blocos.append(Bloco(s, "item", n, negritos=negritos))
        else:
            antes = k == 0 or not linhas[k - 1][1].strip()
            limpo = limpar_marcacao(s)
            curto = len(limpo.split()) <= 12 and limpo[-1:] not in ".!?:;,\u2026"
            so_negrito = len(negritos) == 1 and limpo == negritos[0].strip()
            tem_mais = k + 1 < len(linhas)
            if tem_mais and curto and (antes or so_negrito) and re.search(r"[A-Za-zÀ-ÿ]", limpo):
                blocos.append(Bloco(s, "titulo", n, nivel=0, negritos=negritos))
            else:
                blocos.append(Bloco(s, "paragrafo", n, negritos=negritos))
    return blocos


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"


def ler_docx(caminho):
    with zipfile.ZipFile(caminho) as z:
        raiz = ET.fromstring(z.read("word/document.xml"))
        nomes = {}
        if "word/styles.xml" in z.namelist():
            for st in ET.fromstring(z.read("word/styles.xml")).iter(W + "style"):
                nome = st.find(W + "name")
                nomes[st.get(W + "styleId")] = (nome.get(W + "val") if nome is not None else "").lower()
    blocos, conta = [], [0]

    def paragrafo(p, em_tabela):
        partes, negritos = [], []
        for r in p.iter(W + "r"):
            t = "".join(
                (x.text or "") if x.tag == W + "t" else " " if x.tag in (W + "tab", W + "br") else ""
                for x in r
            )
            partes.append(t)
            b = r.find(W + "rPr/" + W + "b")
            if b is not None and b.get(W + "val") not in ("0", "false") and t.strip():
                negritos.append(t.strip())
        texto = "".join(partes).strip()
        if not texto:
            return
        conta[0] += 1
        est = p.find(W + "pPr/" + W + "pStyle")
        nome = nomes.get(est.get(W + "val"), "") if est is not None else ""
        m = re.search(r"(?:heading|título|titulo)\s*(\d)?", nome)
        if em_tabela:
            tipo, nivel = "tabela", 0
        elif m or nome == "title":
            tipo, nivel = "titulo", int(m.group(1) or 1) if m else 0
        elif p.find(W + "pPr/" + W + "numPr") is not None or "list" in nome:
            tipo, nivel = "item", 0
        elif RE_ITEM.match(texto):
            tipo, nivel = "item", 0
        else:
            tipo, nivel = "paragrafo", 0
        blocos.append(Bloco(texto, tipo, conta[0], nivel=nivel, negritos=negritos))

    def andar(el, em_tabela=False):
        for filho in el:
            if filho.tag == W + "p":
                paragrafo(filho, em_tabela)
            elif filho.tag == W + "tbl":
                andar(filho, True)
            elif filho.tag in (W + "tr", W + "tc", W + "sdt", W + "sdtContent", W + "ins"):
                andar(filho, em_tabela)

    corpo = raiz.find(W + "body")
    andar(corpo if corpo is not None else raiz)
    return blocos


def ler_pptx(caminho):
    blocos = []
    with zipfile.ZipFile(caminho) as z:
        slides = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        slides.sort(key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
        for conta, nome in enumerate(slides, 1):
            raiz = ET.fromstring(z.read(nome))
            for sp in raiz.iter(P + "sp"):
                ph = sp.find(P + "nvSpPr/" + P + "nvPr/" + P + "ph")
                titulo = ph is not None and ph.get("type") in ("title", "ctrTitle")
                for p in sp.iter(A + "p"):
                    partes, negritos = [], []
                    for r in p.iter(A + "r"):
                        t = "".join(x.text or "" for x in r.iter(A + "t"))
                        partes.append(t)
                        pr = r.find(A + "rPr")
                        if pr is not None and pr.get("b") == "1" and t.strip():
                            negritos.append(t.strip())
                    texto = "".join(partes).strip()
                    if texto:
                        blocos.append(
                            Bloco(texto, "titulo" if titulo else "item", conta,
                                  nivel=1 if titulo else 0, negritos=negritos)
                        )
    return blocos


def carregar(caminho):
    """Devolve (blocos, tipo de arquivo)."""
    if caminho == "-":
        return ler_texto_puro(sys.stdin.read()), "txt"
    p = Path(caminho)
    if not p.is_file():
        sys.exit(f"Arquivo não encontrado: {caminho}")
    ext = p.suffix.lower()
    try:
        if ext == ".docx":
            return ler_docx(p), "docx"
        if ext == ".pptx":
            return ler_pptx(p), "pptx"
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        sys.exit(f"Não consegui abrir {p.name} como {ext}: {e}")
    if ext in (".pdf", ".doc", ".odt", ".rtf"):
        sys.exit(f"{ext} não é lido aqui. Extraia o texto para .txt ou .docx e rode de novo.")
    dados = p.read_bytes()
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return ler_texto_puro(dados.decode(cod)), ("md" if ext in (".md", ".markdown") else "txt")
        except UnicodeDecodeError:
            continue
    sys.exit("Codificação de texto não reconhecida.")


# ---------------------------------------------------------------------------
# 2. Frases
# ---------------------------------------------------------------------------

_ABREV = (
    r"et al|dr|dra|drs|sr|sra|srs|prof|profa|exmo|exma|eng|enga|pp?|vol|v|nº|ed|eds|figs?|tab|cf|ex|"
    r"arts?|inc|cvs?|spp?|ssp|subsp|var|pv|cap|orgs?|coord|trad|ca|obs|págs?|aprox|máx|mín|tel|av|"
    r"ltda|cia|vs|ibid|séc|núm|n|f|a\.c|d\.c|i\.e|e\.g|s\.l|s\.n"
)
RE_ABREV = re.compile(r"(?<![\w.])(" + _ABREV + r")\.", re.I)
RE_INICIAL = re.compile(r"(?<![\wÀ-ÿ])([A-ZÀ-Ý])\.(?=\s|[A-Z])")
RE_CORTE = re.compile(r"(?<=[.!?\u2026])([\"\u201d\u2019')\]]*)\s+(?=[\"\u201c\u2018'(\[]?[A-ZÀ-Ý])")
RE_PALAVRA = re.compile(r"[A-Za-zÀ-ÿ\d]+(?:[-'\u2019.,/][A-Za-zÀ-ÿ\d]+)*")


def frases(texto):
    t = RE_ABREV.sub(lambda m: m.group(1) + "\x00", texto)
    t = RE_INICIAL.sub(lambda m: m.group(1) + "\x00", t)
    t = RE_CORTE.sub(lambda m: m.group(1) + "\x01", t)
    return [f.replace("\x00", ".").strip() for f in t.split("\x01") if f.strip()]


def palavras(texto):
    return RE_PALAVRA.findall(texto)


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------------------
# 3. Sinais
# ---------------------------------------------------------------------------
# Cada linha: (nome, peso, expressão). O peso reflete quanto o sinal separou os
# exemplos de IA do ensaio da Wikipédia de textos humanos anteriores a 2022.
# Para acrescentar um sinal seu, basta incluir uma linha.

_IMP = (
    r"(?:fundamenta(?:l|is)|crucia(?:l|is)|essencia(?:l|is)|centra(?:l|is)|vita(?:l|is)|decisiv[oa]s?|"
    r"importantes?|estratégic[oa]s?|significativ[oa]s?|determinantes?|primordia(?:l|is)|relevantes?|"
    r"indispensáve(?:l|is)|imprescindíve(?:l|is)|transformador(?:a|es|as)?)"
)

# Começo de linha ou de frase.
INICIO = r"(?:^|(?<=[.!?]\s))"

RESIDUOS = [
    ("marca de citação do ChatGPT", r":?contentReference\[oaicite:\d+\](?:\{index=\d+\})?|oai_?citation[:\d]*|oaicite:\d+"),
    ("marca de busca do ChatGPT", r"(?:cite|i|navlist)?turn\d+(?:search|image|news|file|view|fetch|product|academia)\d+"),
    ("índice de atribuição do ChatGPT", r"attributableIndex|\{\"attribution\"[^}]*\}+"),
    ("marca de citação do Gemini", r"\[cite(?:_start|_end)?(?::\s*[\d,\s]+)?\]|\[span_\d+\]\((?:start|end)_span\)"),
    ("marca de citação do Grok", r"<?/?grok[-_]card\b[^>\n]*>?|grok_render_citation_card_json"),
    ("marca de citação do DeepSeek", r"\u3010\d+\u2020[^\u3011]*\u3011"),
    ("marca de anexo do Perplexity", r"\[(?:attached_file|web):\d+\]|ppl-ai-file-upload"),
    ("bloco de escrita do ChatGPT", r":::\s*[a-zé]+\s*\{[^}]*\}|^:::\s*$"),
    ("rastreio de IA no endereço", r"utm_source=(?:chatgpt\.com|openai|copilot\.com|perplexity(?:\.ai)?)|referrer=grok\.com"),
    ("seta de retorno de nota", r"\u21a9\ufe0e?"),
    ("fonte colada do ChatGPT", r"(?-i:(?<![\w+])[A-ZÀ-Ý][A-Za-zÀ-ÿ.]{3,}(?: [A-ZÀ-Ý][A-Za-zÀ-ÿ.]+){0,2}\+[1-9](?!\d))"),
    ("caractere de uso privado", r"[\ue000-\uf8ff]+"),
]

LACUNAS = [
    ("campo por preencher", r"\[(?:seu|sua|nome|insir|inser|adicion|acrescent|descrev|título|data|link|cidade|empresa|cargo|"
                            r"preench|complet|your|insert|name|company|endereço|telefone|e-?mail|número|valor|local|breve|liste|"
                            r"especifi|inclu|coloqu|informe|citar|fonte)[^\]\n]{0,120}\](?!\()"),
    ("campo por preencher", r"\((?:acrescente|adicione|insira|inserir|inclua|incluir|preencha|coloque|se disponível|se aplicável)\b[^)\n]{0,80}\)"),
    ("campo por preencher", r"\b(?:INSERT|PASTE|INSERIR|COLAR|SOURCE)_[A-Z_\d]+\b"),
    ("data provisória", r"\b\d{4}-(?:xx|mm|\d{2})-(?:xx|dd)\b|\bxx/xx/(?:\d{4}|xxxx)\b|\bdd/mm/aaaa\b"),
]

CONVERSA = [
    ("resposta de chatbot", r"^(?:claro|certamente|com certeza|perfeito|ótima pergunta|excelente pergunta|entendido|sem problemas)\s*[!,.:](?=\s)"),
    ("resposta de chatbot", r"\b(?:aqui está|aqui estão|segue(?: abaixo)?|seguem)\s+(?:uma?\s+|a\s+|o\s+|sua\s+|seu\s+|algumas?\s+)?(?:versão|versões|texto|rascunho|sugest\w+|proposta|modelo|exemplos?|resumo|visão geral|reescrita)\b"),
    ("fórmula de cortesia", r"\bespero que (?:isso|isto|esta?|essa|este|o texto|a resposta)[^.!?\n]{0,40}\b(?:ajude|ajudem|seja útil|encontre bem|esteja bem)\b"),
    ("oferta de ajuda", r"\bse (?:você |vocês )?(?:quiser|precisar|desejar|preferir)\b[^.!?\n]{0,60}\b(?:posso|me avise|é só (?:falar|pedir|me|dizer)|fique à vontade|estou à disposição)\b"),
    ("oferta de ajuda", r"\b(?:gostaria|quer|deseja) que eu\b|\bposso (?:também )?(?:adaptar|ajustar|gerar|transformar|converter|reescrever|criar uma versão)\b"),
    ("apresentação como IA", r"\bcomo (?:um |uma )?(?:grande )?(?:modelo de linguagem|inteligência artificial|IA)\b(?=[,\s])"),
    ("data-limite do modelo", r"\baté (?:a )?minha última atualização\b|\bmeu (?:conhecimento|treinamento) (?:vai|se limita|foi)\b"),
    ("concordância automática", r"\bvocê (?:tem|está) (?:toda a |absolutamente |coberto de )?raz(?:ão|ões)\b"),
    ("nota sobre a própria busca", r"\bn(?:as|os) (?:fontes|resultados) (?:fornecid[oa]s|disponíveis|d[ea] (?:busca|pesquisa))\b|\bcom base nas informações (?:disponíveis|fornecidas)\b"),
]

FORMULAS = [
    # importância, legado, tendências
    ("importância inflada", 3, r"\b(?:papel|papéis|função|lugar|posição)\s+(?:\w+mente\s+|cada vez mais\s+|mais\s+|muito\s+)?" + _IMP + r"\b"),
    ("importância inflada", 3, r"\b(?:divisor de águas|pedra angular|ponto de (?:virada|inflexão)|mudança de paradigma|peças?-chave|marca indelével|marco (?:histórico|importante|decisivo|fundamental|significativo|crucial))\b"),
    ("importância inflada", 3, r"\b(?:marc|represent|constitu|signific|simboliz)\w*\s+(?:um|uma)\s+(?:\w+\s+)?(?:marco|virada|mudança|novo capítulo|nova era|avanço|passo|salto|momento)\s*(?:\w+mente\s+)?" + _IMP + r"?"),
    ("importância inflada", 2, r"\bde (?:suma|extrema|grande|vital|fundamental) importância\b|\b(?:destac|sublinh|reforç|evidenci|ressalt|realç|demonstr)\w+\s+(?:ainda mais\s+)?(?:a|sua|o)\s+(?:importância|relevância|papel|legado|compromisso|necessidade)\b"),
    ("legado e testemunho", 3, r"\blegado\s+(?:duradouro|vivo|inestimável|histórico|cultural)|\b(?:testemunho|prova viva|lembrete)\s+(?:d[aeo]s?|duradouro|vivo|poderoso)\b|\bprofundamente (?:enraizad|arraigad)\w+"),
    ("tendência mais ampla", 3, r"\b(?:contexto|cenário|movimento|debate|discuss\w+|reflex\w+|panorama|tendência|mudança|história)s?\s+(?:\w+\s+)?mais\s+ampl[oa]s?\b"),
    # abertura de cenário
    ("abertura de cenário", 3, r"\b(?:em um|num|no) (?:mundo|cenário|mercado|ambiente|panorama) (?:cada vez mais|atual|contemporâneo|em (?:constante|rápida)|globalizado|digital|competitivo|dinâmico)\b|\bna era (?:digital|da informação|da inteligência)\b"),
    ("abertura de cenário", 2, r"\bem constante (?:evolução|transformação|mudança|crescimento)\b|\bnos dias (?:de hoje|atuais)\b|\bà medida que (?:o|a|os|as) [^.,]{3,50} (?:continua\w*|evolu\w+|avanç\w+)"),
    # avisos didáticos
    ("aviso didático", 2, r"\b(?:é|torna-se|faz-se)\s+(?:\w+mente\s+)?(?:importante|fundamental|crucial|essencial|imprescindível|relevante|válido|interessante)\s+(?:ressaltar|destacar|observar|notar|lembrar|salientar|mencionar|compreender|entender|reconhecer|considerar|frisar|enfatizar|pontuar|diferenciar|distinguir)\b"),
    ("aviso didático", 2, r"\b(?:vale|cabe|cumpre|convém|importa|merece)\s+(?:a pena\s+|também\s+|ainda\s+|aqui\s+)?(?:ressaltar|destacar|lembrar|salientar|mencionar|observar|notar|destaque|frisar|enfatizar|pontuar)\b"),
    # paralelismo negativo
    ("paralelismo negativo", 3, r"\bnão\s+(?:é\s+|são\s+|se trata\s+)?(?:apenas|só|somente|unicamente|meramente|simplesmente)\b[^.!?;]{1,180}?(?:\bmas\b|\bcomo também\b|\be sim\b|,\s*(?:é|são)\b)(?:\s+(?:também|ainda|sim|sobretudo))?"),
    ("paralelismo negativo", 3, r"\bnão\s+(?:é|são|se trata de|está em|está n[oa]s?)\s[^.!?;,]{1,90}(?:,\s*(?:é|são|mas|e sim|trata-se)\b|[.;]\s*(?:é|são|trata-se)\b)"),
    ("paralelismo negativo", 3, r"\bnão é sobre\b|\b(?:muito )?mais (?:do )?que (?:um|uma|apenas|só|simples)\b[^.!?;]{1,100}?,\s*(?:é|são|trata-se|representa|foi)\b"),
    ("paralelismo negativo", 1, r",\s*(?:em vez d[eoa]s?|ao invés d[eoa]s?|e não (?:apenas|como|de|um|uma|o|a))\s[^.!?;,]{2,80}[.!?]"),
    # análise em gerúndio
    ("gerúndio de arremate", 3, r",\s+(?:\w+mente\s+)?(?:contribuindo|garantindo|assegurando|promovendo|proporcionando|reforçando|destacando|sublinhando|enfatizando|evidenciando|consolidando|fortalecendo|impulsionando|refletindo|fomentando|simbolizando|celebrando|exibindo|realçando|marcando|moldando|transformando|elevando|potencializando|aprimorando|cultivando|encarnando|priorizando|preservando)\b"),
    ("gerúndio de arremate", 1, r",\s+(?:\w+mente\s+)?(?:permitindo|possibilitando|favorecendo|facilitando|otimizando|ampliando|oferecendo|criando|gerando|demonstrando|tornando(?:-[oa]s?|-se)?)\b"),
    ("cauda com \"o que\"", 1, r",\s+o que\s+(?:\w+mente\s+)?(?:reforç|contribu|demonstr|evidenci|mostr|garant|aproxim|torn|permit|ajud|signific|consolid|fortalec|destac|indic|reflet|possibilit|proporcion|facilit|promov|assegur)\w+"),
    # promoção
    ("tom promocional", 3, r"\b(?:de tirar o fôlego|no coração d[aeo]s?|aninhad[oa]s?|vibrantes?|tapeçarias?|ric[oa]s?\s+(?:história|cultura|patrimônio|tapeçaria|legado|herança|diversidade|tradição)|beleza natural|(?:ampla |vasta )?gama (?:diversificada|completa|ampla|variada) de|ampla gama de|vasta gama de)\b"),
    ("tom promocional", 3, r"\bcompromisso\s+(?:contínuo\s+|inabalável\s+)?com\s+(?:a|o)s?\s+(?:excelência|qualidade|sustentabilidade|inovação|cliente|foco|desenvolvimento|transparência|futuro)\b|\bexperiências?\s+(?:únicas?|inesquecíve\w+|imersivas?|transformador\w+)\b|\bsoluções?\s+(?:inovador\w+|complet\w+|personalizad\w+|robust\w+)\b"),
    ("tom promocional", 2, r"\b(?:renomad[oa]s?|inovador(?:a|as|es)?|disruptiv[oa]s?|inestimáve(?:l|is)|incomparáve(?:l|is)|de (?:última|próxima) geração|de alto impacto|revolucion\w+)\b"),
    ("notoriedade por insistência", 3, r"\bpresença (?:ativa|forte|digital|marcante|sólida)\b|\b(?:ampla|significativa) cobertura\b|\bcobertura (?:independente|significativa)\b|\bveículos (?:de comunicação )?(?:importantes|respeitados|renomados|de renome|independentes)\b|\bimportantes veículos\b|\bpublicações especializadas\b|\breconhecimento (?:nacional|internacional)\b"),
    # conexão vaga
    ("conexão vaga", 2, r"\bem conexão com\b|\b(?:amplamente|particularmente|frequentemente) associad[oa]s?\b|\bestev\w+ ligad[oa]s? a\w*\b|\bidentific\w+ [^.]{0,40}\bcomo associad[oa]\b"),
    # atribuição vaga (verificada também contra citação na mesma frase)
    ("atribuição vaga", 3, r"\b(?:especialistas|observadores|analistas|(?:alguns|muitos|diversos|vários) (?:autores|críticos|pesquisadores|estudiosos|especialistas))\s+(?:\w+mente\s+)?(?:afirm|apont|argument|destac|defend|concord|consider|acredit|suger|indic|ressalt|alert)\w+"),
    ("atribuição vaga", 3, r"\b(?:estudos|pesquisas|dados|relatórios|evidências)(?: (?:recentes|científic[oa]s|do setor|diversos|diversas))*\s+(?:\w+mente\s+)?(?:mostr|indic|apont|demonstr|comprov|suger|revel|evidenci|confirm)\w+"),
    ("atribuição vaga", 2, r"\b(?:segundo|de acordo com|conforme) (?:especialistas|analistas|estudos|pesquisas|relatórios)\b|\bé (?:amplamente|geralmente|comumente) (?:reconhecid|aceit|considerad)\w+|\brelatórios do setor\b"),
    # cópula inflada
    ("cópula inflada", 2, r"\bserv\w+\s+(?:\w+mente\s+)?como\b|\b(?:consolid|posicion|destac|firm|afirm)\w*-se\s+como\b|\bse\s+(?:consolid|posicion|destac|firm)\w+\s+como\b|\b(?:ergue|surge|emerge)\w*(?:-se)?\s+como\b|\bostent\w+\b|\bdet[eé]m a distinção\b"),
    ("cópula inflada", 1, r"\b(?:configura-se|configuram-se|constitui-se|constituem-se|caracteriza-se|apresenta-se)\s+como\b"),
    # desafios e futuro
    ("desafios e perspectivas", 3, r"\bapesar d(?:e|o|a|os|as|esses|essas|isso|e seu|e sua)\b[^.!?]{0,120}\b(?:enfrent\w+|desafi\w+)\b|\benfrent\w+\s+(?:\w+\s+){0,3}desafios\b|\bdesafios\s+e\s+(?:oportunidades|perspectivas|legado|caminhos|soluções)\b"),
    ("desafios e perspectivas", 2, r"\bperspectivas\s+futuras\b|\bfuturo (?:\w+ )?(?:promissor|brilhante)\b|\bcontinu\w+\s+a\s+(?:evoluir|prosperar|inspirar|florescer|desempenhar)\b"),
    # ressalvas sobre fontes e uso
    ("ressalva sobre a fonte", 3, r"\bnão (?:está|estão|é|são|foi|foram)\s+(?:amplamente|publicamente|extensamente|totalmente)\s+(?:documentad|disponíve|divulgad|transcrit)\w+|\bembora (?:os |as )?(?:detalhes|informações|dados)[^.,]{0,60}\b(?:limitad|escass)\w+|\bmant[ée]m um perfil discreto\b"),
    ("ressalva sobre a leitura", 2, r"\bdev\w+ ser (?:tratad|lid|vist|interpretad|entendid|encarad|apresentad)\w+ como [^.!?;]{2,80}\be não (?:como )?|\bnão (?:deve\w*|se deve\w*) (?:ser )?confundi\w+\b|\bnão (?:estabelece|comprova|demonstra|prova|garante|implica)\w*,? por si só\b|\bpor si só, não\b"),
    # fechamentos e frases de efeito
    ("resumo de fechamento", 2, INICIO + r"(?:em (?:resumo|suma|síntese|conclusão)|concluindo|de modo geral|de maneira geral|no geral|diante do exposto)\b"),
    ("frase de efeito", 3, r"\bfaz(?:em)? toda a diferença\b|\bsimples assim\b|\bmuda(?:r|m)? tudo\b|\bo futuro (?:já )?(?:começou|é agora|chegou)\b|\bno final do dia\b|\be é (?:justamente |exatamente )?(?:aí|isso|aqui) que\b"),
    ("pergunta de efeito", 3, INICIO + r"(?:o resultado|e o melhor|a boa notícia|o segredo|a lição|a verdade|a pergunta|e sabe o que|e o que isso|já parou para pensar)[^.!?]{0,60}\?"),
    ("frase de efeito", 2, r"\bsem\s+[\wÀ-ÿ]+(?:\s[\wÀ-ÿ]+){0,2}[.,]\s+sem\s+[\wÀ-ÿ]+|\bmenos\s+[\wÀ-ÿ ]{2,25}[,.]\s+mais\s+[\wÀ-ÿ ]{2,25}[.!]|\bo que (?:quase )?ninguém (?:te )?(?:conta|fala|diz)\b"),
    ("frase de efeito", 1, INICIO + r"(?:a verdade é que|a realidade é que|o fato é que|no fundo,|no fim das contas)"),
    ("chamada para comentar", 3, r"\be você\b[^.!?\n]{0,80}\?|\b(?:comente|conta|conte|deixe)\b[^.!?\n]{0,30}\b(?:comentários?|aqui|abaixo)\b"),
]

# Acréscimos medidos em respostas do GPT em português, fora da lista do ensaio.
# Isolados, também aparecem em texto humano, por isso o peso é baixo.
FORMULAS += [
    ("anúncio do texto", 3, r"\bn(?:este|esse|esta|essa) (?:artigo|texto|post|guia|seção|capítulo|aula),?\s+(?:nós\s+)?(?:vamos|iremos|explor|discut|abord|mergulh|desvend|veremos)\w*|\bvamos (?:explorar|mergulhar|desvendar|descobrir|entender melhor)\b"),
    ("conselho ao leitor", 1, INICIO + r"(?:lembre-se|imagine|certifique-se|pense (?:n[oa]s?|em))\b"),
    ("frase que comenta a anterior", 1, INICIO + r"(?:isso|isto|esses? \w+|essas? \w+) (?:significa|permite|ajuda|garante|reforça|contribui|evidencia|destaca|demonstra|mostra|torna|pode (?:ajudar|incluir|levar|ser))\w*\b"),
    ("auxílio vago", 1, r"\bpode(?:m|rá|rão|ria|riam)? ajudar (?:a|n[oa]s?|você|os|as)\b|\bajud(?:a|am|ando) a (?:garantir|melhorar|promover|reduzir|criar|manter|evitar|aumentar|fortalecer)\b"),
    ("garantia vaga", 1, r"\b(?:para|a fim de|visando) garantir (?:que|a|o|uma?)\b"),
    ("lista com incluindo", 1, r",\s+incluindo\b"),
    ("quantidade vaga", 1, r"\buma (?:combinação|variedade|infinidade|gama|ampla variedade|grande variedade) de\b"),
]

# Vocabulário que só interessa quando se acumula. (rótulo, peso, expressão)
VOCABULARIO = [
    ("crucial", 2, r"crucia(?:l|is)"),
    ("fundamental", 1, r"fundamenta(?:l|is)"),
    ("essencial", 1, r"essencia(?:l|is)"),
    ("vital", 1, r"vita(?:l|is)(?!\w)"),
    ("robusto", 1, r"robust[oa]s?"),
    ("abrangente", 1, r"abrangentes?"),
    ("holístico", 2, r"holístic[oa]s?"),
    ("multifacetado", 2, r"multifacetad[oa]s?"),
    ("intrincado", 2, r"intrincad[oa]s?"),
    ("significativo", 1, r"significativ(?:[oa]s?|amente)"),
    ("notável", 1, r"notáve(?:l|is)|notavelmente"),
    ("valioso", 1, r"valios[oa]s?"),
    ("duradouro", 2, r"duradour[oa]s?"),
    ("dinâmico", 1, r"dinâmic[oa]s?"),
    ("estratégico", 1, r"estratégic[oa]s?"),
    ("meticuloso", 2, r"meticulos(?:[oa]s?|amente)"),
    ("transformador", 2, r"transformador(?:a|es|as)?"),
    ("resiliência", 1, r"resiliência|resilientes?"),
    ("sinergia", 2, r"sinergias?"),
    ("jornada", 2, r"jornadas?(?! de trabalho| semana| diária| escolar)"),
    ("cenário", 1, r"cenários?"),
    ("panorama", 1, r"panoramas?"),
    ("nuance", 1, r"nuances?"),
    ("insight", 1, r"insights?|percepções valiosas"),
    ("impactar", 1, r"impact(?:a|am|ar|ou|aram|ando|ante|antes)"),
    ("potencializar", 2, r"potencializ\w+"),
    ("alavancar", 2, r"alavanc(?:a|am|ar|ou|ando|aram)"),
    ("impulsionar", 2, r"impulsion\w+"),
    ("fomentar", 2, r"foment(?!o\b|os\b)\w+"),
    ("aprimorar", 1, r"aprimor\w+"),
    ("fortalecer", 1, r"fortalec\w+"),
    ("consolidar", 1, r"consolid\w+"),
    ("promover", 1, r"promov\w+"),
    ("proporcionar", 1, r"proporcion(?!a(?:l|is)|alm)\w+"),
    ("desvendar", 2, r"desvend\w+"),
    ("mergulhar", 1, r"mergulh(?:e|ar|ou|ando|amos) (?:n[oa]s?|em)"),
    ("ressignificar", 2, r"ressignific\w+"),
    ("empoderar", 2, r"empoder\w+"),
    ("nortear", 1, r"nortei\w+|nortear\w*|norteador\w*"),
    ("permear", 1, r"permei\w+|permear\w*"),
    ("sublinhar", 2, r"sublinh(?:a|am|ou|ando|ar)"),
    ("destacar", 1, r"destac(?:a|am|ou|aram|ando|ar)(?!-se)"),
    ("enfatizar", 1, r"enfatiz\w+"),
    ("evidenciar", 1, r"evidenci(?:a|am|ou|ando|ar)"),
    ("exibir", 1, r"exib(?:e|em|iu|indo|ir)"),
    ("alinhar-se a", 1, r"alinh(?:a-se|am-se|ad[oa]s?|ando-se) (?:a|à|às|ao|aos|com)"),
    ("ecoar", 1, r"eco(?:a|am|ou|ando)"),
    ("engajamento", 1, r"engaj\w+"),
    ("excelência", 1, r"excelência"),
    ("propósito", 1, r"propósitos?"),
    ("ecossistema", 1, r"ecossistemas?"),
]

# Usos técnicos ou literais que não contam como vocabulário de IA.
TECNICO = re.compile(
    r"\b(?:diferenças?|efeitos?|interaç\w+|correlaç\w+|valores?|níve(?:l|is)|estatisticamente|não|foi|foram|houve)\s+(?:\w+\s+){0,3}significativ\w+"
    r"|\bsignificativ\w+\s+(?:a|ao nível|pelo|entre|\(?p\b|no teste)"
    r"|\b(?:estimador|teste|erros?[- ]padrão|regressão)\s+robust\w+"
    r"|\bcenários? (?:climátic|de emissão|rcp|ssp|de mudança)\w*"
    r"|\becossistemas? (?:aquátic|terrestr|floresta|natura|agrícola|marinh|costeir)\w*"
    r"|\bpotencia(?:l|is) (?:hídric|zeta|osmótic|produtiv|elétric|matricia|genétic|de inóculo|redox)\w*"
    r"|\bsinais vitais\b|\bensino fundamental\b|\baminoácidos? essencia\w+\b|\bóleos? essencia\w+\b|\bnutrientes? essencia\w+\b"
    r"|\bplanejamento estratégico\b|\bensaio panorama\b",
    re.I,
)

CONECTIVOS = re.compile(
    r"^(?:além disso|além do mais|ademais|adicionalmente|outrossim|ness[ea] (?:sentido|contexto|cenário|perspectiva)|"
    r"nest[ea] (?:sentido|contexto|cenário|perspectiva)|dessa (?:forma|maneira)|desse modo|desta (?:forma|maneira)|deste modo|"
    r"assim sendo|sendo assim|portanto|consequentemente|por conseguinte|por outro lado|por sua vez|em contrapartida|"
    r"paralelamente|diante (?:disso|desse|deste|do exposto)|com isso|em suma|em resumo|em síntese|por fim|por último|"
    r"da mesma forma|igualmente|do mesmo modo|no entanto|entretanto|contudo|todavia|vale (?:ressaltar|destacar|lembrar)|"
    r"cabe (?:ressaltar|destacar)|é importante|em conclusão|finalmente|logo|ainda assim)\b",
    re.I,
)

RE_TRIADE = re.compile(
    r"(?<![\w,])((?:[a-zà-ÿ][\wÀ-ÿ-]+\s+){0,1}[a-zà-ÿ][\wÀ-ÿ-]{2,}),\s+((?:[a-zà-ÿ][\wÀ-ÿ-]+\s+){0,1}[a-zà-ÿ][\wÀ-ÿ-]{2,})"
    r"\s+e\s+((?:[a-zà-ÿ][\wÀ-ÿ-]+\s+){0,1}[a-zà-ÿ][\wÀ-ÿ-]{2,})"
)

RE_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000026FF\U00002700-\U000027BF\U0001F1E6-\U0001F1FF\u2B50\u2B55\u231A\u231B\u23E9-\u23F3]"
)
RE_INVISIVEL = re.compile("[\u200b\u200c\u200d\u200e\u200f\u2060\ufeff\u00ad\u202a-\u202e]")
RE_CITACAO_NA_FRASE = re.compile(r"\([^()]*\b(?:1[89]|20)\d{2}[a-z]?\b[^()]*\)|\[\d+(?:\s*[-,;\u2013]\s*\d+)*\]")

_C = re.I | re.M


def _compilar(lista):
    saida = []
    for linha in lista:
        nome, peso, exp = linha if len(linha) == 3 else (linha[0], 0, linha[1])
        saida.append((nome, peso, re.compile(exp, _C)))
    return saida


RESIDUOS, LACUNAS, CONVERSA, FORMULAS = map(_compilar, (RESIDUOS, LACUNAS, CONVERSA, FORMULAS))
VOCABULARIO = [(n, p, re.compile(r"(?<![\w-])(?:" + e + r")(?![\w-])", re.I)) for n, p, e in VOCABULARIO]

# ---------------------------------------------------------------------------
# 4. Referências e citações
# ---------------------------------------------------------------------------

RE_CAB_REFS = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s*)?(?:referências?(?: bibliográficas?)?|bibliografia|literatura citada|references)\s*:?$", re.I
)
_SOB = r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'\u2019-]+(?:\s+(?:J[Rr]\.?|J[ÚúUu][NnIiOoRr]+|FILHO|Filho|NETO|Neto|SOBRINHO|Sobrinho)(?![A-Za-zÀ-ÿ]))?"
_PREP = r"(?:d[aeo]s?|del|van|von|der|la|le)\s+"
RE_PAREN = re.compile(r"\(([^()]{3,240})\)")
RE_ANO = re.compile(r"\b((?:1[89]|20)\d{2})[a-z]?\b")
RE_NARRATIVA = re.compile(
    r"((?:" + _PREP + r")?" + _SOB + r")(?:\s*(?:,|e|and|&|;)\s*(?:" + _PREP + r")?" + _SOB + r")*"
    r"(?:\s+(?:et al\.?|e colaboradores|e cols?\.))?\s*\(((?:(?:1[89]|20)\d{2}[a-z]?)(?:\s*[,;]\s*(?:1[89]|20)\d{2}[a-z]?)*)\)"
)
RE_NUMERICA = re.compile(r"\[(\d{1,3}(?:\s*[-,;\u2013]\s*\d{1,3})*)\]")
_NAO_AUTOR = {
    "a", "o", "as", "os", "em", "no", "na", "de", "do", "da", "tabela", "figura", "quadro", "fig", "tab", "anexo", "apendice",
    "janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
    "dezembro", "safra", "desde", "ate", "entre", "ano", "anos", "lei", "decreto", "resolucao", "portaria", "norma",
    "dados", "veja", "ver", "cf", "versao", "edicao", "consultado", "acesso", "segundo", "conforme", "para",
}


def separar_referencias(blocos):
    """Divide o documento em corpo e lista de referências."""
    for i, b in enumerate(blocos):
        if RE_CAB_REFS.match(b.texto.strip()):
            fim = len(blocos)
            for j in range(i + 1, len(blocos)):
                if blocos[j].tipo == "titulo" and re.match(r"(?:anexos?|apêndices?|agradecimentos)\b", blocos[j].texto, re.I):
                    fim = j
                    break
            return blocos[:i] + blocos[fim:], blocos[i + 1:fim]
    return blocos, []


def _primeiro_autor(trecho):
    trecho = re.sub(r"^(?:ver|veja|cf\.?|apud|segundo|conforme|adaptado de|e\.g\.,?|ex\.:?)\s+", "", trecho.strip(), flags=re.I)
    m = re.match(r"(?:" + _PREP + r")?([A-ZÀ-Ý][A-Za-zÀ-ÿ'\u2019-]+)", trecho)
    if not m:
        return None
    nome = sem_acento(m.group(1))
    return None if nome in _NAO_AUTOR else nome


# Uma entrada da lista começa por sobrenome ou instituição seguidos de vírgula, ponto ou parêntese.
RE_ENTRADA = re.compile(
    r"^(?:\[?\d+\]?[.)]?\s*)?((?:" + _PREP + r")?[A-ZÀ-Ý][\wÀ-ÿ'\u2019-]*(?:\s+(?:d[aeo]s?|e|para|[A-ZÀ-Ý][\wÀ-ÿ'\u2019-]*))*)\s*[,.;(]"
)


def autor_da_entrada(texto):
    """Nomes pelos quais a entrada pode ser citada, ou None se a linha não parece referência."""
    m = RE_ENTRADA.match(texto.strip())
    if not m or not RE_ANO.search(texto):
        return None
    campo = m.group(1)
    nomes = {sem_acento(w) for w in re.findall(r"[A-Za-zÀ-ÿ'\u2019-]{2,}", campo)}
    siglas = {sem_acento(x) for x in re.findall(r"\(([A-ZÀ-Ý]{2,10})\)", texto[:200])}
    return nomes | siglas, sem_acento(campo)


def citado_na_entrada(autor, entrada):
    nomes, campo = entrada
    if autor in nomes:
        return True
    # sigla de instituição: as letras aparecem em ordem no nome por extenso (IRGA, SOSBAI)
    if " " in campo and 2 < len(autor) <= 9:
        i = 0
        for c in campo:
            if i < len(autor) and c == autor[i]:
                i += 1
        iniciais = "".join(w[0] for w in campo.split() if len(w) > 2)
        return i == len(autor) and iniciais[:1] == autor[0] and iniciais[-1:] == autor[-1]
    return False


def citacoes(texto):
    """Conjunto de pares (primeiro autor, ano) citados no texto."""
    achadas = OrderedDict()
    for m in RE_PAREN.finditer(texto):
        # "(SILVA; SOUZA, 2019)" é uma obra de dois autores; "(SILVA, 2018; SOUZA, 2019)" são duas.
        ultimo, grupo, partes = None, [], []
        for parte in m.group(1).split(";"):
            partes.append(parte.strip())
            novo = _primeiro_autor(parte)
            if novo:
                grupo.append(novo)
            anos = RE_ANO.findall(parte)
            if not anos:
                continue
            autor = grupo[0] if grupo else ultimo
            if autor:
                for a in anos:
                    achadas.setdefault((autor, a), "; ".join(partes))
            ultimo, grupo, partes = autor, [], []
    for m in RE_NARRATIVA.finditer(texto):
        autor = _primeiro_autor(m.group(1))
        if autor:
            for a in RE_ANO.findall(m.group(2)):
                achadas.setdefault((autor, a), m.group(0))
    return achadas


def citacoes_soltas(texto):
    """Citação sem parênteses ("conforme HORWITZ et al., 1993"). Serve só para não acusar referência como órfã."""
    exp = (r"(" + _SOB + r")(?:\s*(?:&|;|e|and)\s*" + _SOB + r")*(?:\s+et al\.?)?\s*,?\s*((?:1[89]|20)\d{2})[a-z]?\b")
    return {(a, m.group(2)) for m in re.finditer(exp, texto) for a in [_primeiro_autor(m.group(1))] if a}


def citacoes_numericas(texto):
    nums = set()
    for m in RE_NUMERICA.finditer(texto):
        for parte in re.split(r"[,;]", m.group(1)):
            lim = [int(x) for x in re.findall(r"\d+", parte)]
            if len(lim) == 2 and lim[0] < lim[1] <= lim[0] + 60:
                nums.update(range(lim[0], lim[1] + 1))
            else:
                nums.update(lim)
    return nums


def isbn_valido(bruto):
    d = re.sub(r"[^0-9Xx]", "", bruto).upper()
    if len(d) == 10 and re.fullmatch(r"\d{9}[\dX]", d):
        return sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(d)) % 11 == 0
    if len(d) == 13 and d.isdigit():
        return sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(d)) % 10 == 0
    return False


RE_ISBN = re.compile(r"ISBN(?:-1[03])?[:\s]*((?:\d[\s\-\u2013]?){9,12}[\dXx])\b", re.I)
RE_DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>\]]+", re.I)
RE_URL = re.compile(r"https?://[^\s\"<>)\]]+", re.I)


def analisar_referencias(blocos):
    corpo, refs = separar_referencias(blocos)
    todo = "\n".join(b.bruto for b in blocos)
    r = OrderedDict()
    r["isbn_invalido"] = [m.group(1).strip() for m in RE_ISBN.finditer(todo) if not isbn_valido(m.group(1))]
    r["doi_a_conferir"] = sorted({m.group(0).rstrip(".,;)") for m in RE_DOI.finditer(todo)})
    r["enderecos_a_conferir"] = sorted({u.rstrip(".,;)") for u in RE_URL.findall(todo) if "doi.org" not in u})
    r["total_na_lista"] = len(refs)
    r["citado_sem_referencia"], r["referencia_sem_citacao"] = [], []
    if refs:
        entradas = []
        for b in refs:
            nomes = autor_da_entrada(b.texto)
            if nomes:
                entradas.append((nomes, set(RE_ANO.findall(b.texto)), b.texto))
        r["total_na_lista"] = len(entradas)
        cit = citacoes("\n".join(b.texto for b in corpo))
        if cit:
            for (autor, ano), como in cit.items():
                if not any(ano in anos and citado_na_entrada(autor, nomes) for nomes, anos, _ in entradas):
                    r["citado_sem_referencia"].append(como)
            soltas = citacoes_soltas("\n".join(b.texto for b in corpo))
            for nomes, anos, txt in entradas:
                if not any(ano in anos and citado_na_entrada(a, nomes) for a, ano in list(cit) + list(soltas)):
                    r["referencia_sem_citacao"].append(txt[:90])
        else:
            nums = citacoes_numericas("\n".join(b.texto for b in corpo))
            if nums:
                total = len(refs)
                r["citado_sem_referencia"] = [f"[{n}]" for n in sorted(nums) if n > total]
                r["referencia_sem_citacao"] = [f"[{n}]" for n in range(1, total + 1) if n not in nums]
    return r


# ---------------------------------------------------------------------------
# 5. Análise
# ---------------------------------------------------------------------------


def recorte(s, lim=90):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= lim else s[: lim - 3].rstrip() + "..."


def achar(lista, blocos, campo="texto"):
    achados = []
    for i, b in enumerate(blocos):
        alvo = getattr(b, campo)
        if not alvo:
            continue
        for nome, peso, exp in lista:
            for m in exp.finditer(alvo):
                if m.group(0).strip():
                    achados.append({"sinal": nome, "peso": peso, "onde": b.n, "trecho": recorte(m.group(0)),
                                    "_i": i, "_ini": m.start(), "_fim": m.end()})
    achados.sort(key=lambda a: (a["_i"], a["_ini"], -a["_fim"]))
    limpos = []
    for a in achados:
        ult = limpos[-1] if limpos else None
        if ult and ult["_i"] == a["_i"] and a["_ini"] < ult["_fim"]:
            if a["sinal"] == ult["sinal"] or a["_fim"] <= ult["_fim"]:
                continue
        limpos.append(a)
    return limpos


def publico(achados):
    return [{k: v for k, v in a.items() if not k.startswith("_")} for a in achados]


def titulo_em_maiusculas(t):
    t = re.sub(r"^[\d.]+\s*", "", t)
    menores = {"de", "da", "do", "das", "dos", "e", "a", "o", "as", "os", "em", "no", "na", "nos", "nas", "para", "por",
               "com", "um", "uma", "ao", "à", "aos", "às", "ou", "que", "sem", "sob", "sobre", "entre", "pelo", "pela"}
    if t.isupper():
        return False
    ps = [p for p in re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ-]*", t)]
    resto = [p for p in ps[1:] if p.lower() not in menores and len(p) > 2]
    return len(resto) >= 2 and sum(p[0].isupper() for p in resto) / len(resto) >= 0.75


def analisar(blocos, tipo):
    corpo, refs = separar_referencias(blocos)
    prosa = [b for b in corpo if b.tipo in ("paragrafo", "item")]
    pars = [b for b in corpo if b.tipo == "paragrafo"]
    texto = "\n".join(b.texto for b in corpo if b.tipo != "codigo")
    n_pal = len(palavras(texto)) or 1
    mil = 1000.0 / n_pal
    rel = OrderedDict()

    # tamanho e ritmo
    frs = [(b.n, f) for b in prosa for f in frases(b.texto)]
    tams = [len(palavras(f)) for b in pars for f in frases(b.texto)]
    tams = [t for t in tams if t >= 2]
    rel["palavras"], rel["frases"], rel["paragrafos"] = n_pal, len(frs), len(pars)

    residuos = publico(achar(RESIDUOS, blocos, "bruto"))
    for b in blocos:
        inv = RE_INVISIVEL.findall(b.bruto)
        if inv:
            residuos.append({"sinal": "caractere invisível", "onde": b.n, "trecho": f"{len(inv)} sem largura"})
    if tipo != "md":
        for b in blocos:
            for exp, nome in (
                (r"\*\*[^*\n]+\*\*", "Markdown exposto"),
                (r"^#{1,6} \S.*", "Markdown exposto"),
                (r"\[[^\]\n]+\]\(https?://[^)\s]+\)", "Markdown exposto"),
                (r"^(?:-{3,}|\*{3,}|_{3,})$", "Markdown exposto"),
                (r"^```.*", "Markdown exposto"),
            ):
                for m in re.finditer(exp, b.bruto):
                    residuos.append({"sinal": nome, "onde": b.n, "trecho": recorte(m.group(0), 50)})
    residuos.sort(key=lambda a: a["onde"])
    rel["residuos"] = residuos
    rel["lacunas"] = publico(achar(LACUNAS, blocos, "bruto"))
    rel["conversa"] = publico(achar(CONVERSA, blocos))

    # fórmulas
    sem_codigo = [b for b in corpo if b.tipo != "codigo"]
    filtradas = []
    for a in achar(FORMULAS, sem_codigo):
        if a["sinal"] == "atribuição vaga":
            # com citação na mesma frase, a atribuição não é vaga
            t = sem_codigo[a["_i"]].texto
            dona = next((f for f in frases(t) if t[a["_ini"]:a["_fim"]] in f), "")
            if RE_CITACAO_NA_FRASE.search(dona):
                continue
        filtradas.append(a)
    filtradas = publico(filtradas)
    rel["formulas"] = filtradas

    # vocabulário
    voc = Counter()
    pesos_voc = {}
    for b in corpo:
        if b.tipo == "codigo":
            continue
        alvo = TECNICO.sub(lambda m: " " * len(m.group(0)), b.texto)
        for nome, peso, exp in VOCABULARIO:
            k = len(exp.findall(alvo))
            if k:
                voc[nome] += k
                pesos_voc[nome] = peso
    rel["vocabulario"] = OrderedDict(voc.most_common())

    # forma
    forma = OrderedDict()
    bruto_corpo = "\n".join(b.bruto for b in corpo)
    falas = sum(1 for b in corpo if re.match(r"^\s*[" + TRAVESSAO + MEIA_RISCA + r"]\s*\S", b.bruto) and b.tipo != "item")
    trav = bruto_corpo.count(TRAVESSAO) - sum(1 for b in corpo if re.match(r"^\s*" + TRAVESSAO, b.bruto))
    riscas = len(re.findall(r"(?<=[^\d\s]) " + MEIA_RISCA + r" (?=[^\d\s])", bruto_corpo))
    hifens = len(re.findall(r"(?<=[A-Za-zÀ-ÿ),]) - (?=[A-Za-zÀ-ÿ(])", bruto_corpo))
    forma["travessoes"] = trav
    forma["meia_risca_como_travessao"] = riscas
    forma["hifen_como_travessao"] = hifens
    forma["falas_com_travessao"] = falas
    negr = [x for b in prosa for x in b.negritos]
    forma["trechos_em_negrito"] = len(negr)
    itens = [b for b in corpo if b.tipo == "item"]
    forma["itens_de_lista"] = len(itens)
    com_titulo = 0
    for b in itens:
        cab = re.match(r"^([^:.\n]{2,60}):\s+\S", b.texto)
        if (b.negritos and b.texto.startswith(b.negritos[0].rstrip(":"))) or (cab and len(cab.group(1).split()) <= 7):
            com_titulo += 1
    forma["itens_com_titulo_embutido"] = com_titulo
    tits = [b for b in corpo if b.tipo == "titulo"]
    forma["titulos"] = len(tits)
    forma["titulos_em_maiusculas"] = [recorte(b.texto, 60) for b in tits if titulo_em_maiusculas(b.texto)]
    vazios = [corpo[i].texto for i in range(len(corpo) - 1)
              if corpo[i].tipo == "titulo" and corpo[i + 1].tipo == "titulo" and corpo[i + 1].nivel > corpo[i].nivel > 0]
    forma["secoes_so_com_subsecoes"] = [recorte(v, 60) for v in vazios]
    forma["emojis"] = len(RE_EMOJI.findall(bruto_corpo))
    curvas = len(re.findall("[\u201c\u201d]", bruto_corpo))
    retas = bruto_corpo.count('"')
    forma["aspas_misturadas"] = curvas > 0 and retas > 0
    rel["forma"] = forma

    # ritmo
    ritmo = OrderedDict()
    if len(tams) >= 3:
        media = statistics.mean(tams)
        ritmo["media_por_frase"] = round(media, 1)
        ritmo["menor_e_maior"] = [min(tams), max(tams)]
        ritmo["variacao"] = round(statistics.pstdev(tams) / media, 2)
        ritmo["ate_6_palavras_pct"] = round(100 * sum(t <= 6 for t in tams) / len(tams))
        ritmo["de_8_a_21_palavras_pct"] = round(100 * sum(8 <= t <= 21 for t in tams) / len(tams))
        seq = maior = 1
        for x, y in zip(tams, tams[1:]):
            seq = seq + 1 if abs(x - y) <= 3 else 1
            maior = max(maior, seq)
        ritmo["frases_seguidas_do_mesmo_tamanho"] = maior
    if frs:
        ab = [bool(CONECTIVOS.match(f)) for _, f in frs]
        ritmo["frases_abertas_por_conectivo_pct"] = round(100 * sum(ab) / len(ab))
        ritmo["paragrafos_abertos_por_conectivo"] = sum(bool(CONECTIVOS.match(b.texto)) for b in pars)
    ab_par = [sem_acento(palavras(b.texto)[0]) for b in pars if palavras(b.texto)]
    rep = [w for w, x, y in zip(ab_par, ab_par[1:], ab_par[2:]) if w == x == y]
    ritmo["aberturas_repetidas"] = sorted(set(rep))
    tri = [m.group(0) for b in prosa for m in RE_TRIADE.finditer(b.texto)]
    ritmo["trincas"] = len(tri)
    ritmo["exemplos_de_trinca"] = [recorte(t, 60) for t in tri[:4]]
    sinais_pont = Counter(c for c in texto if c in ".,;:()?!" + TRAVESSAO)
    ritmo["pontuacao"] = {k: sinais_pont[k] for k in ".,;:(?!" if sinais_pont[k]}
    rel["ritmo"] = ritmo

    rel["referencias"] = analisar_referencias(blocos)

    # densidade
    pf = sum(a["peso"] for a in filtradas)
    pv = sum(min(k, 4) * pesos_voc[n] for n, k in voc.items())
    pe = 2 * trav + 2 * riscas + 2 * com_titulo + 2 * len(forma["titulos_em_maiusculas"]) + forma["emojis"]
    dens_f, dens_v, dens_e = pf * mil, pv * mil, pe * mil
    total = dens_f + 0.5 * dens_v + 0.5 * dens_e
    rel["densidade"] = OrderedDict(
        formulas=round(dens_f, 1), vocabulario=round(dens_v, 1), forma=round(dens_e, 1), total=round(total, 1)
    )
    if n_pal < 80:
        nivel = "decida pela leitura, o texto é curto demais para medir"
    elif n_pal < 200:
        # em texto curto um único sinal distorce a densidade; vale a soma dos pesos
        nivel = ("leve" if pf <= 3 else "média" if pf <= 9 else "profunda") + " (texto curto, medida pouco firme)"
    else:
        nivel = "leve" if total < 15 else "média" if total < 45 else "profunda"
    if residuos or rel["lacunas"] or rel["conversa"]:
        nivel += ", depois de tirar os restos de chatbot"
    rel["intervencao_sugerida"] = nivel
    return rel


# ---------------------------------------------------------------------------
# 6. Comparação entre original e revisado
# ---------------------------------------------------------------------------

EXTENSO = {
    "dois": 2, "duas": 2, "três": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10,
    "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17,
    "dezoito": 18, "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60,
    "setenta": 70, "oitenta": 80, "noventa": 90, "cem": 100, "mil": 1000,
}
UNIDADES = (
    r"%|por cento|kg|g|mg|ug|\u00b5g|t|ton|toneladas?|sacas?|ha|hectares?|m2|m\u00b2|km2|km\u00b2|km|m|cm|mm|nm|\u00b5m|l|ml|litros?|"
    r"\u00b0c|ppm|h|horas?|min|minutos?|dias?|meses|mês|anos?|semanas?|reais|milhões|milhão|bilhões|bilhão|mil"
)
RE_NUM = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?![\w]*\d)(?:\s*(" + UNIDADES + r")(?![A-Za-zÀ-ÿ\d]))?", re.I)
_EQ_UNID = {"por cento": "%", "tonelada": "t", "toneladas": "t", "ton": "t", "hectare": "ha", "hectares": "ha", "hora": "h",
            "horas": "h", "minuto": "min", "minutos": "min", "litro": "l", "litros": "l", "dia": "dias", "mês": "meses",
            "ano": "anos", "semana": "semanas", "saca": "sacas", "m2": "m\u00b2", "km2": "km\u00b2", "milhão": "milhões", "bilhão": "bilhões"}

RESSALVAS = re.compile(
    r"\b(?:pode(?:m|ndo|ria|riam)?|talvez|possivelmente|provavelmente|aparentemente|suger(?:e|em|iu|iram|indo)|indic(?:a|am|ou|aram)|"
    r"parece(?:m|u|ram)?|tende(?:m|u|ram)?|em geral|geralmente|estima-se|aproximadamente|cerca de|em parte|nem sempre)\b", re.I)
NEGACOES = re.compile(r"\b(?:não|nem|nenhum[a]?|nunca|jamais|sem|tampouco)\b", re.I)


def normalizar_numero(s):
    s = s.strip(".,")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", s) and s.count(",") > 1:
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".") if s.count(",") == 1 and "." not in s else s
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        v = float(s)
        return str(int(v)) if v == int(v) else repr(v)
    return s


def numeros(texto):
    d = OrderedDict()
    for m in RE_NUM.finditer(texto):
        bruto = m.group(0)
        unid = m.group(1)
        num = normalizar_numero(re.match(r"\d+(?:[.,]\d+)*", bruto).group(0))
        un = (_EQ_UNID.get(unid.lower(), unid.lower()) if unid else "")
        d.setdefault(num, {"como": bruto.strip(), "unidades": set()})["unidades"].add(un)
    return d


def nomes_proprios(blocos):
    achados = OrderedDict()
    for b in blocos:
        if b.tipo in ("titulo", "codigo"):
            continue
        for f in frases(b.texto):
            ps = list(re.finditer(r"[A-Za-zÀ-ÿ][\wÀ-ÿ'\u2019-]*", f))
            for i, m in enumerate(ps):
                w = m.group(0)
                antes = f[: m.start()].rstrip()
                if i == 0 or antes[-1:] in ":\"\u201c\u2018(\u2022" + TRAVESSAO:
                    continue
                if w[0].isupper() and len(w) > 1:
                    achados.setdefault(w, f)
    return achados


def aspas(texto):
    return [re.sub(r"\s+", " ", a or b).strip() for a, b in
            re.findall(r"\u201c([^\u201d\n]{3,400})\u201d|\"([^\"\n]{3,400})\"", texto)]


def sem_residuos(texto):
    for _, _, exp in RESIDUOS:
        texto = exp.sub(" ", texto)
    return texto


def comparar(b1, t1, b2, t2):
    x1, x2 = (sem_residuos("\n".join(b.texto for b in bs)) for bs in (b1, b2))
    r1, r2 = ("\n".join(b.bruto for b in bs) for bs in (b1, b2))
    lp1 = {sem_acento(w) for w in re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ'\u2019-]*", x1)}
    lp2 = {sem_acento(w) for w in re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ'\u2019-]*", x2)}
    ext1 = {str(v) for k, v in EXTENSO.items() if re.search(r"\b" + k + r"\b", x1, re.I)}
    ext2 = {str(v) for k, v in EXTENSO.items() if re.search(r"\b" + k + r"\b", x2, re.I)}
    n1, n2 = numeros(x1), numeros(x2)
    c1, c2 = citacoes(x1), citacoes(x2)
    p1, p2 = ({k: f for k, f in nomes_proprios(bs).items() if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", x)}
              for bs, x in ((b1, x1), (b2, x2)))
    u1 = {u.rstrip(".,;)") for u in RE_URL.findall(r1)} | {d.rstrip(".,;)") for d in RE_DOI.findall(r1)}
    u2 = {u.rstrip(".,;)") for u in RE_URL.findall(r2)} | {d.rstrip(".,;)") for d in RE_DOI.findall(r2)}

    def limpa_url(u):
        return re.sub(r"[?&](?:utm_[a-z]+|referrer)=[^&\s]+", "", u)

    u1l, u2l = {limpa_url(u) for u in u1}, {limpa_url(u) for u in u2}
    a1, a2 = aspas(x1), aspas(x2)
    junta2 = re.sub(r"\s+", " ", x2)
    junta1 = re.sub(r"\s+", " ", x1)
    rel = OrderedDict()
    rel["palavras"] = [len(palavras(x1)), len(palavras(x2))]
    rel["sumiu"] = OrderedDict(
        numeros=[v["como"] for k, v in n1.items() if k not in n2 and k not in ext2],
        citacoes=[v for k, v in c1.items() if k not in c2],
        citacoes_numericas=sorted(citacoes_numericas(x1) - citacoes_numericas(x2)),
        nomes=[k for k in p1 if sem_acento(k) not in lp2],
        trechos_entre_aspas=[a for a in a1 if len(a.split()) > 2 and a not in junta2],
        enderecos=sorted(u1l - u2l),
    )
    rel["apareceu"] = OrderedDict(
        numeros=[v["como"] for k, v in n2.items() if k not in n1 and k not in ext1],
        citacoes=[v for k, v in c2.items() if k not in c1],
        citacoes_numericas=sorted(citacoes_numericas(x2) - citacoes_numericas(x1)),
        nomes=[k for k in p2 if sem_acento(k) not in lp1],
        trechos_entre_aspas=[a for a in a2 if len(a.split()) > 2 and a not in junta1],
        enderecos=sorted(u2l - u1l),
    )
    rel["unidade_trocada"] = [
        f"{n1[k]['como']} -> {n2[k]['como']}" for k in n1
        if k in n2 and n1[k]["unidades"] - {""} and n2[k]["unidades"] - {""}
        and not (n1[k]["unidades"] & n2[k]["unidades"])
    ]
    rel["ressalvas"] = [len(RESSALVAS.findall(x1)), len(RESSALVAS.findall(x2))]
    rel["negacoes"] = [len(NEGACOES.findall(x1)), len(NEGACOES.findall(x2))]
    s1, s2 = analisar(b1, t1), analisar(b2, t2)

    def resumo(s):
        return OrderedDict(
            residuos=len(s["residuos"]) + len(s["lacunas"]) + len(s["conversa"]), formulas=len(s["formulas"]),
            vocabulario=sum(s["vocabulario"].values()),
            travessoes=s["forma"]["travessoes"] + s["forma"]["meia_risca_como_travessao"] + s["forma"]["hifen_como_travessao"],
            negritos=s["forma"]["trechos_em_negrito"], itens_com_titulo=s["forma"]["itens_com_titulo_embutido"],
            emojis=s["forma"]["emojis"], densidade=s["densidade"]["total"],
        )

    rel["sinais"] = OrderedDict(antes=resumo(s1), depois=resumo(s2))
    rel["ainda_no_revisado"] = [
        {"sinal": a["sinal"], "onde": a["onde"], "trecho": a["trecho"]}
        for a in s2["residuos"] + s2["lacunas"] + s2["conversa"] + s2["formulas"]
    ]
    rel["ritmo_depois"] = s2["ritmo"]
    return rel


# ---------------------------------------------------------------------------
# 7. Saída em texto
# ---------------------------------------------------------------------------


def agrupar(achados, trechos):
    grupos = OrderedDict()
    for a in achados:
        grupos.setdefault(a["sinal"], []).append(a)
    linhas = []
    for nome, itens in sorted(grupos.items(), key=lambda kv: -len(kv[1])):
        mostra = "; ".join(f'({a["onde"]}) "{a["trecho"]}"' for a in itens[:trechos])
        resto = f" e mais {len(itens) - trechos}" if len(itens) > trechos else ""
        linhas.append(f"  {nome} ({len(itens)}): {mostra}{resto}")
    return linhas


def qtd(n, um, varios=None):
    return f"{n} {um if n == 1 else (varios or um + 's')}"


def imprimir_analise(rel, nome, unidade, trechos):
    p = print
    p(f"VARREDURA: {nome}")
    p(f"{qtd(rel['palavras'], 'palavra')}, {qtd(rel['frases'], 'frase')}, {qtd(rel['paragrafos'], 'parágrafo')}. "
      f"O número entre parênteses é {unidade}.")
    for chave, tit in (
        ("residuos", "RESÍDUOS DE FERRAMENTA (tirar sempre)"),
        ("lacunas", "CAMPOS POR PREENCHER (perguntar ou tirar)"),
        ("conversa", "CONVERSA DE CHATBOT (tirar)"),
        ("formulas", "FÓRMULAS (reescrever a partir do que a frase informa)"),
    ):
        if rel[chave]:
            p(f"\n{tit}: {len(rel[chave])}")
            p("\n".join(agrupar(rel[chave], trechos)))
    v = rel["vocabulario"]
    if v:
        p(f"\nVOCABULÁRIO QUE SE ACUMULA: {qtd(sum(v.values()), 'ocorrência')} de {qtd(len(v), 'palavra')}")
        p("  " + ", ".join(f"{k} {n}x" if n > 1 else k for k, n in list(v.items())[:18]))
    f = rel["forma"]
    it = []
    if f["travessoes"]:
        it.append(qtd(f["travessoes"], "travessão", "travessões"))
    if f["meia_risca_como_travessao"]:
        it.append(qtd(f["meia_risca_como_travessao"], "meia-risca", "meias-riscas") + " no lugar de travessão")
    if f["hifen_como_travessao"]:
        it.append(qtd(f["hifen_como_travessao"], "hífen", "hifens") + " no lugar de travessão")
    if f["falas_com_travessao"]:
        it.append(qtd(f["falas_com_travessao"], "linha aberta", "linhas abertas") + " por travessão (fala de personagem?)")
    if f["itens_de_lista"]:
        it.append(qtd(f["itens_de_lista"], "item de lista", "itens de lista") + f", {f['itens_com_titulo_embutido']} com título embutido")
    if f["trechos_em_negrito"]:
        it.append(qtd(f["trechos_em_negrito"], "trecho", "trechos") + " em negrito")
    if f["titulos_em_maiusculas"]:
        it.append("títulos com iniciais maiúsculas: " + "; ".join(f["titulos_em_maiusculas"][:5]))
    if f["secoes_so_com_subsecoes"]:
        it.append("seções sem texto próprio: " + "; ".join(f["secoes_so_com_subsecoes"][:5]))
    if f["emojis"]:
        it.append(qtd(f["emojis"], "emoji"))
    if f["aspas_misturadas"]:
        it.append("aspas retas e curvas misturadas")
    if it:
        p("\nFORMA")
        p("\n".join("  " + x for x in it))
    r = rel["ritmo"]
    if "media_por_frase" in r or r["trincas"] >= 2:
        p("\nRITMO")
    if "media_por_frase" in r:
        p(f"  {r['media_por_frase']} palavras por frase em média (de {r['menor_e_maior'][0]} a {r['menor_e_maior'][1]}), variação {r['variacao']}; "
          f"{r['ate_6_palavras_pct']}% com até 6 palavras, {r['de_8_a_21_palavras_pct']}% entre 8 e 21")
        if r["frases_seguidas_do_mesmo_tamanho"] >= 4:
            p(f"  {r['frases_seguidas_do_mesmo_tamanho']} frases seguidas de tamanho parecido")
    if r.get("frases_abertas_por_conectivo_pct", 0) >= 15 or r.get("paragrafos_abertos_por_conectivo", 0) >= 3:
        p(f"  {r['frases_abertas_por_conectivo_pct']}% das frases abrem com conectivo; parágrafos: {r['paragrafos_abertos_por_conectivo']}")
    if r["aberturas_repetidas"]:
        p("  três parágrafos seguidos abrem com a mesma palavra: " + ", ".join(r["aberturas_repetidas"]))
    if r["trincas"] >= 2:
        p(f"  {r['trincas']} trincas: " + "; ".join(r["exemplos_de_trinca"]))
    ref = rel["referencias"]
    it = []
    if ref["isbn_invalido"]:
        it.append("ISBN com dígito verificador errado: " + "; ".join(ref["isbn_invalido"]))
    if ref["citado_sem_referencia"]:
        it.append("citado no texto e fora da lista: " + "; ".join(recorte(c, 60) for c in ref["citado_sem_referencia"][:12]))
    if ref["referencia_sem_citacao"]:
        it.append("na lista e não citado no texto: " + "; ".join(ref["referencia_sem_citacao"][:12]))
    if ref["doi_a_conferir"]:
        it.append(f"{len(ref['doi_a_conferir'])} DOI para abrir e conferir: " + "; ".join(ref["doi_a_conferir"][:12]))
    if ref["enderecos_a_conferir"]:
        it.append(qtd(len(ref["enderecos_a_conferir"]), "endereço") + " para abrir e conferir")
    if it:
        p("\nREFERÊNCIAS (conferir na fonte, não só no papel)")
        p("\n".join("  " + x for x in it))
    d = rel["densidade"]
    p(f"\nDENSIDADE por mil palavras: {d['total']} (fórmulas {d['formulas']}, vocabulário {d['vocabulario']}, forma {d['forma']})")
    p(f"INTERVENÇÃO SUGERIDA: {rel['intervencao_sugerida']}")
    p("São pistas para editar. Não provam autoria, e a leitura do texto decide.")


ROT = OrderedDict(
    numeros="números", citacoes="citações", citacoes_numericas="citações numéricas", nomes="nomes próprios",
    trechos_entre_aspas="trechos entre aspas", enderecos="endereços e DOI",
)


def imprimir_comparacao(rel, a, b):
    p = print
    w1, w2 = rel["palavras"]
    p(f"COMPARAÇÃO: {a} -> {b}")
    p(f"Tamanho: {w1} -> {w2} palavras ({round(100 * w2 / max(w1, 1))}% do original)")
    for chave, tit in (("sumiu", "SUMIU DO ORIGINAL (cortou de propósito?)"), ("apareceu", "APARECEU NO REVISADO (de onde veio?)")):
        linhas = [f"  {ROT[k]}: " + "; ".join(recorte(str(x), 80) for x in v[:15]) for k, v in rel[chave].items() if v]
        p(f"\n{tit}")
        p("\n".join(linhas) if linhas else "  nada")
    if rel["unidade_trocada"]:
        p("\nUNIDADE DIFERENTE PARA O MESMO NÚMERO: " + "; ".join(rel["unidade_trocada"]))
    r1, r2 = rel["ressalvas"]
    p(f"\nRessalvas (pode, sugere, cerca de...): {r1} -> {r2}" + ("  Confira se alguma afirmação ficou mais certa do que era." if r2 < r1 else ""))
    n1, n2 = rel["negacoes"]
    p(f"Negações: {n1} -> {n2}" + ("  Confira se nenhuma mudou o sentido." if n1 != n2 else ""))
    s1, s2 = rel["sinais"]["antes"], rel["sinais"]["depois"]
    nomes = dict(residuos="resíduos", formulas="fórmulas", vocabulario="vocabulário", travessoes="travessões", negritos="negritos",
                 itens_com_titulo="itens com título", emojis="emojis", densidade="densidade")
    p("\nSINAIS: " + "; ".join(f"{nomes[k]} {s1[k]} -> {s2[k]}" for k in s1 if s1[k] or s2[k]))
    if rel["ainda_no_revisado"]:
        p("Ainda no revisado:")
        p("\n".join(f'  ({x["onde"]}) {x["sinal"]}: "{x["trecho"]}"' for x in rel["ainda_no_revisado"][:15]))
    r = rel["ritmo_depois"]
    if "media_por_frase" in r:
        p(f"Ritmo do revisado: média {r['media_por_frase']} palavras por frase, variação {r['variacao']}, {r['ate_6_palavras_pct']}% com até 6 palavras")
        if r["ate_6_palavras_pct"] >= 35:
            p("  Muitas frases curtas: o texto pode ter ficado picotado.")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Pistas de texto de IA em português e conferência entre original e revisado.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("analisar", help="lista os sinais de um texto")
    s.add_argument("texto")
    s.add_argument("--json", action="store_true")
    s.add_argument("--trechos", type=int, default=4, help="quantos trechos mostrar por sinal (padrão 4)")
    s = sub.add_parser("comparar", help="confere o que sumiu e o que apareceu na revisão")
    s.add_argument("original")
    s.add_argument("revisado")
    s.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.cmd == "analisar":
        blocos, tipo = carregar(args.texto)
        if not blocos:
            sys.exit("Nenhum texto encontrado no arquivo.")
        rel = analisar(blocos, tipo)
        if args.json:
            print(json.dumps(rel, ensure_ascii=False, indent=1))
        else:
            onde = {"txt": "a linha", "md": "a linha", "pptx": "o slide"}.get(tipo, "a ordem do parágrafo no arquivo")
            imprimir_analise(rel, args.texto, onde, args.trechos)
    else:
        b1, t1 = carregar(args.original)
        b2, t2 = carregar(args.revisado)
        rel = comparar(b1, t1, b2, t2)
        if args.json:
            print(json.dumps(rel, ensure_ascii=False, indent=1))
        else:
            imprimir_comparacao(rel, args.original, args.revisado)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.stderr.close()
