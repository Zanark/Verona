import itertools
import unittest
from unittest.mock import patch

from verona.head_names import automatic_head_name


class HeadNameTests(unittest.TestCase):
    def setUp(self):
        for target, value in (("CONSONANTS", "bn"), ("VOWELS", "ae")):
            fixture = patch("verona.head_names." + target, value)
            fixture.start()
            self.addCleanup(fixture.stop)
        self.names = {
            "".join(parts).capitalize()
            for parts in itertools.product(("ba", "be", "na", "ne"), repeat=4)
        }

    def test_every_random_rank_maps_to_one_distinct_pronounceable_name(self):
        with patch("verona.head_names.secrets.randbelow", side_effect=range(256)) as random:
            actual = [automatic_head_name(()) for _ in range(256)]
        self.assertEqual(len(set(actual)), 256)
        self.assertEqual(set(actual), self.names)
        self.assertTrue(all(call.args == (256,) for call in random.call_args_list))

    def test_every_available_rank_skips_case_insensitive_occupied_names_uniformly(self):
        ordered = sorted(self.names)
        for removed in ({ordered[0]}, {ordered[-1]},
                        {ordered[0], ordered[1], ordered[7], ordered[-1]},
                        set(ordered[:-1])):
            occupied = list(removed) + [name.upper() for name in removed]
            occupied += ["Arlo", "Bababab1", "Bababaxb", "Babababaa", ""]
            available = self.names - removed
            with self.subTest(removed=len(removed)), patch(
                    "verona.head_names.secrets.randbelow",
                    side_effect=range(len(available))) as random:
                actual = [automatic_head_name(occupied) for _ in available]
                self.assertEqual(len(set(actual)), len(available))
                self.assertEqual(set(actual), available)
                self.assertTrue(all(call.args == (len(available),)
                                    for call in random.call_args_list))

    def test_exhaustion_is_explicit_without_random_retry_or_fallback(self):
        with patch("verona.head_names.secrets.randbelow") as random:
            with self.assertRaisesRegex(RuntimeError, "space is occupied"):
                automatic_head_name(self.names)
        random.assert_not_called()

    def test_no_generated_history_is_retained_between_calls(self):
        with patch("verona.head_names.secrets.randbelow", return_value=42):
            self.assertEqual(automatic_head_name(()), automatic_head_name(()))


if __name__ == "__main__":
    unittest.main()
