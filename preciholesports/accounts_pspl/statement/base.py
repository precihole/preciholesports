from abc import ABC, abstractmethod

import frappe

from . import renderer
from .party import get_resolver


class StatementGenerator(ABC):
	template_path = None

	def __init__(self, doc, entry):
		self.doc = doc
		self.entry = entry
		self.party = get_resolver(doc.party_type, entry.party)

	@abstractmethod
	def build_filters(self):
		"""Return the report filters for this party."""

	@abstractmethod
	def get_data(self, filters):
		"""Return (columns, rows), or None when there is nothing to show."""

	def get_context(self, filters, columns, rows):
		return {
			"filters": filters,
			"data": rows,
			"ageing": None,
			"letter_head": renderer.get_letter_head(self.doc),
			"terms_and_conditions": renderer.get_terms(self.doc),
			"party_type": self.doc.party_type,
			"party_label": self.doc.party_type,
			"party_name": self.party.display_name,
			"reference_label": self.party.reference_label,
		}

	def generate(self):
		filters = self.build_filters()
		result = self.get_data(filters)
		if not result:
			return None

		columns, rows = result
		body = frappe.render_template(self.template_path, self.get_context(filters, columns, rows))
		return renderer.wrap_in_print_page(body, "Statement For " + self.party.display_name)