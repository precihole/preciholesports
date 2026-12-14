import frappe
from frappe.www.printview import get_letter_head as _get_letter_head

BASE_TEMPLATE = "frappe/www/printview.html"


def get_letter_head(doc):
	return _get_letter_head(doc, 0) if doc.letter_head else None


def get_terms(doc):
	if not doc.terms_and_conditions:
		return None
	return frappe.db.get_value("Terms and Conditions", doc.terms_and_conditions, "terms")


def wrap_in_print_page(body, title):
	# css=() is kept on purpose so the output matches the baseline PDF.
	# It is replaced by get_print_style() in a separate fix commit.
	return frappe.render_template(BASE_TEMPLATE, {"body": body, "css": (), "title": title})