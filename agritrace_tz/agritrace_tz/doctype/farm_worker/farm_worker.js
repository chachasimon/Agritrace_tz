// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Farm Worker", {
    refresh(frm) {
        if (frm.is_new() || frm.doc.status !== "Active") {
            return;
        }

        if (["Daily", "Weekly", "Monthly"].includes(frm.doc.payment_type)) {
            frm.add_custom_button(
                __("Set Up Fixed Pay"),
                () => setup_fixed_pay(frm),
                __("Payroll")
            );
        }

        if (
            frm.doc.payment_type === "Monthly" &&
            !frm.doc.custom_employee
        ) {
            frm.add_custom_button(
                __("Generate Monthly Salary Invoice"),
                () => generate_monthly_salary_invoice(frm),
                __("Payments")
            );
        }
    }
});

async function setup_fixed_pay(frm) {
    if (!frm.doc.custom_employee) {
        frappe.msgprint(
            __("Link this Farm Worker to an HRMS Employee before setting up fixed pay.")
        );
        return;
    }

    try {
        const employee_result = await frappe.db.get_value(
            "Employee",
            frm.doc.custom_employee,
            "company"
        );
        const company = employee_result.message && employee_result.message.company;
        if (!company) {
            frappe.msgprint(
                __("The linked HRMS Employee must have a Company before setting up fixed pay.")
            );
            return;
        }

        await frappe.new_doc("Salary Structure Assignment", {
            employee: frm.doc.custom_employee,
            company,
            from_date: frappe.datetime.get_today()
        });
        frappe.show_alert({
            message: __(
                "Choose a submitted Salary Structure with {0} frequency, enter the agreed fixed wage, and submit the assignment. If no matching structure exists, create it first.",
                [frm.doc.payment_type]
            ),
            indicator: "blue"
        });
    } catch (error) {
        show_payroll_action_error(__("Could Not Open Salary Structure Assignment"), error);
    }
}

function show_payroll_action_error(title, error) {
    frappe.msgprint({
        title,
        message: error.message || __("An unexpected error occurred."),
        indicator: "red"
    });
}

function generate_monthly_salary_invoice(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Generate Monthly Salary Invoice"),
        fields: [
            {
                fieldname: "salary_month",
                label: __("Salary Month"),
                fieldtype: "Date",
                reqd: 1,
                default: frappe.datetime.get_today().slice(0, 7) + "-01"
            }
        ],
        primary_action_label: __("Generate Draft Invoice"),
        primary_action(values) {
            frappe.call({
                method: "agritrace_tz.agritrace_tz.doctype.farm_worker.farm_worker.generate_monthly_salary_invoice",
                args: {
                    worker_name: frm.doc.name,
                    salary_month: values.salary_month
                },
                freeze: true,
                freeze_message: __("Generating Monthly Salary Invoice..."),
                callback(response) {
                    if (!response.exc && response.message) {
                        dialog.hide();
                        frappe.show_alert({
                            message: __(
                                "Draft Purchase Invoice {0} created successfully.",
                                [response.message.name]
                            ),
                            indicator: "green"
                        });
                        frappe.set_route(
                            "Form",
                            "Purchase Invoice",
                            response.message.name
                        );
                    }
                }
            });
        }
    });

    dialog.show();
}
