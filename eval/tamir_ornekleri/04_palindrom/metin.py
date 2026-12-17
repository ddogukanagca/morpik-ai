def palindrom_mu(cumle):
    """Boşluk ve büyük/küçük harf önemsiz: 'Ey Edip Adanada pide ye' palindromdur."""
    harfler = cumle.replace(" ", "")
    return harfler == harfler[::-1]
