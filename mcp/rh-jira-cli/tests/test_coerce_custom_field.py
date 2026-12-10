"""Unit tests for custom field value coercion (single vs multi user pickers)."""

from __future__ import annotations

import unittest
from io import StringIO
from unittest.mock import MagicMock

from jira_cli.commands.edit_issue import _coerce_custom_field_value

_MULTIUSERPICKER = {
    "id": "customfield_10466",
    "name": "Contributors",
    "schema": {
        "type": "array",
        "items": "user",
        "custom": "com.atlassian.jira.plugin.system.customfieldtypes:multiuserpicker",
        "customId": 10466,
    },
}

_USERPICKER = {
    "id": "customfield_10468",
    "name": "Developer",
    "schema": {
        "type": "user",
        "custom": "com.atlassian.jira.plugin.system.customfieldtypes:userpicker",
        "customId": 10468,
    },
}


class TestCoerceCustomFieldValue(unittest.TestCase):
    def setUp(self) -> None:
        self.client = MagicMock()
        self.client.find_user_by_email.side_effect = lambda email: {
            "a@redhat.com": {"accountId": "acc-a"},
            "b@redhat.com": {"accountId": "acc-b"},
        }.get(email)
        self.err = StringIO()

    def test_multiuserpicker_single_email_is_list(self) -> None:
        self.assertEqual(
            _coerce_custom_field_value(
                _MULTIUSERPICKER, "a@redhat.com", client=self.client, err=self.err
            ),
            [{"accountId": "acc-a"}],
        )

    def test_multiuserpicker_comma_emails_is_list(self) -> None:
        self.assertEqual(
            _coerce_custom_field_value(
                _MULTIUSERPICKER,
                "a@redhat.com, b@redhat.com",
                client=self.client,
                err=self.err,
            ),
            [{"accountId": "acc-a"}, {"accountId": "acc-b"}],
        )

    def test_userpicker_stays_single_ref(self) -> None:
        self.assertEqual(
            _coerce_custom_field_value(
                _USERPICKER, "a@redhat.com", client=self.client, err=self.err
            ),
            {"accountId": "acc-a"},
        )

    def test_unknown_field_def_passthrough(self) -> None:
        self.assertEqual(
            _coerce_custom_field_value(None, "plain", client=self.client, err=self.err),
            "plain",
        )


if __name__ == "__main__":
    unittest.main()
