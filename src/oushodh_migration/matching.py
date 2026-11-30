"""The matching rule: find the Oushodh medicine that fits one row of your stock list."""

# Your own short forms, expanded before comparing.
SHORT_FORMS = {"tab": "tablet", "cap": "capsule", "syp": "syrup", "inj": "injection", "susp": "suspension"}


def squash(text):
    """Lower case, no spaces: "120 mg/5 ml" and "120mg/5ml" compare equal."""
    return "".join((text or "").lower().split())


def squash_form(text):
    text = squash(text).rstrip(".")
    return SHORT_FORMS.get(text, text)


def fits(row, medicine):
    """Brand, strength and dosage form must be equal. The maker only has to start the DGDA name."""
    return (
        squash(medicine.get("brand")) == squash(row["brand"])
        and squash(medicine.get("strength")) == squash(row["strength"])
        and squash(medicine.get("dosage_form")) == squash_form(row["form"])
        and squash(medicine.get("manufacturer")).startswith(squash(row["maker"]))
    )


def match_row(client, row):
    """Return (status, uuids). Never takes a result only because it ranks first."""
    if len(row["brand"].strip()) < 2:
        return "none", []

    found = [m["uuid"] for m in client.search(row["brand"], limit=50)["items"] if fits(row, m)]

    if len(found) == 1:
        return "matched", found
    return ("review", found) if found else ("none", [])
