import unittest

from services.queue_services.memory_queue import MemoryQueue


class TestMemoryQueue(unittest.TestCase):
    def test_delete_entries_returns_matching_entries(self):
        queue = MemoryQueue()
        first = {'id': 1, 'kind': 'delete'}
        retained = {'id': 2, 'kind': 'keep'}
        second = {'id': 3, 'kind': 'delete'}
        for entry in (first, retained, second):
            queue.enqueue(entry)

        deleted_entries = queue.deleteEntries({'kind': 'delete'})

        self.assertEqual(deleted_entries, [first, second])
        self.assertEqual(queue.entries(), [retained])

    def test_delete_entries_returns_empty_list_when_nothing_matches(self):
        queue = MemoryQueue()
        queue.enqueue({'kind': 'keep'})

        self.assertEqual(queue.deleteEntries({'kind': 'delete'}), [])

    def test_delete_entries_returns_empty_list_for_empty_queue(self):
        queue = MemoryQueue()

        self.assertEqual(queue.deleteEntries({'kind': 'delete'}), [])