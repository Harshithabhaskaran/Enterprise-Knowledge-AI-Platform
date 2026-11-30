
import re
import unicodedata


def clean_text(text: str) -> str:
    """
    Normalize extracted document text.

    - Normalize Unicode characters.
    - Remove unwanted control characters.
    - Normalize line endings.
    - Remove excessive spaces.
    - Preserve paragraph boundaries.
    """

    if not text or not text.strip():
        return ""

    # Normalize Unicode representation.
    text = unicodedata.normalize("NFKC", text)

    # Normalize Windows and old Mac line endings.
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove control characters except newline and tab.
    text = "".join(
        character
        for character in text
        if character in ("\n", "\t")
        or unicodedata.category(character)[0] != "C"
    )

    # Replace tabs and repeated horizontal whitespace with one space.
    text = re.sub(r"[^\S\n]+", " ", text)

    # Remove spaces around line breaks.
    text = re.sub(r" *\n *", "\n", text)

    # Limit excessive blank lines to one blank line.
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
