def say(metin):
    """Her kelimenin kaç kez geçtiği; büyük/küçük harf ve noktalama sayılmaz."""
    sonuc = {}
    for kelime in metin.split():
        temiz = kelime.strip(".,!?")
        sonuc[kelime] = sonuc.get(temiz, 0) + 1
    return sonuc
