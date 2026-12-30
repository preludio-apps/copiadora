import unittest

from copiadora.vector_pdf import _transposition_from_text


class TranspositionTest(unittest.TestCase):
    def test_bb_trumpet_and_eb_alto(self):
        self.assertEqual(_transposition_from_text("B♭\tTrumpet\t1 Can-Can"), -2)
        self.assertEqual(_transposition_from_text("Eb Alto Saxophone"), -9)
        self.assertEqual(_transposition_from_text("F Horn 1"), -5)
        self.assertEqual(_transposition_from_text("Piano"), 0)


if __name__ == "__main__":
    unittest.main()
