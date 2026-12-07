import pytest

from app.errors import Conflict
from app.services.states import ALLOWED, STATUSES, require


def test_transition_matrix():
    for action, ok in ALLOWED.items():
        for s in STATUSES:
            if s in ok:
                require({"id": 1, "status": s}, action)
            else:
                with pytest.raises(Conflict, match=s):
                    require({"id": 1, "status": s}, action)


def test_message_lists_allowed():
    with pytest.raises(Conflict, match="cần failed hoặc validated"):
        require({"id": 3, "status": "ai_running"}, "run")
