"""Payment Entry controller: direct vouchers (runs without a database).

Frappe keeps one ``override_doctype_class`` per doctype, so the behaviour is a
mixin composed into the single registered controller.
"""

import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).parents[1]


class ValidationError(Exception):
    pass


class ERPNextPaymentEntry:
    """The few ERPNext controller methods the mixins call through ``super()``."""

    def __init__(self, **values):
        self.calls = []
        self.flags = {}
        self.meta = SimpleNamespace(get_label=lambda fieldname: fieldname, has_field=lambda f: True)
        self.__dict__.update(values)

    def get(self, key, default=None):
        return self.__dict__.get(key, default)

    def set(self, key, value):
        self.__dict__[key] = value

    def get_gl_dict(self, values, item=None):
        return values

    def set_missing_values(self):
        self.calls.append("erpnext")

    def add_party_gl_entries(self, gl_entries):
        self.calls.append("erpnext gl")

    def set_title(self):
        self.calls.append("erpnext title")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _package(name):
    module = ModuleType(name)
    module.__path__ = []
    return module


class PaymentEntryControllerTests(unittest.TestCase):
    def setUp(self):
        frappe = ModuleType("frappe")
        frappe._ = lambda text: text
        frappe.throw = Mock(side_effect=ValidationError)
        frappe.has_permission = Mock(return_value=True)
        frappe.db = SimpleNamespace(
            get_value=Mock(return_value=SimpleNamespace(company="Co", payment_entry=None))
        )
        accounts = {
            "Cash - Co": SimpleNamespace(
                name="Cash - Co", company="Co", is_group=0, account_type="Cash", root_type="Asset"
            ),
            "Rent - Co": SimpleNamespace(
                name="Rent - Co", company="Co", is_group=0, account_type="", root_type="Expense"
            ),
        }
        frappe.get_cached_doc = Mock(side_effect=lambda doctype, name: accounts[name])
        utils = ModuleType("frappe.utils")
        utils.flt = lambda value, precision=None: float(value or 0)
        frappe.utils = utils
        self.frappe = frappe

        payment_entry = ModuleType("erpnext.accounts.doctype.payment_entry.payment_entry")
        payment_entry.PaymentEntry = ERPNextPaymentEntry
        payment_entry.get_account_details = Mock(
            return_value=SimpleNamespace(
                account_currency="BDT", account_type="Cash", account_balance=500
            )
        )
        self.get_account_details = payment_entry.get_account_details

        modules = {
            "frappe": frappe,
            "frappe.utils": utils,
            "erpnext": _package("erpnext"),
            "erpnext.accounts": _package("erpnext.accounts"),
            "erpnext.accounts.doctype": _package("erpnext.accounts.doctype"),
            "erpnext.accounts.doctype.payment_entry": _package(
                "erpnext.accounts.doctype.payment_entry"
            ),
            "erpnext.accounts.doctype.payment_entry.payment_entry": payment_entry,
            "reckon_accounts": _package("reckon_accounts"),
            "reckon_accounts.overrides": _package("reckon_accounts.overrides"),
        }
        with patch.dict(sys.modules, modules):
            overrides = ROOT / "overrides"
            self.direct = _load(
                overrides / "direct_voucher.py", "reckon_accounts.overrides.direct_voucher"
            ).DirectVoucherPaymentMixin
            self.module = _load(
                overrides / "payment_entry.py", "reckon_accounts.overrides.payment_entry"
            )
        self.controller = self.module.PaymentEntry

    def _direct_expense(self, **values):
        defaults = {
            "company": "Co",
            "payment_type": "Pay",
            "custom_voucher_subtype": "Direct Expense",
            "paid_from": "Cash - Co",
            "paid_to": "Rent - Co",
            "paid_amount": 100,
            "received_amount": 100,
            "base_received_amount": 100,
            "transaction_currency": "BDT",
            "transaction_exchange_rate": 1,
            "posting_date": "2026-10-18",
            "cost_center": "Main - Co",
            "party_type": "Supplier",
            "party": "Stale Supplier",
            "references": ["stale"],
        }
        return self.controller(**{**defaults, **values})

    def test_hook_points_at_the_composed_controller(self):
        hooks = (ROOT / "hooks.py").read_text(encoding="utf-8")
        self.assertIn('"Payment Entry": "reckon_accounts.overrides.payment_entry.PaymentEntry"', hooks)

    def test_the_mixin_sits_in_front_of_erpnext(self):
        self.assertEqual(self.controller.__mro__[1:], (self.direct, ERPNextPaymentEntry, object))

    def test_direct_expense_clears_party_and_posts_expense_leg(self):
        entry = self._direct_expense()
        entry.set_missing_values()
        gl_entries = []
        entry.add_party_gl_entries(gl_entries)
        entry.set_title()

        self.assertEqual(entry.calls, [])
        self.assertIsNone(entry.party)
        self.assertIsNone(entry.party_type)
        self.assertEqual(entry.references, [])
        self.assertEqual(entry.paid_to_account_currency, "BDT")
        self.assertEqual(len(gl_entries), 1)
        self.assertEqual(gl_entries[0]["account"], "Rent - Co")
        self.assertEqual(gl_entries[0]["debit"], 100)
        self.assertEqual(gl_entries[0]["against"], "Cash - Co")
        self.assertEqual(entry.title, "Direct Expense - Rent - Co")
        self.frappe.db.get_value.assert_not_called()

    def test_direct_expense_still_rejects_deductions(self):
        entry = self._direct_expense(deductions=[SimpleNamespace(amount=1)])
        with self.assertRaises(ValidationError):
            entry.set_missing_values()

    def test_party_settlement_falls_through_to_erpnext(self):
        entry = self.controller(payment_type="Receive", custom_voucher_subtype="Party Settlement")
        entry.set_missing_values()
        entry.add_party_gl_entries([])
        entry.set_title()

        self.assertEqual(entry.calls, ["erpnext", "erpnext gl", "erpnext title"])

    def test_old_constant_imports_keep_working(self):
        self.assertEqual(
            self.module.DIRECT_SUBTYPES, {"Direct Expense": "Pay", "Direct Income": "Receive"}
        )
        self.assertEqual(self.module.CASH_BANK_TYPES, {"Cash", "Bank"})


if __name__ == "__main__":
    unittest.main()
