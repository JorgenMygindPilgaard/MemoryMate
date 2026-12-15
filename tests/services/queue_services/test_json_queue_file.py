import tempfile
import unittest
from pathlib import Path

from services.queue_services.json_queue_file import JsonQueueFile


class TestJsonQueueFile(unittest.TestCase):
    def test_delete_entries_returns_matching_uncommitted_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = JsonQueueFile(str(Path(directory) / 'queue.jsonl'))
            committed = {'id': 1, 'kind': 'delete'}
            retained = {'id': 2, 'kind': 'keep'}
            deleted = {'id': 3, 'kind': 'delete'}
            for entry in (committed, retained, deleted):
                queue.enqueue(entry)
            queue.dequeue_commit()

            deleted_entries = queue.deleteEntries({'kind': 'delete'})

            self.assertEqual(deleted_entries, [deleted])
            self.assertEqual(queue.entries(), [retained])

    def test_delete_entries_returns_empty_list_when_nothing_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = JsonQueueFile(str(Path(directory) / 'queue.jsonl'))
            queue.enqueue({'kind': 'keep'})

            self.assertEqual(queue.deleteEntries({'kind': 'delete'}), [])

    def test_delete_entries_returns_empty_list_for_empty_queue(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = JsonQueueFile(str(Path(directory) / 'queue.jsonl'))

            self.assertEqual(queue.deleteEntries({'kind': 'delete'}), [])