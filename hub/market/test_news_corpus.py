from dataclasses import replace
from datetime import date, datetime, timezone
import unittest

from hub.market.news_corpus import (
    CorpusBlocked, JournalismSource, NewsMetadata, VerifiedCanonical,
    VerifiedEquivalence, VerifiedSourceMonth, build_corpus, canonical_url, classify_topic,
)

MONTH = "2026-11"
CATALOG = {
    "a": JournalismSource(frozenset({"one.example", "www.one.example"})),
    "b": JournalismSource(frozenset({"two.example"})),
}
COVERAGE = tuple(VerifiedSourceMonth(source, MONTH, "synthetic:coverage", "synthetic:rights") for source in CATALOG)


def article(source="a", url="https://one.example/story", **fields):
    defaults = {
        "published_on": date(2026, 11, 15),
        "publication_basis": "publisher_metadata",
        "publication_evidence": "synthetic:published",
        "provenance": "synthetic:origin",
        "content_kind": "editorial",
        "language": "pt",
        "title": "Empresa lança novo modelo de inteligência artificial",
    }
    return NewsMetadata(source, url, **{**defaults, **fields})


class CanonicalURLTests(unittest.TestCase):
    def test_removes_marketing_tags_and_document_anchors_only(self):
        self.assertEqual(
            canonical_url("HTTPS://ONE.EXAMPLE:443/Story?lang=pt&%75tm_source=abc&view=&gclid=x&lang=en#discussion"),
            "https://one.example/Story?lang=pt&view=&lang=en",
        )

    def test_preserves_potentially_meaningful_parameters_path_and_routes(self):
        pairs = (
            ("?id=1", "?id=2"), ("?id=1&x=2", "?x=2&id=1"),
            ("?utm_custom=one", "?utm_custom=two"), ("?ref=a", "?ref=b"),
            ("?key=a%2Fb", "?key=a/b"), ("?utm_source=a;id=1", "?utm_source=a;id=2"),
            ("/Story", "/story"), ("/story", "/story/"), ("#/story/1", "#/story/2"),
        )
        for left, right in pairs:
            with self.subTest(left=left, right=right):
                self.assertNotEqual(canonical_url(f"https://one.example{left}"), canonical_url(f"https://one.example{right}"))
        self.assertNotEqual(canonical_url("https://one.example/story"), canonical_url("http://one.example/story"))

    def test_rejects_credentials_nonweb_and_malformed_addresses(self):
        for url in (
            "javascript:alert(1)", "//one.example/story", "https://user@one.example/story",
            "https://one.example\\@two.example/story", "https://one.example:xyz/story",
            "https://one.example/story?q=%ZZ", " https://one.example/story",
            "https://127.0.0.1/story", "https://one.example/a\nb",
        ):
            with self.subTest(url=url), self.assertRaisesRegex(CorpusBlocked, "invalid_url"):
                canonical_url(url)


class CorpusTests(unittest.TestCase):
    def test_url_variants_and_exact_syndication_preserve_separate_outlets(self):
        one = article(url="https://one.example/story?id=1&utm_medium=email", provenance="synthetic:a")
        again = article(url="https://one.example/story?id=1#comments", provenance="synthetic:b")
        two = article("b", "https://two.example/reprint", provenance="synthetic:c")
        link = VerifiedEquivalence("https://one.example/story?id=1", two.url, "verified_syndication", "synthetic:wire")
        original = build_corpus(MONTH, CATALOG, COVERAGE, [one, again, two, one], [link])
        reversed_input = build_corpus(MONTH, CATALOG, reversed(COVERAGE), [two, again, one], [link])
        self.assertEqual(original, reversed_input)
        self.assertEqual(len(original), 1)
        self.assertEqual(original[0].sources, ("a", "b"))
        self.assertEqual(len(original[0].observations), 3)
        self.assertEqual(original[0].equivalences[0], link)
        self.assertEqual(original[0].classification.primary, "inteligencia_artificial")

    def test_reportages_same_event_or_title_remain_distinct(self):
        first = article(url="https://one.example/story")
        second = article("b", "https://two.example/story")
        corpus = build_corpus(MONTH, CATALOG, COVERAGE, [first, second])
        self.assertEqual(len(corpus), 2)
        self.assertNotEqual(corpus[0].id, corpus[1].id)

    def test_verified_publisher_canonical_connects_alias_without_losing_source(self):
        first = article(url="https://one.example/amp", supplied_canonical=VerifiedCanonical(
            "https://www.one.example/article", "synthetic:publisher-canonical",
        ))
        repeated = replace(first, supplied_canonical=None, provenance="synthetic:earlier")
        second = article(url="https://www.one.example/article")
        record, = build_corpus(MONTH, CATALOG, COVERAGE, [first, second, repeated])
        self.assertEqual(record.canonical_url, "https://www.one.example/article")
        self.assertEqual(len(record.observations), 3)
        self.assertIn(first, [row.metadata for row in record.observations])

    def test_refuses_conflicting_canonical_claims(self):
        one = article(supplied_canonical=VerifiedCanonical("https://one.example/a", "synthetic:claim-a"))
        two = article(supplied_canonical=VerifiedCanonical("https://one.example/b", "synthetic:claim-b"))
        with self.assertRaisesRegex(CorpusBlocked, "conflicting_canonical_claims"):
            build_corpus(MONTH, CATALOG, COVERAGE, [one, two])

    def test_transitive_verified_equivalence_is_deterministic(self):
        one = article(url="https://one.example/story")
        two = article("b", "https://two.example/reprint")
        three = article(url="https://one.example/edition")
        links = [
            VerifiedEquivalence(one.url, two.url, "exact_content", "synthetic:sha256"),
            VerifiedEquivalence(two.url, three.url, "verified_syndication", "synthetic:wire"),
        ]
        result = build_corpus(MONTH, CATALOG, COVERAGE, [one, two, three], links)
        self.assertEqual(result, build_corpus(MONTH, CATALOG, COVERAGE, [three, two, one], links[::-1]))
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0].equivalences), 2)

    def test_unsupported_equivalence_is_blocked(self):
        one = article(url="https://one.example/story")
        two = article("b", "https://two.example/story")
        for kind, evidence in (("same_event", "synthetic:similarity"), ("exact_content", "")):
            with self.subTest(kind=kind, evidence=evidence), self.assertRaisesRegex(CorpusBlocked, "unverified_equivalence"):
                build_corpus(MONTH, CATALOG, COVERAGE, [one, two], [VerifiedEquivalence(one.url, two.url, kind, evidence)])

    def test_missing_or_unlicensed_source_month_is_not_zero(self):
        with self.assertRaisesRegex(CorpusBlocked, "missing_verified_source_month"):
            build_corpus(MONTH, CATALOG, COVERAGE[:1], [])
        with self.assertRaisesRegex(CorpusBlocked, "unverified_source_month"):
            build_corpus(MONTH, CATALOG, [COVERAGE[0], replace(COVERAGE[1], metadata_rights_evidence="")], [])
        self.assertEqual(build_corpus(MONTH, CATALOG, COVERAGE, []), ())

    def test_verified_publication_date_controls_month_without_detection_fallback(self):
        detection = datetime(2026, 11, 10, tzinfo=timezone.utc)
        detection_only = article(
            published_on=date(2026, 11, 10), publication_basis="gdelt_gkg_detected_at", detected_at=detection,
        )
        with self.assertRaisesRegex(CorpusBlocked, "unverified_publication_date"):
            build_corpus(MONTH, CATALOG, COVERAGE, [detection_only])
        with self.assertRaisesRegex(CorpusBlocked, "unverified_publication_date"):
            build_corpus(MONTH, CATALOG, COVERAGE, [article(published_on=None, detected_at=detection)])
        old = article(published_on=date(2026, 10, 31), detected_at=detection)
        self.assertEqual(build_corpus(MONTH, CATALOG, COVERAGE, [old]), ())

    def test_excludes_sponsored_and_non_editorial_and_blocks_unknown_status(self):
        sponsored = article(content_kind="sponsored")
        context = article(content_kind="non_journalism")
        self.assertEqual(build_corpus(MONTH, CATALOG, COVERAGE, [sponsored, context]), ())
        with self.assertRaisesRegex(CorpusBlocked, "unverified_editorial_provenance"):
            build_corpus(MONTH, CATALOG, COVERAGE, [article(content_kind="unknown")])
        with self.assertRaisesRegex(CorpusBlocked, "unknown_journalism_source"):
            build_corpus(MONTH, CATALOG, COVERAGE, [article(source="consultancy")])

    def test_blocks_host_lookalikes_and_unverified_cross_domain_canonical(self):
        with self.assertRaisesRegex(CorpusBlocked, "unverified_publisher_host"):
            build_corpus(MONTH, CATALOG, COVERAGE, [article(url="https://fake-one.example/story")])
        cross_domain = article(supplied_canonical=VerifiedCanonical("https://two.example/x", "synthetic:claimed"))
        with self.assertRaisesRegex(CorpusBlocked, "unverified_publisher_host"):
            build_corpus(MONTH, CATALOG, COVERAGE, [cross_domain])


class TopicTests(unittest.TestCase):
    def test_hand_labeled_synthetic_titles_across_languages(self):
        # Titles below were authored for tests, guided by the expected editorial topic.
        sample = (
            ("pt", "Cooperativa inicia aprendizado de máquina para revisar imagens", "inteligencia_artificial"),
            ("en", "Hospital updates its cybersecurity strategy after ransomware disruption", "ciberseguranca"),
            ("es", "Puertos estudian la automatización industrial para reducir los tiempos", "automacao_robotica"),
            ("fr", "Une coopérative explore l’intelligence artificielle pour le tri des déchets", "inteligencia_artificial"),
            ("de", "Kommunen beraten einen Plan für Cybersicherheit", "ciberseguranca"),
            ("ja", "新工場で産業用ロボットが組み立てを開始", "automacao_robotica"),
            ("zh", "城市讨论人工智能监管框架", "inteligencia_artificial"),
            ("en", "Regional AIrline expands its spring schedule in IA", None),
            ("pt", "Comissão publica resultado da conferência regional", None),
        )
        for language, title, expected in sample:
            with self.subTest(language=language, title=title):
                result = classify_topic([article(language=language, title=title)])
                self.assertEqual(result.primary, expected)

    def test_primary_secondary_and_abstention(self):
        mixed = article(title="Inteligência artificial aplicada à cibersegurança", editorial_tags=("IA generativa",))
        result = classify_topic([mixed])
        self.assertEqual((result.primary, result.secondary, result.confidence),
                         ("inteligencia_artificial", ("ciberseguranca",), "high"))
        replay = replace(mixed, editorial_tags=())
        result = classify_topic([replay, replay])
        self.assertIsNone(result.primary)
        self.assertEqual(result.status, "needs_review")
        self.assertEqual(set(result.secondary), {"inteligencia_artificial", "ciberseguranca"})
        self.assertEqual(classify_topic([article(title=None, editorial_tags=("ransomware",))]).status, "needs_review")


if __name__ == "__main__":
    unittest.main()
