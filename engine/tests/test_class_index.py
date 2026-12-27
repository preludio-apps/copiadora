import unittest

from copiadora.detector import Detection
from copiadora.model_bridge import infer_key


class KeySignatureTest(unittest.TestCase):
    def test_flats_are_negative_and_sharps_positive(self):
        self.assertEqual(infer_key([Detection("keySig_2f", 1.0, [0, 0, 1, 1])]), -2)
        self.assertEqual(infer_key([Detection("keySig_3s", 1.0, [0, 0, 1, 1])]), 3)


if __name__ == "__main__":
    unittest.main()
