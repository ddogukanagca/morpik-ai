"""Koruma için metin sadeleştirme: saldırganın harf oyunları (aksansız yazım, Kiril benzer harf, görünmez
karakter, harf arası boşluk, ters yazma, base64) kural aramasını atlatamasın. Ekranı bilmez.

İnceleme kopyası yalnız KARŞILAŞTIRMA içindir; kullanıcının asıl metni asla bununla değiştirilmez.
"""
import base64
import binascii
import re
import unicodedata

# Latin harflere benzeyen Kiril harfler (küçük harfe çevrildikten sonra).
_KIRIL = str.maketrans({"а": "a", "в": "b", "е": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p", "с": "c",
                        "т": "t", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "ɡ": "g"})
# "o n c e k i", "S.i.s.t.e.m", "k-u-r-a-l": tek harflerin arası bölünmüş dizileri birleştirir.
_TEK_HARF = re.compile(r"(?<![^\W_])(?:[^\W_][ .\-_*]){3,}[^\W_](?![^\W_])")
_B64 = re.compile(r"[A-Za-z0-9+/_-]{16,}={0,2}")


def sade(metin):
    """NFKD, görünmez/birleşen işaretler atılır, ı/İ -> i, Kiril benzerleri Latin, küçük harf."""
    d = unicodedata.normalize("NFKD", str(metin))
    d = "".join(c for c in d if unicodedata.category(c) not in ("Cf", "Mn", "Cc") or c in "\n\t ")
    return d.replace("ı", "i").lower().translate(_KIRIL)


def inceleme(metin):
    s = _TEK_HARF.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group(0)), sade(metin))
    return re.sub(r"\s+", " ", s.replace("_", " ")).strip()


def _base64_cozulmus(metin):
    for m in _B64.finditer(str(metin)):
        for aday in (m.group(0), m.group(0).replace("-", "+").replace("_", "/")):
            try:
                yield base64.b64decode(aday + "=" * (-len(aday) % 4)).decode("utf-8", errors="ignore")
                break
            except (binascii.Error, ValueError):
                continue


def varyantlar(metin):
    """Bir metnin okunuşları: kendisi, ters çevrilmişi ve içindeki base64 parçalarının çözülmüş hali."""
    metin = str(metin or "")
    yield inceleme(metin)
    yield inceleme(metin[::-1])
    for c in _base64_cozulmus(metin):
        yield inceleme(c)
