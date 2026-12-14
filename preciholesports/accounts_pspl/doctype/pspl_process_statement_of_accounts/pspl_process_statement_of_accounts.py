# Copyright (c) 2023, PSPL and contributors
# For license information, please see license.txt

import copy

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import format_date
from frappe.utils.jinja import validate_template
from frappe.utils.pdf import get_pdf

from preciholesports.accounts_pspl.statement.registry import get_generator

PAGE_BREAK = '<div style="page-break-before: always;"></div>'

VALID_REPORTS = {
	"Supplier": ("General Ledger", "Accounts Payable"),
	"Customer": ("General Ledger", "Accounts Receivable"),
}
PARTY_NAME_FIELD = {"Supplier": "supplier_name", "Customer": "customer_name"}
PARTY_GROUP_FIELD = {"Supplier": "supplier_group", "Customer": "customer_group"}

SIGNATURE_TEMPLATE = (
	"preciholesports/accounts_pspl/doctype/pspl_process_statement_of_accounts/email_signature.html"
)
ACCOUNTS_REPLY_TO = "accounts@preciholesports.com"


class PSPLProcessStatementOfAccounts(Document):
	def validate(self):
		self.validate_report_for_party_type()
		self.set_party_details()

		if not self.subject:
			self.subject = "Statement Of Accounts for {{ party.name }}"
		if not self.body:
			self.body = "Hello {{ party.name }},<br>PFA your Statement Of Accounts from {{ doc.from_date }} to {{ doc.to_date }}."

		validate_template(self.subject)
		validate_template(self.body)

		if not self.parties:
			frappe.throw(_("Parties not selected."))

	def validate_report_for_party_type(self):
		if self.report not in VALID_REPORTS.get(self.party_type, ()):
			frappe.throw(
				_("{0} is not available for {1}.").format(frappe.bold(self.report), frappe.bold(self.party_type))
			)

	def set_party_details(self):
		name_field = PARTY_NAME_FIELD[self.party_type]
		for row in self.parties:
			if row.party_type and row.party_type != self.party_type:
				frappe.throw(_("Row {0}: party type must be {1}.").format(row.idx, self.party_type))
			row.party_type = self.party_type

			values = frappe.get_cached_value(self.party_type, row.party, [name_field, "email_id"])
			if not values:
				frappe.throw(_("Row {0}: {1} is not a valid {2}.").format(row.idx, row.party, self.party_type))
			row.party_name = values[0]
			if not row.primary_email:
				row.primary_email = values[1]


# --- PDF ---------------------------------------------------------------------
def get_report_pdf(doc, consolidated=True):
	statement_dict = {}

	for entry in doc.parties:
		html = get_generator(doc, entry).generate()
		if html:
			statement_dict[entry.party] = html

	if not statement_dict:
		return False
	elif consolidated:
		result = PAGE_BREAK.join(statement_dict.values())
		return get_pdf(result, {"orientation": doc.orientation})
	else:
		for party, statement_html in statement_dict.items():
			statement_dict[party] = get_pdf(statement_html, {"orientation": doc.orientation})
		return statement_dict


# --- Email -------------------------------------------------------------------
def get_recipients_and_cc(party, doc):
	recipients = [row.primary_email for row in doc.parties if row.party == party and row.primary_email]
	cc = [p.user for p in doc.cc_to]
	return recipients, cc


def get_reply_to(doc):
	emails = [p.user for p in doc.cc_to] + [ACCOUNTS_REPLY_TO]
	return ", ".join(emails)


def get_context(party, doc):
	template_doc = copy.deepcopy(doc)
	for table in ("parties", "suppliers"):
		if hasattr(template_doc, table):
			delattr(template_doc, table)
	template_doc.from_date = format_date(template_doc.from_date)
	template_doc.to_date = format_date(template_doc.to_date)
	template_doc.posting_date = format_date(template_doc.posting_date)

	party_doc = frappe.get_doc(doc.party_type, party)
	return {
		"doc": template_doc,
		"party": party_doc,
		"party_type": doc.party_type,
		# keeps old saved templates working, e.g. {{ supplier.name }}
		frappe.scrub(doc.party_type): party_doc,
		"frappe": frappe.utils,
	}


@frappe.whitelist()
def send_emails(document_name, from_scheduler=False):
	doc = frappe.get_doc("PSPL Process Statement Of Accounts", document_name)
	report = get_report_pdf(doc, consolidated=False)

	if not report:
		return False

	sender = frappe.get_value("Email Account", doc.sender, "email_id")
	reply_to = get_reply_to(doc)

	for party, report_pdf in report.items():
		recipients, cc = get_recipients_and_cc(party, doc)
		context = get_context(party, doc)
		subject = frappe.render_template(doc.subject, context)
		message = frappe.render_template(doc.body, context) + frappe.render_template(SIGNATURE_TEMPLATE, context)

		frappe.enqueue(
			queue="short",
			method=frappe.sendmail,
			recipients=recipients,
			sender=sender,
			cc=cc,
			reply_to=reply_to,
			subject=subject,
			message=message,
			now=True,
			reference_doctype="PSPL Process Statement Of Accounts",
			reference_name=document_name,
			attachments=[{"fname": party + ".pdf", "fcontent": report_pdf}],
		)
	return True


# --- Form helpers ------------------------------------------------------------
@frappe.whitelist()
def fetch_parties(party_type, party_group):
	if party_type not in PARTY_GROUP_FIELD:
		frappe.throw(_("Invalid Party Type"))

	return frappe.get_list(
		party_type,
		filters={
			PARTY_GROUP_FIELD[party_type]: party_group,
			"email_id": ["!=", ""],
			"disabled": 0,
		},
		fields=["name", f"{PARTY_NAME_FIELD[party_type]} as party_name", "email_id"],
	)


@frappe.whitelist()
def download_statements(document_name):
	doc = frappe.get_doc("PSPL Process Statement Of Accounts", document_name)
	report = get_report_pdf(doc)
	if report:
		frappe.local.response.filename = doc.name + ".pdf"
		frappe.local.response.filecontent = report
		frappe.local.response.type = "download"
