from unittest import TestCase
from unittest.mock import patch
from pathlib import Path

from scene_match import reference_files


def fixtures(lab,batch):
    for case in ("first","next"):
        for stage in ("source","scene","post"):
            yield lab/batch/case/stage,dict(case=case,stage=stage,scene="beach",
                                            variant="control" if case=="first" else "new")


class ReferenceChoice(TestCase):
    @patch("scene_match.stages",fixtures)
    def test_existing_benchmark_preserved(self):
        field,paths=reference_files(Path("lab"),"J2")
        self.assertEqual(field,"scene")
        self.assertEqual(paths,{"beach":Path("lab/A/first/source")})

    @patch("scene_match.stages",fixtures)
    def test_new_references(self):
        for batch in ("JM","WH","WJ","WK","WC","WD","WP","WI","WN","WG","WL","FH","FR","FW","FX",
                      "WLH","WLO","WLN","WTH","WTN","WTO","WTI","WTR","WDX","WDZ"):
            field,paths=reference_files(Path("lab"),batch)
            self.assertEqual(field,"case")
            want="source" if batch in ("JM","WH","WJ","WK","WC","WD") else "scene"
            for case in ("first","next"):
                self.assertEqual(paths[case],Path("lab")/batch/case/want)
