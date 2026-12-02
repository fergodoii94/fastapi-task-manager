from unittest.mock import Mock

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.schemas import TaskCreate
from src.services import create_task


def test_create_task_rolls_back_when_commit_fails():
    db = Mock(spec=Session)
    db.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        RuntimeError("simulated database constraint failure"),
    )

    with pytest.raises(IntegrityError):
        create_task(db, TaskCreate(title="Will roll back"), user_id=1)

    db.rollback.assert_called_once()
    db.refresh.assert_not_called()
