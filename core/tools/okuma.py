"""Okuma araçları: klasor_ara ve dosya_oku. Hiçbir şeyi değiştirmez, ekranı bilmez."""
import ayarlar
from core.tools.alan import AracHatasi


def metni_oku(yol):
    """Dosyanın yazısı; satır sonları hep \\n olur."""
    try:
        return yol.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as e:
        raise AracHatasi(f"Dosya okunamadı ({type(e).__name__}).")


def klasor_ara(alan, kelime=""):
    """Kelime yoksa dosyaları listeler; varsa adında ya da içinde geçen yerleri gösterir."""
    adlar, kesildi = alan.dosyalar()
    if not adlar:
        return "Klasörde okunabilir dosya yok."
    kelime = ("" if kelime is None else str(kelime)).strip()
    ek = "\n(liste kesildi: klasörde daha çok dosya var)" if kesildi else ""
    if not kelime:
        return "Dosyalar:\n" + "\n".join(adlar) + ek
    aranan, bulunan = kelime.casefold(), []
    for ad in adlar:
        if aranan in ad.casefold():
            bulunan.append(f"{ad} (dosya adı)")
        try:
            satirlar = metni_oku(alan.kok / ad).split("\n")
        except AracHatasi:
            continue
        for no, satir in enumerate(satirlar, 1):
            if aranan in satir.casefold():
                bulunan.append(f"{ad}:{no}: {satir.strip()[:120]}")
            if len(bulunan) >= ayarlar.AJAN_ARAMA_SATIR:
                return "\n".join(bulunan) + "\n(daha fazlası var)"
    return "\n".join(bulunan) + ek if bulunan else f"'{kelime}' hiçbir dosyada geçmiyor." + ek


def dosya_oku(alan, dosya, baslangic_satiri=1):
    """Dosyanın yazısı. Uzunsa bir parçası ve devamının hangi satırdan okunacağı."""
    yol = alan.coz(dosya)
    satirlar = metni_oku(yol).split("\n")
    try:
        bas = max(1, int(baslangic_satiri))
    except (TypeError, ValueError):
        bas = 1
    if bas > len(satirlar):
        return f"Dosyada {len(satirlar)} satır var."
    parca = satirlar[bas - 1:bas - 1 + ayarlar.AJAN_OKUMA_SATIR]
    while len(parca) > 1 and len("\n".join(parca)) > ayarlar.AJAN_OKUMA_KARAKTER:
        parca.pop()
    metin = "\n".join(parca)[:ayarlar.AJAN_OKUMA_KARAKTER]
    son = bas + len(parca) - 1
    if son < len(satirlar):
        metin += f"\n(devamı var: baslangic_satiri={son + 1})"
    return metin or "(dosya boş)"
