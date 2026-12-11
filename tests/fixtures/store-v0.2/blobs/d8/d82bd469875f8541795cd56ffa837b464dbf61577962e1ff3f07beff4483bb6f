from ledgerline import db


def test_save_and_list():
    db.save({"id": "in_1", "customer_email": "a@example.com"})
    assert any(i["id"] == "in_1" for i in db.all_invoices())
