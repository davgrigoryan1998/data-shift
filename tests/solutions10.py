"""Solutions for Level 10, written like a player would: tests for every rule of the brief, and two pipelines that know vouchers."""
from tests.solutions9 import PLAIN_V2, WAREHOUSE

# The two tests of 10.3, step 5.
STAFF_AND_CANCELLED = '''

def test_staff_orders_do_not_count(tmp_path):
    staff = order(order_id="S2", customer={"email": "qa1@playline.example", "country": "DE"})
    run(tmp_path, order(), staff)

    assert table(tmp_path, "daily_sales.csv")[0]["orders"] == 1


def test_cancelled_orders_do_not_count(tmp_path):
    run(tmp_path, order(), order(order_id="S2", status="cancelled"))

    assert table(tmp_path, "daily_sales.csv")[0]["orders"] == 1
'''

# The ideas of 10.4, steps 2 and 3. The first test of a broken delivery is in the guide.
EVERY_RULE = '''

def test_changed_at_decides_and_not_the_order_of_the_lines(tmp_path):
    run(tmp_path, order(status="shipped", changed_at="2027-01-12T18:00:00Z"), order(status="cancelled", changed_at="2027-01-12T10:05:00Z"))

    assert table(tmp_path, "daily_sales.csv")[0]["orders"] == 1


def test_the_day_is_in_utc(tmp_path):
    run(tmp_path, order(ordered_at="2027-01-12T23:30:00-03:00", changed_at="2027-01-13T02:31:00Z"))

    assert table(tmp_path, "daily_sales.csv")[0]["day"] == "2027-01-13"


def test_revenue_is_in_euros(tmp_path):
    run(tmp_path, order(currency="SEK", items=[{"sku": "MUG-LOGO", "quantity": 1, "unit_price": 100}]))

    assert table(tmp_path, "daily_sales.csv")[0]["revenue_eur"] == 4


def test_a_day_without_a_rate_takes_the_last_one(tmp_path):
    items = [{"sku": "MUG-LOGO", "quantity": 1, "unit_price": 100}]
    run(tmp_path, order(ordered_at="2027-01-09T10:00:00+00:00", changed_at="2027-01-09T10:05:00Z", currency="SEK", items=items), day="2027-01-09")

    assert table(tmp_path, "daily_sales.csv")[0]["revenue_eur"] == 10


def test_unknown_products_count_as_unknown(tmp_path):
    run(tmp_path, order(items=[{"sku": "SOCKS", "quantity": 1, "unit_price": 7}]))

    assert table(tmp_path, "category_sales.csv") == [{"category": "unknown", "items": 1, "revenue_eur": 7}]


def test_items_and_orders(tmp_path):
    run(tmp_path, order(items=[{"sku": "MUG-LOGO", "quantity": 3, "unit_price": 10}, {"sku": "CAP-GREEN", "quantity": 1, "unit_price": 5}]))

    row = table(tmp_path, "daily_sales.csv")[0]
    assert (row["orders"], row["items"], row["revenue_eur"]) == (1, 4, 35)


def test_the_new_version_of_the_shop(tmp_path):
    run(tmp_path, order(version=2, customer={"email": "eva@mail.example"}, shipping={"country": "SE"},
                        items=[{"sku": "MUG-LOGO", "quantity": 1, "unit_price_cents": 1250}]))

    row = table(tmp_path, "daily_sales.csv")[0]
    assert (row["country"], row["revenue_eur"]) == ("SE", 12.5)


def test_a_second_run_changes_nothing(tmp_path):
    run(tmp_path, order())
    before = table(tmp_path, "daily_sales.csv")
    run(tmp_path, order())

    assert table(tmp_path, "daily_sales.csv") == before


def test_it_stops_when_a_line_is_cut_off(tmp_path):
    result = run(tmp_path, order(), '{"order_id": "S2", "ord')

    assert result.returncode != 0
    assert "2027-01-12" in result.stdout + result.stderr


def test_it_stops_when_a_day_is_missing(tmp_path):
    run(tmp_path, order())
    result = run(tmp_path, order(order_id="S2"), day="2027-01-14")

    assert result.returncode != 0
    assert "2027-01-13" in result.stdout + result.stderr


@pytest.mark.parametrize("change", [{"currency": "USD"}, {"status": "refunded"}])
def test_it_stops_when_something_is_unknown(tmp_path, change):
    result = run(tmp_path, order(), order(order_id="S7", **change))

    assert result.returncode != 0
    assert "S7" in result.stdout + result.stderr


def test_the_old_result_stays(tmp_path):
    run(tmp_path, order())
    before = table(tmp_path, "daily_sales.csv")
    result = run(tmp_path, order(order_id="S7", status="refunded"), day="2027-01-13")

    assert result.returncode != 0
    assert table(tmp_path, "daily_sales.csv") == before
'''

VOUCHER_TEST = '''

def test_a_voucher_makes_the_order_cheaper(tmp_path):
    run(tmp_path, order(voucher={"code": "FAN20", "percent": 20}))

    assert table(tmp_path, "daily_sales.csv")[0]["revenue_eur"] == 8
    assert table(tmp_path, "category_sales.csv")[0]["revenue_eur"] == 8
'''


def change(code: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        assert code.count(old) == 1, old
        code = code.replace(old, new)
    return code


VOUCHERS = change(PLAIN_V2, ("/ rate\n", '* (100 - (order.get("voucher") or {}).get("percent", 0)) / 100 / rate\n'))

WAREHOUSE_V2 = change(
    WAREHOUSE,
    ("unit_price DOUBLE)[])\"\"\")", "unit_price DOUBLE, unit_price_cents DOUBLE)[], percent INTEGER)\"\"\")"),
    ("SELECT ?, order_id, ordered_at, changed_at, status, customer.email, customer.country, currency, items\n",
     "SELECT ?, order_id, ordered_at, changed_at, status, customer.email, coalesce(shipping.country, customer.country), currency, items, 0\n"),
    ("country TEXT)', currency: 'TEXT',", "country TEXT)', currency: 'TEXT', shipping: 'STRUCT(country TEXT)', voucher: 'STRUCT(percent INTEGER)',"),
    ("unit_price DOUBLE)[]'})", "unit_price DOUBLE, unit_price_cents DOUBLE)[]'})"),
    ("item.quantity * item.unit_price / r.per_euro",
     "item.quantity * coalesce(item.unit_price, item.unit_price_cents / 100) * (100 - i.percent) / 100 / r.per_euro"))
WAREHOUSE_VOUCHERS = change(WAREHOUSE_V2, ("currency, items, 0\n", "currency, items, coalesce(voucher.percent, 0)\n"))
