import unittest
from hub.market.multilingual_recalibration import evidence, origin, CASE
 
class RecalibrationTests(unittest.TestCase):
    def test_reference(self):
        new,ai,global_scope,_=evidence('综述丨"AI科学家"加速进化 安全防线再升级——10月全球人工智能发展盘点-新华网',"XX",[],"insufficient",[])
        self.assertEqual(new,("XX",[],"global",[]))
        self.assertTrue(ai and global_scope)
        self.assertEqual(origin(CASE,["xinhua"]),"CN")
    def test_china_peru(self):
        result,*_=evidence("中国—秘鲁自贸协定升级议定书正式生效-新华网","XX",[],"insufficient",[])
        self.assertEqual(result,("AS",["CN"],"multilingual_primary",["PE"]))
    def test_japanese_korean(self):
        for title in ("日本の経済成長","한국 경제 성장"):
            result,*_=evidence(title,"XX",[],"insufficient",[])
            self.assertEqual(result[0],"AS")
    def test_ambiguous_and_source(self):
        self.assertEqual(evidence("美伊出现谈判新信号 伊军方警告美以-新华网","XX",[],"insufficient",[])[0][0],"XX")
        self.assertEqual(evidence("全球人工智能发展盘点-新华网","XX",[],"insufficient",[])[0][2],"global")
        self.assertEqual(evidence("科技创新-新华网","XX",[],"insufficient",[])[0][2],"insufficient")
        self.assertIsNone(origin("https://news.cn.example.com/a",["xinhua"]))
        self.assertIsNone(origin("https://publisher.example/a",["xinhua"]))
        self.assertEqual(evidence("The United States and China trade deal","NA",["US"],"primary_subject",["CN"])[0],("NA",["US"],"primary_subject",["CN"]))
    def test_no_false_india(self):
        result,*_=evidence("印度尼西亚经济发展","XX",[],"insufficient",[])
        self.assertEqual(result[1],["ID"])
    def test_ai_not_acronym(self):
        self.assertFalse(evidence("airline flight","XX",[],"insufficient",[])[1])
        self.assertTrue(evidence("Kecerdasan buatan berkembang","XX",[],"insufficient",[])[1])
 
if __name__=="__main__":
    unittest.main()
