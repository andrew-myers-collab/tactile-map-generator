import unittest

from tactmap.braille import BrailleError, to_unicode, translate


def ueb(text):
    return to_unicode(translate(text))


class Braille(unittest.TestCase):
    def test_room_101(self):
        self.assertEqual(ueb("Room 101"), "⠠⠗⠕⠕⠍⠀⠼⠁⠚⠁")

    def test_exit(self):
        self.assertEqual(ueb("EXIT"), "⠠⠠⠑⠭⠊⠞")

    def test_3a(self):
        self.assertEqual(ueb("3a"), "⠼⠉⠰⠁")

    def test_title_line(self):
        self.assertEqual(ueb("Demo Center"), "⠠⠙⠑⠍⠕⠀⠠⠉⠑⠝⠞⠑⠗")

    def test_key_line(self):
        self.assertEqual(ueb("sc Storage Closet"), "⠎⠉⠀⠠⠎⠞⠕⠗⠁⠛⠑⠀⠠⠉⠇⠕⠎⠑⠞")

    def test_other_vectors_and_errors(self):
        for text, want in (("a", "⠁"), ("2.5", "⠼⠃⠲⠑"), ("Hi!", "⠠⠓⠊⠖"), ("1st", "⠼⠁⠎⠞"),
                           ("well-known", "⠺⠑⠇⠇⠤⠅⠝⠕⠺⠝")):
            self.assertEqual(ueb(text), want, text)
        with self.assertRaisesRegex(BrailleError, "'@' at position 6"):
            translate("Room @1")


if __name__ == "__main__":
    unittest.main()
