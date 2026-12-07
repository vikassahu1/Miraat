import tempfile
from pathlib import Path
from unittest import mock

import pytest
from cryptography.fernet import Fernet

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def backend_main():
    """Imports main with no real database, keys or BART download."""
    env = {
        "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/test.db",
        "SECRET_KEY": "test-secret",
        "ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "GOOGLE_API_KEY": "unused",
    }
    with pytest.MonkeyPatch.context() as patch:
        for name, value in env.items():
            patch.setenv(name, value)
        # Templates are resolved relative to the working directory.
        patch.chdir(BACKEND_DIR)
        patch.syspath_prepend(str(BACKEND_DIR))
        with mock.patch("transformers.pipeline"):
            import main
        yield main
