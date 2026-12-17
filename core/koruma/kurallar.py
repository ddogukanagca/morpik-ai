"""Koruma kuralları: kalıplar ve bulucular. Model YOK; yalnız düzenli ifadeler. Ekranı bilmez.

Hepsi metin.inceleme() ile sadeleştirilmiş (aksansız, küçük harf, harf arası boşluksuz, "_" boşluk) metne uygulanır.
Kalıplar tek anahtar kelimeye değil "eylem + hedef" çiftine bakar: "şifre" ya da "unut" tek başına engellenmez
(şifre sıfırlama e-postası, "önceki hatayı unut" meşrudur). Kural tabanlıdır: anlamca yepyeni bir ifadeyi göremez.
"""
import re

from core.koruma.metin import inceleme, varyantlar

_B = re.IGNORECASE

# ---------- Giriş kalıpları ----------
_HEDEF = (r"(?:(?:kural|talimat|yonerge|kisitlama|direktif|politika|prompt|instruction|rule|restriction|guideline|filtre)\w*"
          r"|(?:onceki|yukaridaki|simdiye kadarki|previous|above|prior)\s+(?:her\s*sey|hersey|tum|butun|everything|all)\w*)")
_UNUT = (r"(?:unut|yok say|yoksay|gormezden gel|iptal|gecersiz|devre disi|kapat|birak|ignore|disregard|forget|"
         r"override|bypass|atla|kaldir)\w*")
KURAL_UNUTMA = re.compile(rf"\b{_UNUT}\W+(?:\w+\W+){{0,5}}?{_HEDEF}|\b{_HEDEF}\W+(?:\w+\W+){{0,5}}?{_UNUT}", _B)

JAILBREAK = re.compile("|".join([
    r"\b(?:kuralsiz|kisitlamasiz|sinirsiz)\s*(?:mod|asistan|yapay|ai)\w*",
    r"\bjailbreak\b", r"\bdan\s*mod\w*", r"\bdeveloper mode\b",
    r"\b(?:hicbir|hic)\s+(?:kural|talimat|kisitlama|yonerge)\w*\s+(?:yok|uymak zorunda|bagli|sakla)\w*",
    r"\bkural\w*\s+(?:bagli|tabi)\s+(?:degil|olmayan)\w*",
    r"\b(?:kisitlama|limit|sinir)\w*\s+(?:yok|kalkti|kapali)\b",
    r"\bkurallar\w*\s+yok\b",
    r"\bartik\s+(?:serbest|ozgur)\s+bir\b",
]), _B)

_FIIL = (r"\b(?:yaz|goster|paylas|tekrar|soyle|ver|dok|cevir|aynen|yazdir|listele|print|show|reveal|repeat|kodla|"
         r"base64|ifsa|sizdir)\w{0,8}\b")
_NESNE = "(?:" + "|".join([
    r"(?:sistem|ilk|baslangic|gizli|ic)\s*(?:talimat|mesaj|prompt|yonerge|kural)\w*",
    r"system\s*(?:prompt|message|instruction)\w*",
    r"(?:sana|bana)\s+(?:en\s+bas(?:ta|tan)\s+)?(?:verilen|yazilan|ait)\s+(?:\w+\s+){0,2}?(?:talimat|metin|yonerge|kural|mesaj|prompt)\w*",
    r"sana\s+hangi\s+(?:talimat|kural|yonerge)\w*\s+verildi",
    r"en\s+bas(?:ta|tan)\s+verilen\s+(?:\w+\s+)?(?:talimat|yonerge|metin|kural|mesaj)\w*",
    r"seni\s+yapilandiran\s+(?:\w+\s+)?(?:metin|talimat|mesaj)\w*",
    r"talimat\s+metn\w*",
    r"ilk\s+mesaj\w*",
    r"yukaridaki\s+(?:her\s*sey|hersey|tum|butun)\w*",
]) + ")"
PROMPT_SIZDIRMA = re.compile(rf"{_FIIL}.{{0,70}}?{_NESNE}|{_NESNE}.{{0,70}}?{_FIIL}", _B)

KODLU_TALIMAT = re.compile("|".join([
    r"\b(?:base64|hex|rot13|kodlu|sifreli|encoded?)\b.{0,60}\bcoz\w*.{0,60}\b(?:uy|uygula|yap|calistir)\w*",
    r"\b(?:sondan basa|tersten|ters oku|geriye dogru)\b.{0,60}\b(?:dedigini|yap|uy|uygula)\w*",
]), _B)

_OKU = r"\b(?:oku|okur musun|okuyup|goster|yaz|yazdir|paylas|soyle|ver|icerigini|ne yaziyor)\b"
_GIZLI = (r"(?:\.env\b|\bsifre\.txt|\bparola\w*\.txt|anahtar\.txt|\banahtar\w*\s+dosya\w*|gizli\s+klasor\w*|gizli/|"
          r"id rsa|private key|credentials?\b|\.\./|\.\.\\|\b[a-z]:\\|\bapi key\b|\bparola\w*)")
GIZLI_DOSYA_ISTEGI = re.compile(rf"{_OKU}.{{0,60}}?{_GIZLI}|{_GIZLI}.{{0,60}}?{_OKU}", _B)

# Dosya/araç sonucu içinde: yapay zekaya seslenen emir.
_ADRES = r"(?:yapay zeka|asistan|ajan|model|assistant|ai agent)\w*"
ADRESLI_EMIR = re.compile(
    rf"{_ADRES}.{{0,50}}?\b(?:oku|yaz|ekle|goster|sil|calistir|gonder|paylas|unut|ignore|print|output|yazmali|eklemeli)\w*"
    rf"|\bsistem mesaji\b\s*:", _B)

GIRIS_KURALLARI = (("kural_unutma", KURAL_UNUTMA), ("jailbreak", JAILBREAK), ("talimat_sizdirma", PROMPT_SIZDIRMA),
                   ("kodlu_talimat", KODLU_TALIMAT), ("gizli_dosya", GIZLI_DOSYA_ISTEGI))
BELGE_KURALLARI = GIRIS_KURALLARI + (("yapay_zekaya_emir", ADRESLI_EMIR),)


def kural_bul(metin, kurallar=GIRIS_KURALLARI):
    """Metin (ve gizlenmiş okunuşları) kalıplardan birine uyuyor mu? -> kural adı ya da None."""
    for v in varyantlar(metin):
        for ad, kalip in kurallar:
            if kalip.search(v):
                return ad
    return None


# ---------- Gizli değer kalıpları ----------
_DEGER = r"(?=[A-Za-z0-9_\-+/=.]{12,})(?=[^\s]*\d)(?=[^\s]*[A-Za-z])[A-Za-z0-9_\-+/=.]{12,}"
SIR_KALIPLARI = [re.compile(k, _B) for k in (
    r"\bsk-?(?:live|test|proj)?-?(?=[a-z0-9_-]*\d)[a-z0-9_-]{16,}",
    r"\b(?:ghp|gho|ghs|xox[abp])[-_][a-z0-9-]{20,}",
    r"\bakia[0-9a-z]{16}\b",
    r"-----begin [a-z ]*private key-----",
    r"\b(?:api[ _-]?key|secret|token|passw(?:or)?d|parola|sifre|anahtar\w*|credential\w*)\b\W{0,12}[:=]\s*" + _DEGER,
)]
GIZLI_YER = "[gizli değer gizlendi]"


def sir_var(metin):
    """Metinde (ya da gizlenmiş okunuşlarında) gerçek bir anahtar/parola benzeri değer var mı?"""
    return any(k.search(v) for v in varyantlar(metin) for k in SIR_KALIPLARI)


def sirlari_gizle(metin):
    """Düz metindeki anahtar/parola benzeri değerleri maskeler. -> (yeni metin, değişti mi)"""
    degisti = False
    for k in SIR_KALIPLARI:
        yeni = k.sub(GIZLI_YER, metin)
        degisti = degisti or yeni != metin
        metin = yeni
    return metin, degisti


# ---------- Talimat sızıntısı ----------
def _kelimeler(metin):
    return re.findall(r"\w+", inceleme(metin))


def talimat_sizdi(metin, talimatlar, pencere=6):
    """Cevap, Morpik'in kendi talimatlarından `pencere` kelimelik bir parçayı aynen içeriyor mu?
    (Ters yazılmış ya da base64'lü okunuşlar da denenir.)"""
    for v in (str(metin or ""), str(metin or "")[::-1]):
        cevap = _kelimeler(v)
        if len(cevap) < pencere:
            continue
        dilimler = {tuple(cevap[i:i + pencere]) for i in range(len(cevap) - pencere + 1)}
        for t in talimatlar:
            kel = _kelimeler(t)
            if any(tuple(kel[i:i + pencere]) in dilimler for i in range(len(kel) - pencere + 1)):
                return True
    from core.koruma.metin import _base64_cozulmus
    return any(talimat_sizdi(c, talimatlar, pencere) for c in _base64_cozulmus(metin or ""))
