import frappe
from frappe import _

from .ageing_statement import APStatement, ARStatement
from .gl_statement import GLStatement

# (party_type, report) -> generator class
REGISTRY = {
	("Supplier", "General Ledger"): GLStatement,
	("Customer", "General Ledger"): GLStatement,
	("Customer", "Accounts Receivable"): ARStatement,
	("Supplier", "Accounts Payable"): APStatement,
}


def get_generator(doc, entry):
	generator_class = REGISTRY.get((doc.party_type, doc.report))
	if not generator_class:
		frappe.throw(
			_("{0} for {1} is not available yet.").format(frappe.bold(doc.report), frappe.bold(doc.party_type))
		)
	return generator_class(doc, entry)