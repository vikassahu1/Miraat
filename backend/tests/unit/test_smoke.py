import importlib


def test_scoring_module_loads():
    module = importlib.import_module("core_logic.Assessment.test_inference")

    assert module.get_inference
