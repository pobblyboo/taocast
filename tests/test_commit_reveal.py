"""Unit tests for taocast.commit_reveal."""

import unittest

from taocast import commit_reveal


class TestCommitReveal(unittest.TestCase):
    def test_roundtrip_verifies(self):
        commitment, salt = commit_reveal.new_commit("q1", 0.7234, "5Aaaa")
        self.assertTrue(commit_reveal.verify_reveal("q1", 0.7234, salt, "5Aaaa", commitment))

    def test_wrong_p_fails(self):
        commitment, salt = commit_reveal.new_commit("q1", 0.7234, "5Aaaa")
        self.assertFalse(commit_reveal.verify_reveal("q1", 0.7235, salt, "5Aaaa", commitment))

    def test_wrong_salt_fails(self):
        commitment, salt = commit_reveal.new_commit("q1", 0.7234, "5Aaaa")
        self.assertFalse(commit_reveal.verify_reveal("q1", 0.7234, "00" * 16, "5Aaaa", commitment))

    def test_wrong_hotkey_fails(self):
        commitment, salt = commit_reveal.new_commit("q1", 0.7234, "5Aaaa")
        self.assertFalse(commit_reveal.verify_reveal("q1", 0.7234, salt, "5Bbbb", commitment))

    def test_wrong_question_fails(self):
        commitment, salt = commit_reveal.new_commit("q1", 0.7234, "5Aaaa")
        self.assertFalse(commit_reveal.verify_reveal("q2", 0.7234, salt, "5Aaaa", commitment))

    def test_commit_is_sha256_hex(self):
        commitment, _ = commit_reveal.new_commit("q1", 0.5, "5Aaaa")
        self.assertEqual(len(commitment), 64)
        int(commitment, 16)  # valid hex

    def test_salts_differ(self):
        _, s1 = commit_reveal.new_commit("q1", 0.5, "5Aaaa")
        _, s2 = commit_reveal.new_commit("q1", 0.5, "5Aaaa")
        self.assertNotEqual(s1, s2)

    def test_canonical_p(self):
        self.assertEqual(commit_reveal.canonical_p(0.72344), "0.7234")
        self.assertEqual(commit_reveal.canonical_p(0.5), "0.5000")

    def test_malformed_inputs_do_not_verify(self):
        self.assertFalse(commit_reveal.verify_reveal("q1", "not-a-float", "x", "5Aaaa", "00" * 32))


if __name__ == "__main__":
    unittest.main()
