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
        try:
            satirlar = metni_oku(alan.coz(ad)).split("\n")     # her dosya sınır denetiminden yine geçer
        except AracHatasi:
            continue
        if aranan in ad.casefold():
            bulunan.append(f"{ad} (dosya adı)")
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
    uyari = "\n(bu satır çok uzundu, sonu kesildi)" if len("\n".join(parca)) > len(metin) else ""
    son = bas + len(parca) - 1
    devam = f"(devamı var: baslangic_satiri={son + 1})" if son < len(satirlar) else ""
    if not metin.strip():            # uyarılar eklenmeden ÖNCE bakılır: yoksa hep dolu görünür
        bos = "(dosya boş)" if len(satirlar) <= 1 and not satirlar[0] else "(burası boş satırlardan oluşuyor)"
        return f"{bos} {devam}".strip()
    return metin + uyari + (f"\n{devam}" if devam else "")
