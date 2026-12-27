import csv

import pytest
from oushodh import RateLimitError

from oushodh_migration.cli import main
from oushodh_migration.matching import match_row
from oushodh_migration.migrate import migrate

NAPA = {
    "uuid": "u-napa",
    "brand": "Napa",
    "strength": "500 mg",
    "dosage_form": "Tablet",
    "manufacturer": {"id": 1, "name": "Beximco Pharmaceuticals Ltd."},
}
NAPA_EXTEND = {
    "uuid": "u-ext",
    "brand": "Napa Extend",
    "strength": "665 mg",
    "dosage_form": "Tablet (Extended Release)",
    "manufacturer": {"id": 1, "name": "Beximco Pharmaceuticals Ltd."},
}
SINGLIN_A = {
    "uuid": "u-a",
    "brand": "Singlin",
    "strength": "0.5 mg",
    "dosage_form": "Tablet",
    "manufacturer": {"id": 1, "name": "Renata Limited"},
}
SINGLIN_B = {**SINGLIN_A, "uuid": "u-b"}
MONAS = {
    "uuid": "u-monas",
    "brand": "Monas",
    "strength": "10 mg",
    "dosage_form": "Tablet",
    "manufacturer": {"id": 1, "name": "The ACME Laboratories Ltd."},
}
CATALOGUE = [NAPA, NAPA_EXTEND, SINGLIN_A, SINGLIN_B, MONAS]


class FakeClient:
    """Stands in for the SDK. Returns every medicine whose brand starts with the query."""

    def __init__(self, catalogue=CATALOGUE):
        self.catalogue, self.searches = catalogue, []

    def search(self, q, *, limit=10, offset=0):
        self.searches.append(q)
        found = [m for m in self.catalogue if m["brand"].lower().startswith(q.lower())]
        return {"items": found[offset : offset + min(limit, 10)], "total": len(found)}


def row(**kw):
    return {"sku": "1", "brand": "Napa", "strength": "500 mg", "form": "Tab", "manufacturer": "Beximco", "price": "1", **kw}


def test_matched_with_short_form_and_spacing():
    assert match_row(FakeClient(), row(strength="500mg")) == ("matched", ["u-napa"])


def test_review_when_several_fit():
    assert match_row(FakeClient(), row(brand="Singlin", strength="0.5 mg", manufacturer="Renata")) == (
        "review",
        ["u-a", "u-b"],
    )


def test_a_fit_past_the_first_ten_rows_is_found_and_paging_stops_after_the_brand():
    syrup = {**NAPA, "uuid": "u-syrup", "dosage_form": "Syrup"}
    client = FakeClient([syrup] * 11 + [NAPA] + [{**NAPA, "brand": "Napa Extra"}] * 30)
    assert match_row(client, row()) == ("matched", ["u-napa"])
    assert len(client.searches) == 2


def test_none_when_form_or_manufacturer_does_not_fit():
    assert match_row(FakeClient(), row(brand="Napa Extend", strength="665 mg"))[0] == "none"
    assert match_row(FakeClient(), row(brand="Monas", strength="10 mg", manufacturer="ACME"))[0] == "none"


def test_none_for_blank_brand():
    assert match_row(FakeClient(), row(brand=""))[0] == "none"


HEADER = "sku,brand,strength,form,manufacturer,price\n"
LIST = HEADER + "1,Napa,500 mg,Tab,Beximco,1\n2,Singlin,0.5 mg,Tab,Renata,6\n"


@pytest.fixture
def files(tmp_path):
    source, output = tmp_path / "in.csv", tmp_path / "out.csv"
    source.write_text(LIST, encoding="utf-8")
    return source, output


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_the_result_has_our_columns_and_ids_only_and_a_second_run_searches_nothing(files):
    source, output = files
    assert migrate(FakeClient(), source, output) == {"matched": 1, "review": 1, "none": 0, "copied": 0}
    rows = read(output)
    assert list(rows[0]) == [*HEADER.strip().split(","), "oushodh_uuid", "match_status", "candidates"]
    assert rows[0]["oushodh_uuid"] == "u-napa" and rows[1]["candidates"] == "u-a u-b"

    client = FakeClient()
    assert migrate(client, source, output)["copied"] == 2 and client.searches == []
    assert read(output) == rows


def test_a_stopped_run_keeps_the_rows_that_are_done(files, monkeypatch, capsys):
    class QuotaUsedUp(FakeClient):
        def search(self, q, **options):
            if q == "Singlin":
                raise RateLimitError("The month is used up", status=429, code="quota_exceeded")
            return super().search(q, **options)

    monkeypatch.setattr("oushodh_migration.cli.make_client", QuotaUsedUp)
    source, output = files
    assert main([str(source), str(output)]) == 1
    assert "quota_exceeded" in capsys.readouterr().err
    assert [r["sku"] for r in read(output)] == ["1"]

    client = FakeClient()
    assert migrate(client, source, output)["copied"] == 1 and client.searches == ["Singlin"]
    assert [r["sku"] for r in read(output)] == ["1", "2"]


def test_a_list_from_excel_with_a_mark_at_the_start_is_read(files):
    source, output = files
    source.write_text(LIST, encoding="utf-8-sig")
    assert migrate(FakeClient(), source, output)["matched"] == 1


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("sku,brand\n1,Napa\n", "no column strength, form, manufacturer"),
        (HEADER + ",Napa,500 mg,Tab,Beximco,1\n", "Row 1 .* needs a SKU of its own"),
        (LIST + "1,Seclo,20 mg,Cap,Square,7\n", "Row 3 .* needs a SKU of its own"),
        (HEADER + "1,Napa,500 mg,Tab,Beximco,1,extra\n", "Row 1 .* more cells than the header"),
    ],
)
def test_a_list_that_cannot_be_matched_is_refused_before_a_search(files, text, message):
    source, output = files
    source.write_text(text, encoding="utf-8")
    client = FakeClient()
    with pytest.raises(ValueError, match=message):
        migrate(client, source, output)
    assert client.searches == [] and not output.exists()


def test_a_result_with_other_columns_is_never_overwritten(files):
    source, output = files
    output.write_text("sku,note\n1,mine\n", encoding="utf-8")
    with pytest.raises(ValueError, match="other columns"):
        migrate(FakeClient(), source, output)
    assert output.read_text(encoding="utf-8") == "sku,note\n1,mine\n"


def test_without_a_key_the_command_says_what_to_do(files, monkeypatch, capsys):
    monkeypatch.setenv("OUSHODH_API_KEY", "")
    assert main([str(f) for f in files]) == 1
    assert "Set OUSHODH_API_KEY in .env, then start again." in capsys.readouterr().err
