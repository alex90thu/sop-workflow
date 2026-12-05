def tariff(city, t):
    h = t.hour + t.minute / 60
    if city == 'Beijing':
        if 18 <= h < 21:
            return ('Peak', 1.92)
        if 10 <= h < 13 or 17 <= h < 22:
            return ('Peak', 1.6)
        if h >= 23 or h < 7:
            return ('Valley', 0.4)
    elif city == 'Shanghai':
        if 19 <= h < 21:
            return ('Peak', 2.25)
        if 8 <= h < 11 or 18 <= h < 21:
            return ('Peak', 1.8)
        if h >= 22 or h < 6:
            return ('Valley', 0.4)
    else:
        p, v = (1.7, 0.38) if city == 'Guangzhou' else (1.5445, 0.3142)
        if 10 <= h < 12 or 14 <= h < 19:
            return ('Peak', p)
        if h < 8:
            return ('Valley', v)
    return ('Flat', 1)
