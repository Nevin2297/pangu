"""The money maths. Every amount is a whole number of paise, never a decimal,
so rounding can never lose or invent money."""


def split_equally(amount, people):
    """Split amount between people. Leftover paise go to the first few people."""
    share, extra = divmod(amount, len(people))
    return {p: share + (1 if i < extra else 0) for i, p in enumerate(people)}


def get_balances(member_ids, expenses):
    """Positive balance: this person should get money. Negative: they owe money."""
    balances = {m: 0 for m in member_ids}
    for expense in expenses:
        balances[expense["paid_by"]] += expense["amount"]
        for member, share in split_equally(expense["amount"], expense["split_between"]).items():
            balances[member] -= share
    return balances


def settle(balances):
    """Match the person who owes most with the person owed most until all are at zero."""
    owes = {m: -b for m, b in balances.items() if b < 0}
    owed = {m: b for m, b in balances.items() if b > 0}
    payments = []
    while owes and owed:
        debtor = max(owes, key=owes.get)
        receiver = max(owed, key=owed.get)
        amount = min(owes[debtor], owed[receiver])
        payments.append({"from": debtor, "to": receiver, "amount": amount})
        for side, person in ((owes, debtor), (owed, receiver)):
            side[person] -= amount
            if side[person] == 0:
                del side[person]
    return payments
