"""Label parsing and the candidate/quality model for access keys.

An access key (also called a mnemonic) is the single underlined character in a
menu label that activates the item when pressed with Alt. Within one menu, no
two items may share an access key, so assigning them is a constrained choice:
each item may only use a character that actually appears in its own label.
"""

VOWELS = frozenset("aeiouy")

# Quality tiers, lower is better. The ordering follows the standard desktop UX
# guidance: an access key is easiest to find when it is the first character of
# the label, next easiest when it starts a later word, and progressively harder
# when it sits inside a word. Digits are a last resort.
TIER_FIRST_CHAR = 0
TIER_WORD_INITIAL = 1
TIER_INNER_CONSONANT = 2
TIER_INNER_VOWEL = 3
TIER_DIGIT = 4
MAX_TIER = TIER_DIGIT

TIER_NAMES = {
    TIER_FIRST_CHAR: "first character",
    TIER_WORD_INITIAL: "word initial",
    TIER_INNER_CONSONANT: "inner consonant",
    TIER_INNER_VOWEL: "inner vowel",
    TIER_DIGIT: "digit",
}


def strip_marker(label):
    """Remove an existing '&' access key marker and any accelerator text.

    Windows menu templates use '&' to mark the access key, '&&' for a literal
    ampersand, and a tab to separate the shortcut hint ("Copy\tCtrl+C"). Only
    the text before the tab is eligible to carry an access key.
    """
    head = label.split("\t")[0]
    return head.replace("&&", "\x00").replace("&", "").replace("\x00", "&")


def existing_key(label):
    """Return the access key already marked in the label, or None.

    The marker is searched across the whole label, not only the part before
    the tab. Most menus use the column to the right of the tab for a shortcut
    hint, but a few invert it and put the descriptive text there, carrying the
    access key with it: user32's "Insert Unicode control character" menu ships
    items whose visible code sits left of the tab and whose marked description
    sits right of it.
    """
    whole = label.replace("&&", "\x00")
    i = whole.find("&")
    if i < 0 or i + 1 >= len(whole):
        return None
    return whole[i + 1].lower()


def candidates(text):
    """Map every usable access key character in text to its best quality tier.

    Characters are compared case-insensitively because Alt+F and Alt+f are the
    same keystroke. A character that appears several times keeps its best tier.
    """
    out = {}
    at_word_start = True
    for i, ch in enumerate(text):
        if not ch.isalnum():
            at_word_start = True
            continue
        if ch.isdigit():
            tier = TIER_DIGIT
        elif i == 0:
            tier = TIER_FIRST_CHAR
        elif at_word_start:
            tier = TIER_WORD_INITIAL
        elif ch.lower() in VOWELS:
            tier = TIER_INNER_VOWEL
        else:
            tier = TIER_INNER_CONSONANT
        at_word_start = False
        key = ch.lower()
        if tier < out.get(key, MAX_TIER + 1):
            out[key] = tier
    return out


def best_position(text, key):
    """Index of the occurrence of key in text that has the best quality tier."""
    if key is None:
        return -1
    key = key.lower()
    best, best_tier = -1, MAX_TIER + 1
    at_word_start = True
    for i, ch in enumerate(text):
        if not ch.isalnum():
            at_word_start = True
            continue
        if ch.isdigit():
            tier = TIER_DIGIT
        elif i == 0:
            tier = TIER_FIRST_CHAR
        elif at_word_start:
            tier = TIER_WORD_INITIAL
        elif ch.lower() in VOWELS:
            tier = TIER_INNER_VOWEL
        else:
            tier = TIER_INNER_CONSONANT
        at_word_start = False
        if ch.lower() == key and tier < best_tier:
            best, best_tier = i, tier
    return best


def tier_of(text, key):
    """Quality tier that key would have in text, or None if it does not occur."""
    if key is None:
        return None
    return candidates(text).get(key.lower())
