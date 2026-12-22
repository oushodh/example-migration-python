import csv

from oushodh_migration.cli import run
from oushodh_migration.matching import match_row

NAPA = {"uuid": "u-napa", "brand": "Napa", "strength": "500 mg", "dosage_form": "Tablet", "manufacturer": {"id": 1, "name": "Beximco Pharmaceuticals Ltd."}}
NAPA_EXTEND = {"uuid": "u-ext", "brand": "Napa Extend", "strength": "665 mg", "dosage_form": "Tablet (Extended Release)", "manufacturer": {"id": 1, "name": "Beximco Pharmaceuticals Ltd."}}
SINGLIN_A = {"uuid": "u-a", "brand": "Singlin", "strength": "0.5 mg", "dosage_form": "Tablet", "manufacturer": {"id": 1, "name": "Renata Limited"}}
SINGLIN_B = {**SINGLIN_A, "uuid": "u-b"}
MONAS = {"uuid": "u-monas", "brand": "Monas", "strength": "10 mg", "dosage_form": "Tablet", "manufacturer": {"id": 1, "name": "The ACME Laboratories Ltd."}}
CATALOGUE = [NAPA, NAPA_EXTEND, SINGLIN_A, SINGLIN_B, MONAS]


class FakeClient:
    """Stands in for the SDK. Returns every medicine whose brand starts with the query."""

    def __init__(self, catalogue=CATALOGUE):
        self.catalogue, self.searches = catalogue, []

    def search(self, q, *, limit=10, offset=0):
        self.searches.append(q)
        found = [m for m in self.catalogue if m["brand"].lower().startswith(q.lower())]
        return {"items": found[offset:offset + min(limit, 10)], "total": len(found)}


def row(**kw):
    return {"sku": "1", "brand": "Napa", "strength": "500 mg", "form": "Tab", "maker": "Beximco", "price": "1", **kw}


def test_matched_with_short_form_and_spacing():
    assert match_row(FakeClient(), row(strength="500mg")) == ("matched", ["u-napa"])


def test_review_when_several_fit():
    assert match_row(FakeClient(), row(brand="Singlin", strength="0.5 mg", maker="Renata")) == ("review", ["u-a", "u-b"])


def test_a_fit_past_the_first_ten_rows_is_found_and_paging_stops_after_the_brand():
    syrup = {**NAPA, "uuid": "u-syrup", "dosage_form": "Syrup"}
    client = FakeClient([syrup] * 11 + [NAPA] + [{**NAPA, "brand": "Napa Extra"}] * 30)
    assert match_row(client, row()) == ("matched", ["u-napa"])
    assert len(client.searches) == 2


def test_none_when_form_or_maker_does_not_fit():
    assert match_row(FakeClient(), row(brand="Napa Extend", strength="665 mg"))[0] == "none"
    assert match_row(FakeClient(), row(brand="Monas", strength="10 mg", maker="ACME"))[0] == "none"


def test_none_for_blank_brand():
    assert match_row(FakeClient(), row(brand=""))[0] == "none"


def test_run_writes_columns_and_resumes(tmp_path):
    src, out = tmp_path / "in.csv", tmp_path / "out.csv"
    src.write_text("sku,brand,strength,form,maker,price\n1,Napa,500 mg,Tab,Beximco,1\n2,Singlin,0.5 mg,Tab,Renata,6\n")
    client = FakeClient()
    assert run(client, str(src), str(out)) == {"matched": 1, "review": 1, "none": 0}
    rows = list(csv.DictReader(out.open()))
    assert rows[0]["oushodh_uuid"] == "u-napa" and rows[1]["candidates"] == "u-a u-b"

    client = FakeClient()
    run(client, str(src), str(out))
    assert client.searches == []
