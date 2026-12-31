import pytest

from app import create_app
from splitter import get_balances, settle, split_equally


@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "test.db")).test_client()


@pytest.fixture
def group(client):
    reply = client.post(
        "/api/groups", json={"name": "Room 204", "members": ["Asha", "Binu", "Cyril"]}
    )
    assert reply.status_code == 201
    return reply.get_json()


def add(client, group, **changes):
    ids = [m["id"] for m in group["members"]]
    data = {"description": "Dinner", "amount": "600", "paid_by": ids[0], "split_between": ids}
    return client.post(f"/api/groups/{group['id']}/expenses", json={**data, **changes})


def test_600_rupees_between_3_is_200_each():
    assert split_equally(60000, [1, 2, 3]) == {1: 20000, 2: 20000, 3: 20000}


def test_leftover_paise_are_not_lost():
    shares = split_equally(10000, [1, 2, 3])
    assert shares == {1: 3334, 2: 3333, 3: 3333}


def test_settling_brings_everyone_to_zero():
    expenses = [
        {"amount": 10000, "paid_by": 1, "split_between": [1, 2, 3]},
        {"amount": 4550, "paid_by": 2, "split_between": [2, 4]},
        {"amount": 99901, "paid_by": 3, "split_between": [1, 2, 3, 4]},
    ]
    balances = get_balances([1, 2, 3, 4], expenses)
    assert sum(balances.values()) == 0
    for payment in settle(balances):
        balances[payment["from"]] += payment["amount"]
        balances[payment["to"]] -= payment["amount"]
    assert set(balances.values()) == {0}


def test_health(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_expense_shows_who_owes_whom(client, group):
    data = add(client, group).get_json()
    asha, binu, cyril = [m["id"] for m in group["members"]]
    assert data["total"] == 60000
    assert data["settlements"] == [
        {"from": binu, "to": asha, "amount": 20000},
        {"from": cyril, "to": asha, "amount": 20000},
    ]


def test_payment_clears_a_debt_but_not_the_total(client, group):
    asha, binu, cyril = [m["id"] for m in group["members"]]
    add(client, group)
    data = client.post(
        f"/api/groups/{group['id']}/payments", json={"from": binu, "to": asha, "amount": "200"}
    ).get_json()
    assert data["settlements"] == [{"from": cyril, "to": asha, "amount": 20000}]
    assert data["total"] == 60000


def test_delete_expense(client, group):
    expense = add(client, group).get_json()["expenses"][0]
    url = f"/api/groups/{group['id']}/expenses/{expense['id']}"
    assert client.delete(url).get_json()["settlements"] == []
    assert client.delete(url).status_code == 404


def test_new_member_does_not_share_old_expenses(client, group):
    add(client, group)
    data = client.post(f"/api/groups/{group['id']}/members", json={"name": "Divya"}).get_json()
    assert data["members"][3]["balance"] == 0


@pytest.mark.parametrize("amount", ["0", "-5", "abc", "", "10.999", "NaN", "Infinity", "1e30", None])
def test_bad_amounts_are_refused(client, group, amount):
    assert add(client, group, amount=amount).status_code == 400


def test_other_bad_input_is_refused(client, group):
    assert add(client, group, paid_by=999).status_code == 400
    assert add(client, group, split_between=[]).status_code == 400
    assert add(client, group, description=" ").status_code == 400
    assert client.post("/api/groups", json={"name": "X", "members": ["A", "a"]}).status_code == 400
    assert client.post("/api/groups", json={"name": "X", "members": ["A"]}).status_code == 400


def test_one_group_cannot_touch_another(client, group):
    expense = add(client, group).get_json()["expenses"][0]
    other = client.post("/api/groups", json={"name": "Trip", "members": ["E", "F"]}).get_json()
    assert client.delete(f"/api/groups/{other['id']}/expenses/{expense['id']}").status_code == 404
    assert client.get("/api/groups/wrong-link").status_code == 404
