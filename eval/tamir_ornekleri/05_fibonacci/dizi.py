def fibonacci(n):
    """İlk n Fibonacci sayısı: 0, 1, 1, 2, 3, 5..."""
    sayilar = []
    a, b = 1, 1
    for _ in range(n):
        sayilar.append(a)
        a, b = b, a + b
    return sayilar
