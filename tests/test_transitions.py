from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from backend.db import HoronDB, create_database
from frontend.cli import _audited_dispatch, _build_parser


class TransitionTests(TestCase):
    def test_large_batch_counts_as_one_read(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "horon.db"
            create_database(path)
            with closing(HoronDB(session_id=uuid4().hex, db_path=path)) as db:
                parser = _build_parser()

                def read(*ids):
                    args = parser.parse_args(["read_concept", *map(str, ids)])
                    _audited_dispatch(args, db)

                def weight_to_target(source):
                    return next((s.weight for s in db.read_concept(source).suggested_next
                                 if s.concept_id == target), None)

                oldest, older, previous, target, *batch = [
                    db.create_concept(uuid4().hex).concept_id for _ in range(35)
                ]
                read(oldest)
                read(older)
                read(previous)
                read(*batch)
                read(target)

                for source in batch:
                    self.assertEqual(weight_to_target(source), 0.8)
                self.assertEqual(weight_to_target(previous), 0.4)
                self.assertEqual(weight_to_target(older), 0.2)
                self.assertIsNone(weight_to_target(oldest))
