# Phase 3: move old supplier rows of PSPL Process Statement Of Accounts
# into the generic PSPL Statement Party table, and set party_type/report.
# Safe to run more than once: records that already have party rows are skipped.

import frappe
from frappe.utils import now

PARENT = "PSPL Process Statement Of Accounts"
OLD_CHILD = "Process Statement Of Accounts Supplier"
NEW_CHILD = "PSPL Statement Party"


def execute():
	frappe.reload_doc("accounts_pspl", "doctype", "pspl_statement_party")
	frappe.reload_doc("accounts_pspl", "doctype", "pspl_process_statement_of_accounts")

	set_parent_defaults()
	copied, skipped = copy_supplier_rows()
	print(f"SOA patch: {copied} supplier rows copied, {skipped} records skipped (already migrated)")


def set_parent_defaults():
	frappe.db.sql(f"UPDATE `tab{PARENT}` SET party_type = 'Supplier' WHERE IFNULL(party_type, '') = ''")
	frappe.db.sql(f"UPDATE `tab{PARENT}` SET report = 'General Ledger' WHERE IFNULL(report, '') = ''")
	frappe.db.sql(f"UPDATE `tab{PARENT}` SET ageing_based_on = 'Due Date' WHERE IFNULL(ageing_based_on, '') = ''")


def copy_supplier_rows():
	already_done = set(
		frappe.db.sql_list(f"SELECT DISTINCT parent FROM `tab{NEW_CHILD}` WHERE parenttype = %s", PARENT)
	)

	old_rows = frappe.db.sql(
		f"""
		SELECT parent, idx, supplier, primary_email
		FROM `tab{OLD_CHILD}`
		WHERE parenttype = %s AND parentfield = 'suppliers'
		ORDER BY parent, idx
		""",
		PARENT,
		as_dict=True,
	)

	copied = 0
	skipped_parents = set()
	timestamp = now()

	for r in old_rows:
		if r.parent in already_done:
			skipped_parents.add(r.parent)
			continue

		row = frappe.get_doc(
			{
				"doctype": NEW_CHILD,
				"parent": r.parent,
				"parenttype": PARENT,
				"parentfield": "parties",
				"idx": r.idx,
				"party_type": "Supplier",
				"party": r.supplier,
				"party_name": frappe.db.get_value("Supplier", r.supplier, "supplier_name") or r.supplier,
				"primary_email": r.primary_email,
			}
		)
		row.owner = row.modified_by = "Administrator"
		row.creation = row.modified = timestamp
		row.db_insert()
		copied += 1

	return copied, len(skipped_parents)
