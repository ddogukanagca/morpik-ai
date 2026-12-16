"""Kullanıcının yazdığı ne istiyor: bir dosyanın yeri mi, bir sorunun cevabı mı? Ekranı bilmez."""
import re

from core.arama.dosya_bulucu import sade

# Kelimeler sadeleştirilmiş halde (ç->c, ğ->g, ı->i, ö->o, ş->s, ü->u).
_YER = re.compile(r"\b(nerede\w*|nerde\w*|nereye|klasor\w*|dosyasi|dosyam|bul|goster)\b")
_SORU = re.compile(r"\b(ne|nedir\w*|neler\w*|neye|neyi|neyle|neden\w*|nicin|nasil\w*|kac\w*|kimdir|kim|"
                   r"hangi\w*|farki?|arasindaki|acikla\w*|anlat\w*|ozetle\w*|listele\w*|yazdir|"
                   r"misin|musun|miyim|midir|mudur|mi|mu)\b|\?\s*$")


def yer_sorusu(metin):
    """"... nerede", "... klasörü", "... dosyası" gibi: kullanıcı dosyanın kendisini arıyor."""
    return bool(_YER.search(sade(metin)))


def aciklama_sorusu(metin):
    """Cevap yazılması gereken bir soru mu ("deadlock nedir", "TCP ile UDP farkı")?"""
    return not yer_sorusu(metin) and bool(_SORU.search(sade(metin)))
