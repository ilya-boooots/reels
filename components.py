"""Current v1.1 layout: primary value only, centered; original glyphs unchanged."""
import approved as a


def balance_layout():
    w, h = 690, 350
    number_height, currency_height = 165, 82
    number_width = a.digits(0, 0, '500', number_height)[1]
    currency_width = a.digits(0, 0, '₽', currency_height)[1]
    # Preserve the original number/currency gap and their two-unit vertical offset.
    gap = 454 - 32 - number_width
    group_width = number_width + gap + currency_width
    x = (w - group_width) / 2
    y = (h - number_height) / 2
    return (x, y, number_height), (x + number_width + gap, y + 2, currency_height)


def balance_frame():
    return a.rect(0, 0, 690, 350, a.K) + a.rect(.75, .75, 688.5, 348.5, 'none', '#8E8E88', 1.5)


def balance_static():
    number, currency = balance_layout()
    return 690, 350, balance_frame() + a.dt(*number[:2], '500', number[2]) + a.dt(*currency[:2], '₽', currency[2])
