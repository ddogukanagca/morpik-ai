"""Çalışma alanı: ajanın dokunabileceği TEK klasör ve onun sınırı. Ekranı bilmez.

Modelden gelen her dosya adı buradan geçer. Klasörün dışını, gizli dosyaları, şifre/anahtar
dosyalarını ve Morpik'in kendi verisini göstermez.

Dikkat: bu sınır yalnız araçlar için geçerlidir. test_calistir klasördeki kodu çalıştırır;
o kodun ne yapacağını bu sınır durduramaz.
"""
import unicodedata
from fnmatch import fnmatch
from pathlib import Path

import ayarlar
from core.dosya import klasor_tarama

# Uzantısı uygun olsa bile adı bunlara uyan dosya okunmaz.
GIZLI_ADLAR = (".*", "*secret*", "*credential*", "*password*", "*sifre*", "*parola*", "*apikey*",
               "*api_key*", "*api-key*", "id_rsa*", "*.pem", "*.key", "*.pfx", "service-account*.json",
               "*anahtar*", "*gizli*", "*private*")
# "token" adı .py dosyasında çok olağan (tokenizer.py), o yüzden yalnız .py dışındakilerde ve
# klasör adlarında aranmaz.
TOKEN_DESENI = "*token*"
OKUNAN_UZANTILAR = ayarlar.METIN_UZANTILARI | ayarlar.KOD_UZANTILARI | {".toml", ".ini", ".cfg", ".csv"}


def _sade(ad):
    """Küçük harf, aksansız: 'ŞİFRE.txt' ve 'şifre.txt' ikisi de 'sifre.txt' olur."""
    parcalar = unicodedata.normalize("NFKD", ad.lower().replace("ı", "i"))
    return "".join(h for h in parcalar if not unicodedata.combining(h))


class AracHatasi(Exception):
    """Araç işini yapamadı. Mesajı hem modele hem kullanıcıya gösterilebilir."""


class CalismaAlani:
    def __init__(self, klasor):
        try:
            self.kok = Path(klasor).resolve(strict=True)
        except (OSError, ValueError):
            raise AracHatasi("Klasör bulunamadı.")
        if not self.kok.is_dir():
            raise AracHatasi("Bu bir klasör değil.")
        ev = Path.home().resolve()
        if self.kok == Path(self.kok.anchor) or self.kok == ev or ev.is_relative_to(self.kok):
            raise AracHatasi("Bu klasör çok geniş. Yalnız projenin ya da ödevin klasörünü seç.")

    def _izinli(self, yol):
        """Gerçek (çözülmüş) yol sınırın içinde ve okunabilir türde mi?"""
        if not yol.is_relative_to(self.kok) or yol.is_relative_to(ayarlar.VERI_KLASORU.resolve()):
            return False
        parcalar = yol.relative_to(self.kok).parts
        if any(p.startswith(".") for p in parcalar):
            return False
        # Gizli desenler klasör adlarına da uygulanır (secrets/ayar.json); Türkçe harfler sadeleştirilir.
        if any(fnmatch(_sade(p), k) for p in parcalar for k in GIZLI_ADLAR):
            return False
        uzanti = yol.suffix.lower()
        if uzanti != ".py" and fnmatch(_sade(yol.name), TOKEN_DESENI):
            return False
        return uzanti in OKUNAN_UZANTILAR

    def coz(self, goreli):
        """Modelin verdiği adı gerçek yola çevirir; sınır dışıysa ya da yoksa AracHatasi."""
        metin = str(goreli or "").strip().replace("\\", "/")
        while metin.startswith("./"):
            metin = metin[2:]
        if not metin:
            raise AracHatasi("Dosya adı boş.")
        if ":" in metin or metin.startswith("/"):
            raise AracHatasi("Yalnız klasörün içindeki dosya adını ver (ör. hesap.py).")
        try:
            yol = (self.kok / metin).resolve()
            var = yol.is_file()
        except (OSError, ValueError):
            raise AracHatasi(f"Dosya açılamadı: {metin}")
        if not yol.is_relative_to(self.kok):
            raise AracHatasi("Seçilen klasörün dışına çıkılamaz.")
        if not var:
            raise AracHatasi(f"Böyle bir dosya yok: {metin}. Dosyaları görmek için klasor_ara'yı kullan.")
        if not self._izinli(yol):
            raise AracHatasi(f"Bu dosya okunmuyor (gizli ya da desteklenmeyen tür): {metin}")
        if yol.stat().st_size > ayarlar.AJAN_DOSYA_KB * 1024:
            raise AracHatasi(f"Dosya çok büyük (en fazla {ayarlar.AJAN_DOSYA_KB} KB): {metin}")
        return yol

    def goreli(self, yol):
        return yol.relative_to(self.kok).as_posix()

    def dosyalar(self):
        """(okunabilir dosyaların göreli yolları, liste kesildi mi)"""
        sonuc = klasor_tarama.tara(str(self.kok), sinir=ayarlar.AJAN_TARAMA_SINIRI)
        if sonuc is None:
            raise AracHatasi("Klasör okunamadı.")
        ogeler, kesildi = sonuc
        adlar = []
        for o in ogeler:
            if o.klasor_mu or o.boyut > ayarlar.AJAN_DOSYA_KB * 1024:
                continue
            yol = self.kok / o.goreli
            if self._izinli(yol):
                adlar.append(self.goreli(yol))
        adlar.sort(key=lambda a: (a.count("/"), a.lower()))
        return adlar[:ayarlar.AJAN_MAKS_DOSYA], kesildi or len(adlar) > ayarlar.AJAN_MAKS_DOSYA
