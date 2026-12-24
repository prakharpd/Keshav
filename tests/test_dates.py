"""A date in an answer must come from the pages (the "June 28, 2026" bug)."""

import unittest

from backend.agent.date_check import find_dates, hide_dates, unsupported_dates

PAGE = "Claude Opus 5.6 was released by Anthropic on December 21, 2026. Claude Haiku 5.5 came on 7 October 2026."


class TestFindDates(unittest.TestCase):
    def test_the_common_ways_to_write_a_date(self):
        text = "June 28, 2026 and 21 Dec 2026 and 2026-12-21 and October 2026 and in 1999"
        found = [(d.year, d.month, d.day) for d in find_dates(text)]
        self.assertEqual(found, [(2026, 6, 28), (2026, 12, 21), (2026, 12, 21), (2026, 10, None), (1999, None, None)])

    def test_a_date_is_not_counted_twice(self):
        self.assertEqual(len(find_dates("December 21, 2026")), 1)


class TestUnsupportedDates(unittest.TestCase):
    def test_a_date_from_the_page_is_fine_in_any_format(self):
        self.assertEqual(unsupported_dates("It came out on 21 December 2026.", PAGE), [])

    def test_a_made_up_date_is_found(self):
        bad = unsupported_dates("Released on June 28, 2026.", PAGE)
        self.assertEqual([d.text for d in bad], ["June 28, 2026"])

    def test_a_month_or_year_the_page_has_is_fine(self):
        self.assertEqual(unsupported_dates("Out in December 2026, so in 2026.", PAGE), [])

    def test_the_wrong_day_in_the_right_month_is_found(self):
        self.assertEqual(len(unsupported_dates("Released on December 22, 2026.", PAGE)), 1)

    def test_years_from_the_question_and_today_are_fine(self):
        self.assertEqual(unsupported_dates("In 2030 as of 23 December 2026.", PAGE, "what about 2030", "23 December 2026"), [])

    def test_a_made_up_date_is_replaced_by_a_note(self):
        bad = unsupported_dates("Opus 5.6 came on June 28, 2026.", PAGE)
        self.assertEqual(hide_dates("Opus 5.6 came on June 28, 2026.", bad), "Opus 5.6 came on (date not found in the pages).")


def row(name, maker, date):
    """One row of a release list, laid out like the real page of the bug."""
    return f"{name}\nFlagship\n{maker} · {name.lower()}\n{name} was released by {maker} on {date} and added to the list on {date}.\nPricing, providers & uptime\n"


LIST = (
    row("Lyria 4", "Google", "December 15, 2026")
    + row("Mistral 5 Nano", "Mistral", "December 17, 2026")
    + row("Claude Opus 5.6", "Anthropic", "December 21, 2026")
    + row("DeepSeek V4.1 Flash", "DeepSeek", "December 22, 2026")
)


class TestDateBelongsToTheName(unittest.TestCase):
    """The real bug: a date that is on the page, but in another row of the list."""

    def test_the_date_of_the_right_row_is_fine(self):
        self.assertEqual(unsupported_dates("Claude Opus 5.6 was released on December 21, 2026.", LIST), [])

    def test_the_date_of_another_row_is_found(self):
        bad = unsupported_dates("Claude Opus 5.6 was released on December 15, 2026.", LIST)
        self.assertEqual([d.text for d in bad], ["December 15, 2026"])

    def test_a_sentence_with_two_dates_checks_both(self):
        text = "Claude Opus 5.6 was released on December 21, 2026 and added on December 17, 2026."
        self.assertEqual([d.text for d in unsupported_dates(text, LIST)], ["December 17, 2026"])

    def test_a_sentence_without_names_is_not_checked_by_name(self):
        self.assertEqual(unsupported_dates("It came out in December 2026.", LIST), [])


if __name__ == "__main__":
    unittest.main()
