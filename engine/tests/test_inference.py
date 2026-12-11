import unittest

from copiadora.model_bridge import infer_clef, infer_key


class Item:
    def __init__(self, cls):
        self.cls = cls


class InferenceTests(unittest.TestCase):
    def test_key_from_signature_classes(self):
        self.assertEqual(infer_key([Item("keySig_1f")]), 1)
        self.assertEqual(infer_key([Item("keySig_1s")]), -1)
        self.assertEqual(infer_key([Item("keySig_0")]), 0)
        self.assertEqual(infer_key([Item("keySig_1s"), Item("keySig_1f")]), 0)

    def test_clef_defaults_to_treble(self):
        self.assertEqual(infer_clef([Item("clef_G1")]), "G")
        self.assertEqual(infer_clef([]), "G")


if __name__ == "__main__":
    unittest.main()
