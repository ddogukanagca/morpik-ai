from indirim import uygula


def toplam(fiyatlar, yuzde):
    return uygula(sum(fiyatlar), yuzde)
