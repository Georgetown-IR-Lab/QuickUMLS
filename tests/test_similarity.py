import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import spacy
from nltk.corpus.reader import WordListCorpusReader

from quickumls import QuickUMLS, install
from quickumls.toolbox import get_similarity


class OverlapSimilarityTest(unittest.TestCase):
    def test_get_similarity_overlap_normalized(self):
        self.assertAlmostEqual(get_similarity("ember", "ember", 3, "overlap"), 1.0)
        self.assertAlmostEqual(get_similarity("ember", "emberx", 3, "overlap"), 1.0)
        self.assertAlmostEqual(
            get_similarity("ember stonew", "emberx", 3, "overlap"), 0.75
        )
        self.assertAlmostEqual(
            get_similarity("ember stonew", "ember stoney", 3, "overlap"), 0.9
        )

    def test_overlap_ranking_uses_normalized_coefficient(self):
        with TemporaryDirectory() as tmp, patch("nltk.data.path", [tmp]):
            root = Path(tmp)
            index = root / "index"
            index.mkdir()
            (root / "MRCONSO.RRF").write_text(
                "C_TEST_001|ENG|||||Y|||||TEST|||emberx||||\n"
                "C_TEST_002|ENG|||||Y|||||TEST|||ember stoney||||\n",
                encoding="utf-8",
            )
            (root / "MRSTY.RRF").write_text(
                "C_TEST_001|T047|||||\nC_TEST_002|T047|||||\n",
                encoding="utf-8",
            )
            (root / "english").write_text("the\n", encoding="utf-8")
            words = WordListCorpusReader(str(root), ["english"])

            with (
                patch("nltk.corpus.stopwords", words),
                patch("spacy.load", return_value=spacy.blank("en")),
            ):
                with patch.object(
                    sys, "argv", ["quickumls.install", str(root), str(index)]
                ):
                    install.main()

                score_matcher = QuickUMLS(
                    index,
                    overlapping_criteria="score",
                    similarity_name="overlap",
                    threshold=0.7,
                )
                score_matches = score_matcher.match("ember stonew")

                length_matcher = QuickUMLS(
                    index,
                    overlapping_criteria="length",
                    similarity_name="overlap",
                    threshold=0.7,
                )
                length_matches = length_matcher.match("ember stonew")

            self.assertEqual(
                [(g[0]["ngram"], g[0]["cui"]) for g in score_matches],
                [("ember", "C_TEST_001"), ("stonew", "C_TEST_002")],
            )
            self.assertAlmostEqual(score_matches[0][0]["similarity"], 1.0)
            self.assertAlmostEqual(score_matches[1][0]["similarity"], 0.75)

            self.assertEqual(len(length_matches), 1)
            self.assertEqual(length_matches[0][0]["ngram"], "ember stonew")
            self.assertEqual(length_matches[0][0]["cui"], "C_TEST_002")
            self.assertAlmostEqual(length_matches[0][0]["similarity"], 0.9)
            self.assertEqual(length_matches[0][1]["cui"], "C_TEST_001")
            self.assertAlmostEqual(length_matches[0][1]["similarity"], 0.75)
