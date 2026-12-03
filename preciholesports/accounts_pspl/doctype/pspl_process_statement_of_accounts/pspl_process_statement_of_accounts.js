// Copyright (c) 2023, preciholesports and contributors
// For license information, please see license.txt

const PSPL_REPORTS = {
	Supplier: ["General Ledger", "Accounts Payable"],
	Customer: ["General Ledger", "Accounts Receivable"],
};
const PSPL_SOA_PATH =
	"preciholesports.accounts_pspl.doctype.pspl_process_statement_of_accounts.pspl_process_statement_of_accounts";

frappe.ui.form.on("PSPL Process Statement Of Accounts", {
	onload: function (frm) {
		frm.set_query("currency", function () {
			return { filters: { enabled: 1 } };
		});
		frm.set_query("supplier_group", function () {
			return { filters: { is_group: 0 } };
		});
		frm.set_query("customer_group", function () {
			return { filters: { is_group: 0 } };
		});
		frm.set_query("account", function () {
			const filters = { company: frm.doc.company };
			if (frm.doc.report === "Accounts Receivable") filters.account_type = "Receivable";
			if (frm.doc.report === "Accounts Payable") filters.account_type = "Payable";
			return { filters: filters };
		});
		if (frm.doc.__islocal) {
			frm.set_value("from_date", frappe.datetime.add_months(frappe.datetime.get_today(), -1));
			frm.set_value("to_date", frappe.datetime.get_today());
			frm.set_value("posting_date", frappe.datetime.get_today());
		}
	},

	refresh: function (frm) {
		frm.trigger("set_report_options");

		if (!frm.doc.__islocal) {
			frm.add_custom_button(__("Send Emails"), function () {
				if (frm.is_dirty()) frappe.throw(__("Please save before proceeding."));
				frappe.confirm(
					__("Are you sure to send this mail?"),
					() => {
						frappe.call({
							method: PSPL_SOA_PATH + ".send_emails",
							args: { document_name: frm.doc.name },
							callback: function (r) {
								if (r && r.message) {
									frappe.show_alert({ message: __("Emails Queued"), indicator: "blue" });
								} else {
									frappe.msgprint(__("No Records for these settings."));
								}
							},
						});
					},
					() => {}
				);
			});

			frm.add_custom_button(__("Download"), function () {
				if (frm.is_dirty()) frappe.throw(__("Please save before proceeding."));
				const url = frappe.urllib.get_full_url(
					"/api/method/" +
						PSPL_SOA_PATH +
						".download_statements?document_name=" +
						encodeURIComponent(frm.doc.name)
				);
				$.ajax({
					url: url,
					type: "GET",
					success: function (result) {
						if (jQuery.isEmptyObject(result)) {
							frappe.msgprint(__("No Records for these settings."));
						} else {
							window.location = url;
						}
					},
				});
			});
		}
	},

	party_type: function (frm) {
		frm.clear_table("parties");
		frm.refresh_field("parties");
		frm.set_value("supplier_group", "");
		frm.set_value("customer_group", "");
		frm.trigger("set_report_options");
		frm.set_value("account", "");
	},

	set_report_options: function (frm) {
		const options = PSPL_REPORTS[frm.doc.party_type] || ["General Ledger"];
		frm.set_df_property("report", "options", options.join("\n"));
		if (frm.doc.report && !options.includes(frm.doc.report)) {
			frm.set_value("report", "General Ledger");
		}
	},

	fetch_parties: function (frm) {
		const group_field = frm.doc.party_type === "Customer" ? "customer_group" : "supplier_group";
		const group = frm.doc[group_field];
		if (!group) {
			frappe.throw(__("Please select {0}.", [__(frm.doc.party_type + " Group")]));
		}
		frappe
			.call({
				method: PSPL_SOA_PATH + ".fetch_parties",
				args: { party_type: frm.doc.party_type, party_group: group },
			})
			.then((r) => {
				if (!(r.message && r.message.length)) {
					frappe.throw(__("No {0} with an email found in this group.", [__(frm.doc.party_type)]));
				}
				frm.clear_table("parties");
				r.message.forEach((p) => {
					frm.add_child("parties", {
						party_type: frm.doc.party_type,
						party: p.name,
						party_name: p.party_name,
						primary_email: p.email_id,
					});
				});
				frm.refresh_field("parties");
			});
	},
});

frappe.ui.form.on("PSPL Statement Party", {
	parties_add: function (frm, cdt, cdn) {
		frappe.model.set_value(cdt, cdn, "party_type", frm.doc.party_type);
	},
	party: function (frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.party) return;
		const name_field = frm.doc.party_type === "Customer" ? "customer_name" : "supplier_name";
		frappe.db.get_value(frm.doc.party_type, row.party, [name_field, "email_id"]).then((r) => {
			const d = r.message || {};
			frappe.model.set_value(cdt, cdn, {
				party_name: d[name_field],
				primary_email: d.email_id,
			});
		});
	},
});