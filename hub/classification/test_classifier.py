import re
import unittest

from pilot import normalize, suggest


class ClassificationTest(unittest.TestCase):
    def setUp(self):
        self.patterns = {"TOP-013": re.compile(r"\binteligência artificial\b",re.I),
                         "TOP-017": re.compile(r"\binovação\b",re.I)}
        self.review = re.compile("editorial",re.I)

    def test_evidence_multiple_fields(self):
        status, topics = suggest(self.patterns,self.review,"Inovação","<p>inteligência artificial</p>",["Inovação"],None)
        self.assertEqual(status,"candidato")
        self.assertEqual(set(topics["TOP-017"]),{"titulo","palavra_chave"})
        self.assertEqual(topics["TOP-013"],{"resumo":["inteligência artificial"]})

    def test_documentary_and_eligibility(self):
        self.assertEqual(suggest(self.patterns,self.review,"editorial","inovação",[],1),("revisao_documental",{}))
        self.assertEqual(suggest(self.patterns,self.review,"inovação",None,[],0),("inelegivel",{}))

    def test_no_match_and_unicode(self):
        self.assertEqual(normalize("  gestão—digital "), "gestão-digital")
        self.assertEqual(suggest(self.patterns,self.review,"mar",None,[],1),("sem_correspondencia",{}))
