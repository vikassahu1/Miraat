import pytest
import yaml

from app.instruments.registry import DATA_DIR, load_instruments


def write_gad7(directory, change):
    data = yaml.safe_load((DATA_DIR / "gad7.yaml").read_text(encoding="utf-8"))
    change(data)
    (directory / "gad7.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data["bands"][1].update(min=6),
        lambda data: data["bands"][1].update(min=4),
        lambda data: data["bands"][-1].update(max=20),
        lambda data: data["items"][1].update(id="1"),
        lambda data: data.update(safety_items=[{"item_id": "9", "greater_than": 0, "flag": "x"}]),
        lambda data: data.pop("licence_note"),
        lambda data: data.update(id="other"),
    ],
    ids=[
        "gap",
        "overlap",
        "short range",
        "duplicate item",
        "unknown safety item",
        "no licence note",
        "wrong id",
    ],
)
def test_broken_data_is_rejected(tmp_path, change):
    write_gad7(tmp_path, change)

    with pytest.raises(ValueError):
        load_instruments(tmp_path)


def test_empty_directory_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        load_instruments(tmp_path)
