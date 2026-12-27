"""Testes do verificador. Rodar na raiz do repositório: python -m unittest discover -s tests -v"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "escrita-humana" / "scripts" / "varredura.py"
EXEMPLOS = RAIZ / "exemplos"

spec = importlib.util.spec_from_file_location("varredura", SCRIPT)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


def analisar(texto, tipo="txt"):
    return v.analisar(v.ler_texto_puro(texto), tipo)


def comparar(antes, depois):
    return v.comparar(v.ler_texto_puro(antes), "txt", v.ler_texto_puro(depois), "txt")


def sinais(texto):
    return [a["sinal"] for a in analisar(texto)["formulas"]]


def residuos(texto):
    return [a["sinal"] for a in analisar(texto)["residuos"]]


class Formulas(unittest.TestCase):
    def test_reconhece_cada_formula(self):
        casos = {
            "importância inflada": "A irrigação desempenha um papel fundamental na região.",
            "gerúndio de arremate": "O consumo caiu 18%, contribuindo para a sustentabilidade.",
            "paralelismo negativo": "A planilha não é apenas um controle, mas também uma decisão.",
            "aviso didático": "É importante ressaltar que choveu pouco.",
            "resumo de fechamento": "Em resumo, a safra foi boa.",
            "desafios e perspectivas": "Apesar do crescimento, o setor enfrenta desafios.",
            'cauda com "o que"': "A nota subiu, o que reforça o potencial da fazenda.",
        }
        for nome, frase in casos.items():
            with self.subTest(sinal=nome):
                self.assertIn(nome, sinais(frase))

    def test_texto_direto_nao_tem_formula(self):
        self.assertEqual(sinais("Colhemos tarde o talhão do fundo. A chuva pegou a soja seca e 8% dos grãos brotaram."), [])

    def test_atribuicao_com_citacao_nao_e_vaga(self):
        self.assertIn("atribuição vaga", sinais("Estudos mostram que a dose reduz a doença."))
        self.assertNotIn("atribuição vaga", sinais("Estudos mostram que a dose reduz a doença (SILVA, 2020)."))

    def test_gerundio_de_modo_e_portugues_normal(self):
        self.assertEqual(sinais("Ele aplicou o produto, caminhando contra o vento."), [])


class Vocabulario(unittest.TestCase):
    def test_uso_tecnico_nao_conta(self):
        r = analisar("Houve diferença significativa entre os tratamentos. O ecossistema aquático foi avaliado.")
        self.assertEqual(dict(r["vocabulario"]), {})

    def test_uso_solto_conta(self):
        self.assertIn("significativo", analisar("O projeto teve um avanço significativo.")["vocabulario"])


class Residuos(unittest.TestCase):
    def test_codigos_de_chatbot(self):
        for texto in (
            "A dose subiu :contentReference[oaicite:3]{index=3}.",
            "A dose subiu citeturn0search2.",
            "A dose subiu [cite: 4, 5].",
            "A dose subiu\u301012\u2020L10-L20\u3011.",
            "Veja https://exemplo.com/a?utm_source=chatgpt.com",
            "A norma existe Wikipedia+1.",
        ):
            with self.subTest(texto=texto):
                self.assertTrue(residuos(texto))

    def test_ion_nao_e_residuo(self):
        self.assertEqual(residuos("O teor de Ca+2, Mg+2 e Al+3 foi medido."), [])

    def test_markdown_so_e_residuo_fora_de_md(self):
        self.assertTrue(analisar("Este é um **ponto** do texto.", "txt")["residuos"])
        self.assertFalse(analisar("Este é um **ponto** do texto.", "md")["residuos"])

    def test_campo_vazio_e_conversa_depois_das_referencias(self):
        r = analisar("A fazenda [inserir nome] tem 12 ha.\n\nReferências\n\nSILVA, A. Solos. 2020.\n\nEspero que isso ajude!")
        self.assertEqual(len(r["lacunas"]), 1)
        self.assertEqual(len(r["conversa"]), 1)


class Citacoes(unittest.TestCase):
    def test_dois_autores_ou_duas_obras(self):
        self.assertEqual(set(v.citacoes("(SILVA; SOUZA, 2019)")), {("silva", "2019")})
        self.assertEqual(set(v.citacoes("(SILVA, 2018; SOUZA, 2019)")), {("silva", "2018"), ("souza", "2019")})

    def test_citacao_na_frase(self):
        self.assertIn(("pereira", "2021"), v.citacoes("Segundo Pereira et al. (2021), a incidência caiu."))
        self.assertIn(("tavares", "2004"), v.citacoes("como mostrou TAVARES JÚNIOR (2004)"))

    def test_parenteses_que_nao_sao_citacao(self):
        self.assertEqual(dict(v.citacoes("A coleta (Tabela 2, 2023) ocorreu na safra (safra 2022/2023).")), {})

    def cruzar(self, corpo, *lista):
        return analisar(corpo + "\n\nREFERÊNCIAS\n\n" + "\n\n".join(lista))["referencias"]

    def test_lista_que_bate(self):
        r = self.cruzar("O vigor caiu (SILVA; SOUZA, 2019).", "SILVA, M.; SOUZA, R. Vigor. Revista, v. 1, 2019.")
        self.assertEqual((r["citado_sem_referencia"], r["referencia_sem_citacao"]), ([], []))

    def test_ano_trocado(self):
        r = self.cruzar("O ciclo muda (MILLS, 1988).", "MILLS, E. L. Trophic dynamics. New York: Springer, 1998.")
        self.assertEqual(len(r["citado_sem_referencia"]), 1)
        self.assertEqual(len(r["referencia_sem_citacao"]), 1)

    def test_sigla_de_instituicao(self):
        r = self.cruzar("A semeadura segue a norma (IRGA, 1996).", "INSTITUTO RIO GRANDENSE DE ARROZ. Arroz irrigado. Porto Alegre, 1996.")
        self.assertEqual((r["citado_sem_referencia"], r["referencia_sem_citacao"]), ([], []))

    def test_isbn(self):
        self.assertTrue(v.isbn_valido("978-85-7035-871-4"))
        self.assertFalse(v.isbn_valido("978-85-7035-871-3"))
        self.assertTrue(v.isbn_valido("0-306-40615-2"))


class Frases(unittest.TestCase):
    def test_abreviacao_nao_quebra_frase(self):
        self.assertEqual(len(v.frases("Segundo o Prof. Silva et al. Mostraram, a dose foi de 3.000 kg. Depois choveu.")), 2)


class Comparacao(unittest.TestCase):
    def test_numero_em_outro_formato_e_o_mesmo(self):
        r = comparar("Custou R$ 1.250,00 em 12 parcelas.", "Custou R$ 1250 em doze parcelas.")
        self.assertEqual(r["sumiu"]["numeros"], [])
        self.assertEqual(r["apareceu"]["numeros"], [])

    def test_unidade_trocada(self):
        self.assertEqual(len(comparar("A área era de 25 m².", "A área era de 25 ha.")["unidade_trocada"]), 1)
        self.assertEqual(comparar("Eram 25 hectares.", "Eram 25 ha.")["unidade_trocada"], [])

    def test_pega_os_erros_plantados_no_exemplo(self):
        a, b = (v.carregar(str(EXEMPLOS / n)) for n in ("original.txt", "revisao-com-erros.txt"))
        r = v.comparar(a[0], a[1], b[0], b[1])
        self.assertIn("2022", r["sumiu"]["numeros"])
        self.assertIn("30%", r["apareceu"]["numeros"])
        self.assertIn("COSTA, 2019", r["apareceu"]["citacoes"])
        self.assertIn("Uberaba", r["apareceu"]["nomes"])
        self.assertEqual(len(r["apareceu"]["trechos_entre_aspas"]), 1)
        self.assertEqual(len(r["unidade_trocada"]), 1)
        self.assertLess(r["ressalvas"][1], r["ressalvas"][0])
        self.assertLess(r["negacoes"][1], r["negacoes"][0])

    def test_texto_igual_nao_acusa_nada(self):
        t = (EXEMPLOS / "original.txt").read_text(encoding="utf-8")
        r = comparar(t, t)
        self.assertFalse(any(r["sumiu"].values()) or any(r["apareceu"].values()))


class Arquivos(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def criar(self, nome, partes):
        caminho = os.path.join(self.dir.name, nome)
        with zipfile.ZipFile(caminho, "w") as z:
            for parte, xml in partes.items():
                z.writestr(parte, xml)
        return caminho

    def test_docx(self):
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        p = "<w:p>{}<w:r><w:t>{}</w:t></w:r></w:p>"
        corpo = p.format('<w:pPr><w:pStyle w:val="T1"/></w:pPr>', "Impacto da Gestão no Campo") + p.format("", "O leite tem papel fundamental.")
        tabela = "<w:tbl><w:tr><w:tc>" + p.format("", "450 L") + "</w:tc></w:tr></w:tbl>"
        blocos, tipo = v.carregar(self.criar("a.docx", {
            "word/document.xml": f"<w:document {ns}><w:body>{corpo}{tabela}</w:body></w:document>",
            "word/styles.xml": f'<w:styles {ns}><w:style w:styleId="T1"><w:name w:val="heading 1"/></w:style></w:styles>',
        }))
        self.assertEqual([b.tipo for b in blocos], ["titulo", "paragrafo", "tabela"])
        r = v.analisar(blocos, tipo)
        self.assertEqual(len(r["forma"]["titulos_em_maiusculas"]), 1)
        self.assertEqual(r["formulas"][0]["sinal"], "importância inflada")

    def test_pptx_informa_o_slide_na_ordem_certa(self):
        ns = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
              'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
        slide = "<p:sld " + ns + "><p:sp><p:txBody><a:p><a:r><a:t>{}</a:t></a:r></a:p></p:txBody></p:sp></p:sld>"
        partes = {f"ppt/slides/slide{n}.xml": slide.format(f"Texto {n}") for n in (10, 2, 1)}
        blocos, _ = v.carregar(self.criar("a.pptx", partes))
        self.assertEqual([(b.n, b.texto) for b in blocos], [(1, "Texto 1"), (2, "Texto 2"), (3, "Texto 10")])

    def test_codificacao_antiga(self):
        caminho = os.path.join(self.dir.name, "a.txt")
        Path(caminho).write_bytes("Área e produção.".encode("cp1252"))
        self.assertEqual(v.carregar(caminho)[0][0].texto, "Área e produção.")

    def test_arquivo_ruim_termina_com_aviso(self):
        falso = os.path.join(self.dir.name, "a.docx")
        Path(falso).write_text("isto não é um zip", encoding="utf-8")
        for caminho in (falso, os.path.join(self.dir.name, "nao-existe.txt")):
            with self.subTest(caminho=caminho), self.assertRaises(SystemExit):
                v.carregar(caminho)


class LinhaDeComando(unittest.TestCase):
    def rodar(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_saida_json(self):
        r = self.rodar("analisar", str(EXEMPLOS / "original.txt"), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(json.loads(r.stdout.decode("utf-8"))["formulas"]), 3)

    def test_saida_em_texto(self):
        r = self.rodar("comparar", str(EXEMPLOS / "original.txt"), str(EXEMPLOS / "revisao-com-erros.txt"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("APARECEU NO REVISADO", r.stdout.decode("utf-8"))


class Pacote(unittest.TestCase):
    def test_zip_igual_a_pasta(self):
        """O zip que as pessoas baixam precisa trazer a versão atual da skill."""
        pasta = RAIZ / "escrita-humana"
        esperado = {p.relative_to(RAIZ).as_posix(): p.read_bytes() for p in pasta.rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts}
        with zipfile.ZipFile(RAIZ / "escrita-humana.zip") as z:
            contido = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
        self.assertEqual(sorted(contido), sorted(esperado))
        for nome in esperado:
            self.assertTrue(contido[nome] == esperado[nome], f"{nome} mudou: gere o zip de novo")

    def test_nome_da_skill_igual_ao_da_pasta(self):
        self.assertIn("\nname: escrita-humana\n", (RAIZ / "escrita-humana" / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
