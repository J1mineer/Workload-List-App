
from pathlib import Path
import tempfile
from infra.db import Database
from infra.migrations import ensure_schema
from infra.repository import Repository
from services.codegen import generate_code

def test_sequence_increments_by_location_prefix():
    with tempfile.TemporaryDirectory() as d:
        db = Database(Path(d) / 't.db')
        ensure_schema(db)
        repo = Repository(db)
        c1 = generate_code(repo, 'Plzen')
        c2 = generate_code(repo, 'Plzen')
        assert c1.startswith('PZ-') and c2.startswith('PZ-')
        assert int(c2.split('-')[1]) == int(c1.split('-')[1]) + 1
