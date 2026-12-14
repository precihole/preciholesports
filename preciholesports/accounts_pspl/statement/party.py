# Party master lookups for statements.
# On this site the party ID (name) is the readable name, and the
# supplier_name / customer_name fields hold short codes (e.g. SA027, CA01).

import frappe


class PartyResolver:
	party_type = None
	code_field = None
	reference_label = "Reference No"

	def __init__(self, party):
		self.party = party

	@property
	def display_name(self):
		return self.party

	@property
	def code(self):
		return frappe.get_cached_value(self.party_type, self.party, self.code_field)

	def get_tax_id(self):
		return frappe.get_cached_value(self.party_type, self.party, "tax_id")

	def get_doc(self):
		return frappe.get_doc(self.party_type, self.party)


class SupplierResolver(PartyResolver):
	party_type = "Supplier"
	code_field = "supplier_name"
	reference_label = "Supplier Invoice No"


class CustomerResolver(PartyResolver):
	party_type = "Customer"
	code_field = "customer_name"
	reference_label = "Reference No"


RESOLVERS = {
	"Supplier": SupplierResolver,
	"Customer": CustomerResolver,
}


def get_resolver(party_type, party):
	return RESOLVERS[party_type](party)