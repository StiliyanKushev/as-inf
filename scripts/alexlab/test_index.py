"""Source identity stays stable across search and opening links."""
import unittest

from index import canonical


class SourceIdentity(unittest.TestCase):
    def test_techno_edge_referral(self):
        article = "https://techno-edge.net/article/2026/04/28/5030.html"
        self.assertEqual(canonical(article + "?pickup_list_click4=true"), article)
        self.assertEqual(canonical(article + "?page=2&pickup_list_click4=true"), article + "?page=2")
        other = "https://example.com/article/1?pickup_list_click4=true"
        self.assertEqual(canonical(other), other)

    def test_distinct_workflows_and_models(self):
        page = "https://civitai.com/models/3?modelVersionId="
        self.assertNotEqual(canonical(page + "5"), canonical(page + "6"))
        self.assertNotEqual(canonical("https://github.com/x/y/blob/main/read.md"),
                            canonical("https://github.com/x/y/blob/main/Read.md"))
        path="/edge/mediapipe/solutions/vision/image_segmenter"
        self.assertEqual(canonical("https://developers.google.com"+path),
                         canonical("https://ai.google.dev"+path))
        self.assertNotEqual(canonical("https://developers.google.com/other"),
                            canonical("https://ai.google.dev/other"))
