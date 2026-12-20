def total_price(price, qty, discount=0):
    total = price * qty
    if qty >= 10:
        total = total * 0.9
    if discount > 0:
        total = total - discount
    return total


def loyalty_bonus(points):
    if points >= 100:
        return points + 10
    return points
