"""Legend: term crosswalk (v1), landscape-aware resolution (v2) and hierarchy-aware resolution (v3)."""
import csv, unittest
import _paths  # noqa: F401
from _paths import ROOT
from legend import GROUPS, classify, resolve, resolve_records


class TestClassify(unittest.TestCase):
    def test_exact_overrides_beat_keyword_rules(self):
        # "flats" would otherwise match nothing genetic; "kettles" contains no outwash keyword
        self.assertEqual(classify("flats"), "PLAIN")
        self.assertEqual(classify("kettles"), "GL_FLU")
        self.assertEqual(classify("fan terraces"), "PIED")          # not FLU_TR, despite "terrace"
        self.assertEqual(classify("strath terraces"), "FLU_TR")

    def test_keyword_rules_first_match_wins(self):
        self.assertEqual(classify("ground moraines"), "GL_TILL")
        self.assertEqual(classify("outwash plains"), "GL_FLU")      # outwash rule precedes the till/glacial rule
        self.assertEqual(classify("alluvial fans"), "PIED")
        self.assertEqual(classify("stream terraces"), "FLU_TR")
        self.assertEqual(classify("flood plains"), "FLU_FP")
        self.assertEqual(classify("sinkholes"), "KARST")
        self.assertEqual(classify("Dunes"), "EOL")                  # case-insensitive

    def test_marsh_and_swale_disambiguation(self):
        self.assertEqual(classify("salt marshes"), "COAST")         # exact override
        self.assertEqual(classify("tidal marshes"), "COAST")        # coastal keyword
        self.assertEqual(classify("marshes"), "WET")                # freshwater
        self.assertEqual(classify("swales"), "WET")

    def test_unknown_terms_go_to_other(self):
        self.assertEqual(classify("zzz not a landform"), "OTHER")

    def test_every_rule_target_is_a_documented_group(self):
        for term in ["flats", "hills", "mountains", "lava flows", "landslides", "mine spoil"]:
            self.assertIn(classify(term), set(GROUPS) | {"OTHER"})


class TestCrosswalkFile(unittest.TestCase):
    def test_released_crosswalk_matches_the_code(self):
        rows = list(csv.DictReader(open(ROOT / "data" / "legend" / "landform_crosswalk.csv")))
        self.assertEqual(len(rows), 394)
        for r in rows:
            self.assertEqual(classify(r["landform_term"]), r["group"], r["landform_term"])


class TestResolveV2(unittest.TestCase):
    def test_generic_landform_inherits_genetic_landscape(self):
        self.assertEqual(resolve("flats", "till plains"), ("GL_TILL", "landscape"))
        self.assertEqual(resolve("hillslopes", "fan piedmonts"), ("PIED", "landscape"))

    def test_uplands_keep_their_group_on_non_override_landscapes(self):
        self.assertEqual(resolve("hillslopes", "coastal plains"), ("UPL", "landform"))

    def test_genetic_landform_is_never_overridden(self):
        self.assertEqual(resolve("flood plains", "till plains"), ("FLU_FP", "landform"))

    def test_missing_landform_is_unknown(self):
        self.assertEqual(resolve(None, "till plains"), ("UNK", "unknown"))
        self.assertEqual(resolve("", None), ("UNK", "unknown"))


class TestResolveV3(unittest.TestCase):
    def test_generic_child_inherits_from_genetic_parent(self):
        # "rises" exist on "marine terraces": a rise of a marine terrace is coastal
        self.assertEqual(resolve_records([("1", "2", "rises"), ("2", "3", "marine terraces")], None), ("COAST", "hierarchy"))
        self.assertEqual(resolve_records([("1", "2", "hills"), ("2", None, "mountains")], None), ("MTN", "hierarchy"))

    def test_genetic_child_wins_over_parent(self):
        # marshes on a marine terrace stay wetlands: the most specific genetic record is kept
        self.assertEqual(resolve_records([("1", "2", "marshes"), ("2", "3", "marine terraces")], None)[0], "WET")

    def test_order_of_records_does_not_matter(self):
        a = resolve_records([("2", "3", "marine terraces"), ("1", "2", "ridges")], None)
        b = resolve_records([("1", "2", "ridges"), ("2", "3", "marine terraces")], None)
        self.assertEqual(a, b)

    def test_unlinked_records_fall_back_to_lowest_feature_id(self):
        self.assertEqual(resolve_records([("2", None, "terraces"), ("1", None, "outwash plains")], None)[0], "GL_FLU")

    def test_landscape_rule_still_applies(self):
        self.assertEqual(resolve_records([("1", "2", "flats"), ("2", None, "ridges")], "till plains"), ("GL_TILL", "landscape"))

    def test_single_or_duplicate_records_behave_like_v2(self):
        self.assertEqual(resolve_records([("1", None, "depressions")], None), resolve("depressions", None))
        self.assertEqual(resolve_records([("1", None, "flats"), ("2", None, "flats")], "till plains"), resolve("flats", "till plains"))
        self.assertEqual(resolve_records([], None), ("UNK", "unknown"))

    def test_cycles_do_not_hang(self):
        g, _ = resolve_records([("1", "2", "rises"), ("2", "1", "mountains")], None)
        self.assertIn(g, {"MTN", "UPL"})


if __name__ == "__main__":
    unittest.main()
