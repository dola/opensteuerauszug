"""An account without activity: an empty transactions export still covers its range."""

import json
from datetime import date
from decimal import Decimal

import pytest

from opensteuerauszug.config.models import SchwabAccountSettings
from opensteuerauszug.importers.schwab.schwab_importer import SchwabImporter
from opensteuerauszug.importers.schwab.transaction_extractor import TransactionExtractor


def _settings():
    return [
        SchwabAccountSettings(
            account_number="1234-5261",
            account_name_alias="brokerage",
            broker_name="schwab",
            canton="ZH",
            full_name="Test User",
        )
    ]


def _empty_export(tmp_path):
    path = tmp_path / "Individual_XXX261_Transactions_20260105-101500.json"
    path.write_text(
        json.dumps(
            {
                "FromDate": "01/01/2024",
                "ToDate": "12/31/2024",
                "TotalTransactionsAmount": "$0.00",
                "BrokerageTransactions": [],
            }
        )
    )
    return path


def _positions(tmp_path):
    path = tmp_path / "fallback_positions.csv"
    path.write_text(
        "Depot,Date,Symbol,Quantity,Currency\n"
        "261,2024-01-01,CASH,0.42,USD\n"
        "261,2025-01-01,CASH,0.42,USD\n"
    )
    return path


def test_an_empty_export_reports_the_range_it_covers(tmp_path):
    extractor = TransactionExtractor(str(_empty_export(tmp_path)))

    assert extractor.extract_transactions() is None
    assert extractor.covered == ("261", (date(2024, 1, 1), date(2024, 12, 31)))


def test_an_account_without_activity_is_imported_from_its_positions(tmp_path):
    importer = SchwabImporter(
        period_from=date(2024, 1, 1),
        period_to=date(2024, 12, 31),
        account_settings_list=_settings(),
    )

    statement = importer.import_files([str(_empty_export(tmp_path)), str(_positions(tmp_path))])

    accounts = statement.listOfBankAccounts.bankAccount
    assert len(accounts) == 1
    assert accounts[0].taxValue is not None
    assert accounts[0].taxValue.balance == Decimal("0.42")


def test_positions_without_any_transactions_export_fail_with_a_suggestion(tmp_path):
    importer = SchwabImporter(
        period_from=date(2024, 1, 1),
        period_to=date(2024, 12, 31),
        account_settings_list=_settings(),
    )

    with pytest.raises(ValueError, match="positions but no transactions export"):
        importer.import_files([str(_positions(tmp_path))])
