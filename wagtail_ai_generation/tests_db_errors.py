from django.db.utils import InternalError, ProgrammingError
from django.test import SimpleTestCase

from wagtail_ai_generation.db_errors import format_database_error


class DatabaseErrorFormatTests(SimpleTestCase):
    def test_unwraps_transaction_aborted_to_programming_error(self):
        root = ProgrammingError('column "title_text" of relation "wagtailsearch_indexentry" does not exist')
        wrapped = InternalError("current transaction is aborted, commands ignored until end of transaction block")
        wrapped.__cause__ = root
        message = format_database_error(wrapped)
        self.assertIn("migrate wagtailsearch", message)