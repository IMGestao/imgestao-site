import unittest
from hub.market.subject_geography import classify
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
