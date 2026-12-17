"""kod_duzelt aracı: önce hazırlar (hiçbir şeye dokunmaz), onaydan sonra uygular; yedekler ve geri alır.

Ekranı ve modeli bilmez.
"""
import codecs
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

import ayarlar
from core.tools.alan import AracHatasi

TEST_KLASORLERI = {"test", "tests", "testler"}


@dataclass
class Degisiklik:
    dosya: str             # klasöre göre yol
    eski: str
    yeni: str
    satir: int             # değişikliğin başladığı satır
    onceki: bytes          # dosyanın bütünü, değişiklikten önce
    sonraki: bytes         # ... ve sonra


def _yazi(deger):
    """Modelden gelen değer yazıya çevrilir; 0 gibi değerler boş sayılmaz."""
    return "" if deger is None else str(deger)


def test_dosyasi_mi(goreli):
    """Testlere dokunulmaz: model, testi değiştirip "düzeldi" diyemesin."""
    *klasorler, ad = goreli.lower().split("/")
    return (any(k in TEST_KLASORLERI for k in klasorler)
            or fnmatch(ad, "test*.py") or fnmatch(ad, "*_test.py") or ad == "conftest.py")


def hazirla(alan, dosya, eski, yeni):
    """Değişikliği hesaplar; dosyaya YAZMAZ."""
    yol = alan.coz(dosya)
    goreli = alan.goreli(yol)
    if yol.suffix.lower() != ".py":
        raise AracHatasi("Yalnız .py dosyaları değiştirilebilir.")
    if test_dosyasi_mi(goreli):
        raise AracHatasi("Test dosyaları değiştirilmez. Hatayı testin sınadığı kodda düzelt.")
    eski = _yazi(eski).replace("\r\n", "\n")
    yeni = _yazi(yeni).replace("\r\n", "\n")
    if not eski.strip():
        raise AracHatasi("'eski' boş olamaz: değiştirilecek satırı dosyada yazdığı gibi ver.")
    if eski == yeni:
        raise AracHatasi("'eski' ile 'yeni' aynı; hiçbir şey değişmez.")
    onceki = yol.read_bytes()
    bom = codecs.BOM_UTF8 if onceki.startswith(codecs.BOM_UTF8) else b""
    try:
        metin = onceki[len(bom):].decode("utf-8")
    except UnicodeDecodeError:
        raise AracHatasi("Dosya UTF-8 değil; bozmamak için değiştirilmiyor.")
    satir_sonu = "\r\n" if "\r\n" in metin else "\n"
    metin = metin.replace("\r\n", "\n")
    ilk = metin.find(eski)
    if ilk < 0:
        raise AracHatasi("'eski' metni dosyada yok. dosya_oku ile bak ve boşluklarıyla aynen yaz.")
    if metin.find(eski, ilk + 1) >= 0:        # içiçe geçenler de sayılır ("aa" metni "aaa" içinde 2 kez)
        sayi = max(metin.count(eski), 2)
        raise AracHatasi(f"'eski' metni dosyada {sayi} kez geçiyor; üst ya da alt satırı da ekle.")
    satir = metin[:ilk].count("\n") + 1
    sonraki = bom + metin.replace(eski, yeni).replace("\n", satir_sonu).encode("utf-8")
    if len(sonraki) > ayarlar.AJAN_DOSYA_KB * 1024:       # sonra geri alınamayacak kadar büyümesin
        raise AracHatasi(f"Değişiklikten sonra dosya {ayarlar.AJAN_DOSYA_KB} KB'ı aşar; yapılmadı.")
    return Degisiklik(goreli, eski, yeni, satir, onceki, sonraki)


def uygula(alan, degisiklik, yedek_klasoru):
    """Eski hali yedekler, sonra yazar. Onay beklerken dosya değiştiyse yazmaz."""
    yol = alan.coz(degisiklik.dosya)
    if yol.read_bytes() != degisiklik.onceki:
        raise AracHatasi("Dosya bu arada değişmiş; yeniden oku.")
    yedek = Path(yedek_klasoru) / degisiklik.dosya
    try:
        yedek.parent.mkdir(parents=True, exist_ok=True)
        if not yedek.exists():             # aynı dosya ikinci kez değişirse ilk (asıl) hali kalsın
            yedek.write_bytes(degisiklik.onceki)
        yol.write_bytes(degisiklik.sonraki)
    except OSError as e:
        raise AracHatasi(f"Dosya yazılamadı ({type(e).__name__}).")


def geri_al(alan, degisiklikler):
    """Uygulanan değişiklikleri sondan başa geri alır. Sonradan elle değiştirilen dosyaya dokunmaz.
    Döndürür: (geri alınan dosyalar, alınamayanlar)."""
    alinan, alinamayan = [], []
    for d in reversed(degisiklikler):
        try:
            yol = alan.coz(d.dosya)
            if d.dosya in alinamayan or yol.read_bytes() != d.sonraki:
                raise AracHatasi("değişmiş")
            yol.write_bytes(d.onceki)
        except (AracHatasi, OSError):
            if d.dosya not in alinamayan:
                alinamayan.append(d.dosya)
            continue
        if d.dosya not in alinan:
            alinan.append(d.dosya)
    return alinan, alinamayan


def yeni_yedek_klasoru():
    """Her tamir kendi klasörüne yedeklenir (zaman damgalı)."""
    import time
    return ayarlar.AJAN_YEDEK_KLASORU / time.strftime("%Y-%m-%d_%H-%M-%S")
