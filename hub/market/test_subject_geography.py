import unittest
from hub.market.subject_geography import classify, classify_primary
from hub.market.market_subject_geography import REVIEWED

class SubjectGeographyTests(unittest.TestCase):
    def test_article(self):
        review=next(iter(REVIEWED.values()))
        self.assertEqual(classify(review["title"],"A civil lawsuit in Nashville court",reviewed=review["country"]),("NA",["US"],"reviewed"))
        self.assertEqual(classify(review["title"],"A civil lawsuit in Nashville court"),("NA",["US"],"context"))
        self.assertEqual(classify(review["title"],"A civil lawsuit with no location given"),("XX",[],"insufficient"))
    def test_cross_region(self):
        self.assertEqual(classify("US media reports on elections in South Africa","Voting begins in Johannesburg"),("AF",["ZA"],"context"))
        self.assertEqual(classify("France and Brazil sign trade accord",""),("XX",[],"ambiguous"))
        self.assertEqual(classify("Brazil and Argentina sign trade accord",""),("SA",["AR","BR"],"context"))
    def test_primary_country(self):
        self.assertEqual(classify_primary("India's top gas importer sets eyes on US LNG under long-term deal with Qatar",""),("AS",["IN"],"primary_subject",["QA","US"]))
        self.assertEqual(classify_primary("Indian gas importer buys LNG from Qatar and US",""),("AS",["IN"],"primary_subject",["QA","US"]))
        self.assertEqual(classify_primary("Australia to join Indonesia’s wildfire waterbombing operations",""),("AS",["ID"],"event_location",["AU"]))
        self.assertEqual(classify_primary("European, US, Ukrainian negotiators to meet Wednesday in Brussels",""),("EU",["BE"],"event_location",["UA","US"]))
        self.assertEqual(classify_primary("France and Brazil sign trade accord",""),("EU",["FR"],"primary_subject",["BR"]))
        self.assertEqual(classify_primary("Groenlândia ratifica acordo de segurança com EUA e Dinamarca",""),("NA",["GL"],"primary_subject",["DK","US"]))
        self.assertEqual(classify_primary("Flávio Bolsonaro reaparece en la reunión de la CPAC en Florida tras perder las elecciones en Brasil",""),("NA",["US"],"event_location",["BR"]))
        self.assertEqual(classify_primary("US media reports on elections in South Africa","Voting begins in Johannesburg"),("AF",["ZA"],"context",[]))
        self.assertEqual(classify_primary("France and Brazil sign trade accord","",structured=["FR","BR"]),("XX",[],"ambiguous",["BR","FR"]))
        self.assertEqual(classify_primary("A civil lawsuit with no location",""),("XX",[],"insufficient",[]))
        self.assertEqual(classify_primary("Brazil and Argentina sign trade accord",""),("SA",["AR","BR"],"context",[]))
    def test_multilingual(self):
        self.assertEqual(classify("Sismo en México",""),("NA",["MX"],"context"))
        self.assertEqual(classify("Regierung in Deutschland kündigt Reform an",""),("EU",["DE"],"context"))
        self.assertEqual(classify("Élection au Sénégal",""),("AF",["SN"],"context"))
        self.assertEqual(classify("Enchentes no Rio de Janeiro",""),("SA",["BR"],"context"))
    def test_no_false_region(self):
        self.assertEqual(classify("Arsenal gana en Liverpool tras 14 años de espera",""),("EU",["GB"],"context"))
        self.assertEqual(classify("Négociations commerciales : réunion préparatoire à Bercy",""),("XX",[],"insufficient"))
        self.assertEqual(classify("Aplazado el Granada-CD Tenerife",""),("EU",["ES"],"context"))
        self.assertEqual(classify("El último bailecito - NotiCel - La verdad como es - Noticias de Puerto Rico",""),("XX",[],"insufficient"))
        self.assertEqual(classify("Aksi Demo Gen Z di Jerman Berujung Rusuh",""),("EU",["DE"],"context"))
        self.assertEqual(classify("Michael Jordan signs new deal",""),("XX",[],"insufficient"))
        self.assertEqual(classify("Holiday turkey recipe",""),("XX",[],"insufficient"))
        self.assertEqual(classify("Agency publishes report",""),("XX",[],"insufficient"))
        self.assertEqual(classify("US and Japan agree","",structured=["JP"]),("AS",["JP"],"structured"))

if __name__=="__main__":unittest.main()
