"""The browser room's settings file: bringing a room up to date keeps what its person chose."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../browser"))
import pangeahills_roommaker as maker


class Settings(unittest.TestCase):
    def test_a_new_room_starts_with_sound_and_without_the_jit(self):
        self.assertEqual(maker.settings(None, "ann"), {"user": "ann", "sound": True, "jit": False})

    def test_what_was_chosen_since_is_kept_and_the_person_is_the_one_named_now(self):
        self.assertEqual(maker.settings(b'{"user": "bob", "sound": false, "jit": true}', "ann"), {"user": "ann", "sound": False, "jit": True})

    def test_a_damaged_file_or_a_value_that_is_no_yes_or_no_gives_the_start_again(self):
        for there in (b"not json", b"[1]", b'{"jit": "yes", "sound": 0}', b"\xff"):
            self.assertEqual(maker.settings(there, "ann"), {"user": "ann", "sound": True, "jit": False}, there)


if __name__ == "__main__":
    unittest.main()
