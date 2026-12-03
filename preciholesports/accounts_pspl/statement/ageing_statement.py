# Accounts Receivable / Accounts Payable statements.
# Both reuse ERPNext's own ReceivablePayable reports, so totals match
# what the accounts team sees in the standard AR / AP reports.

import frappe
from frappe.utils import flt

from .base import StatementGenerator

AMOUNT_FIELDS = ("invoiced", "paid", "credit_note", "outstanding")


class ReceivablePayableStatement(StatementGenerator):
	template_path = (
		"preciholesports/accounts_pspl/doctype/pspl_process_statement_of_accounts/"
		"pspl_process_statement_of_accounts_ageing.html"
	)
	report_name = None  # "Accounts Receivable" / "Accounts Payable"
	reference_field = None  # row field shown in the Reference column
	reference_label = None

	def run_report(self, filters):
		raise NotImplementedError

	def build_filters(self):
		doc = self.doc
		return frappe._dict(
			{
				"company": doc.company,
				"finance_book": doc.finance_book if doc.finance_book else None,
				"report_date": doc.posting_date,
				"ageing_based_on": doc.ageing_based_on,
				# older ERPNext versions read range1..4, newer read "range"
				"range1": 30,
				"range2": 60,
				"range3": 90,
				"range4": 120,
				"range": "30, 60, 90, 120",
				"party_type": doc.party_type,
				"party": [self.entry.party],
				"party_account": doc.account if doc.account else None,
				"cost_center": [cc.cost_center_name for cc in doc.cost_center],
				"report_name": self.report_name,
				"presentation_currency": doc.currency,
			}
		)

	def get_data(self, filters):
		result = self.run_report(filters)
		columns, rows = result[0], result[1]
		rows = [r for r in rows if r.get("voucher_no")]
		if not rows:
			return None
		rows.sort(key=lambda r: (str(r.get("posting_date") or ""), r.get("voucher_no")))
		return columns, rows

	def get_context(self, filters, columns, rows):
		context = super().get_context(filters, columns, rows)

		ageing_columns = [
			{"fieldname": c.get("fieldname"), "label": c.get("label")}
			for c in columns
			if isinstance(c, dict) and str(c.get("fieldname", "")).startswith("range")
		]
		total_fields = list(AMOUNT_FIELDS) + [c["fieldname"] for c in ageing_columns]
		totals = {f: sum(flt(r.get(f)) for r in rows) for f in total_fields}

		context.update(
			{
				"report_title": self.report_name,
				"ageing_columns": ageing_columns,
				"totals": totals,
				"reference_field": self.reference_field,
				"reference_label": self.reference_label,
				"currency": self.doc.currency,
			}
		)
		return context


class ARStatement(ReceivablePayableStatement):
	report_name = "Accounts Receivable"
	reference_field = "po_no"
	reference_label = "Customer PO No"

	def run_report(self, filters):
		from erpnext.accounts.report.accounts_receivable.accounts_receivable import execute

		return execute(filters)


class APStatement(ReceivablePayableStatement):
	report_name = "Accounts Payable"
	reference_field = "bill_no"
	reference_label = "Supplier Invoice No"

	def run_report(self, filters):
		from erpnext.accounts.report.accounts_payable.accounts_payable import execute

		return execute(filters)