
from __future__ import annotations
from infra.repository import Repository

LOCATION_PREFIX = {
    'PLZEN': 'PZ',
    'OBERDING': 'GO',
    'ITALY': 'IT',
    'PRESOV': 'PR',
    'FRANCE': 'FR',
}

def resolve_prefix(location: str) -> str:
    if not location:
        return 'UNK'
    key = location.strip().upper()
    return LOCATION_PREFIX.get(key, 'UNK')

def generate_code(repo: Repository, location: str) -> str:
    prefix = resolve_prefix(location)
    num = repo.next_code_number(prefix) + 1
    return f"{prefix}-{num:03d}"
