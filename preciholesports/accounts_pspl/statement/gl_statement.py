import frappe

from .base import StatementGenerator

# the form stores the old "Group by ..." labels; the GL report now reads categorize_by
CATEGORIZE_BY = {
	"Group by Voucher": "Categorize by Voucher",
	"Group by Voucher (Consolidated)": "Categorize by Voucher (Consolidated)",
}


class GLStatement(StatementGenerator):
	template_path = (
		"preciholesports/accounts_pspl/doctype/pspl_process_statement_of_accounts/"
		"pspl_process_statement_of_accounts.html"
	)

	def build_filters(self):
		doc = self.doc
		tax_id = self.party.get_tax_id()
		return frappe._dict(
			{
				"from_date": doc.from_date,
				"to_date": doc.to_date,
				"company": doc.company,
				"finance_book": doc.finance_book if doc.finance_book else None,
				"account": [doc.account] if doc.account else None,
				"party_type": doc.party_type,
				"party": [self.entry.party],
				"presentation_currency": doc.currency,
				"group_by": doc.group_by,
				"categorize_by": CATEGORIZE_BY.get(doc.group_by),
				"currency": doc.currency,
				"cost_center": [cc.cost_center_name for cc in doc.cost_center],
				"project": [p.project_name for p in doc.project],
				"show_opening_entries": 0,
				"include_default_book_entries": 0,
				"tax_id": tax_id if tax_id else None,
			}
		)

	def get_data(self, filters):
		from erpnext.accounts.report.general_ledger.general_ledger import execute as get_soa

		col, res = get_soa(filters)

		for x in [0, -2, -1]:
			res[x]["account"] = res[x]["account"].replace("'", "")

		# only opening, total and closing rows -> no transactions in the period
		if len(res) == 3:
			return None

		return col, res
