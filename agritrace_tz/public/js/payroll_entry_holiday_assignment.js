// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Payroll Entry", {
    refresh(frm) {
        if (
            frm.doc.docstatus !== 1 &&
            frm.doc.company &&
            frm.doc.start_date &&
            frm.doc.end_date
        ) {
            frm.add_custom_button(
                __("Assign Holiday List"),
                () => show_holiday_assignment_dialog(frm),
                __("Actions")
            );
        }
    }
});

function show_holiday_assignment_dialog(frm) {
    const employees = (frm.doc.employees || [])
        .map((row) => row.employee)
        .filter(Boolean);
    const dialog = new frappe.ui.Dialog({
        title: __("Assign Holiday List"),
        fields: [
            {
                fieldname: "applicable_for",
                label: __("Apply To"),
                fieldtype: "Select",
                options: "Company\nEmployee",
                default: "Company",
                reqd: 1
            },
            {
                fieldname: "company",
                label: __("Company"),
                fieldtype: "Link",
                options: "Company",
                default: frm.doc.company,
                read_only: 1,
                depends_on: "eval:doc.applicable_for == 'Company'"
            },
            {
                fieldname: "employee",
                label: __("Employee"),
                fieldtype: "Link",
                options: "Employee",
                default: employees.length === 1 ? employees[0] : "",
                depends_on: "eval:doc.applicable_for == 'Employee'",
                mandatory_depends_on: "eval:doc.applicable_for == 'Employee'",
                get_query() {
                    return {
                        filters: {
                            name: ["in", employees],
                            company: frm.doc.company
                        }
                    };
                }
            },
            {
                fieldname: "holiday_list",
                label: __("Holiday List"),
                fieldtype: "Link",
                options: "Holiday List",
                reqd: 1,
                description: __(
                    "Choose the approved Holiday List that covers the whole payroll period."
                )
            }
        ],
        primary_action_label: __("Continue"),
        primary_action(values) {
            if (values.applicable_for === "Employee" && !values.employee) {
                frappe.msgprint(__("Select an Employee for this Holiday List Assignment."));
                return;
            }

            if (
                values.applicable_for === "Employee" &&
                !employees.includes(values.employee)
            ) {
                frappe.msgprint(
                    __("Choose an Employee included in this Payroll Entry.")
                );
                return;
            }

            dialog.disable_primary_action();
            prepare_holiday_assignment(frm, values)
                .then((result) => {
                    if (result === "opened") {
                        dialog.hide();
                    }
                })
                .catch((error) => {
                    frappe.msgprint({
                        title: __("Could Not Prepare Holiday Assignment"),
                        message:
                            error.message ||
                            __("An unexpected error occurred."),
                        indicator: "red"
                    });
                })
                .finally(() => dialog.enable_primary_action());
        }
    });

    dialog.show();
}

async function prepare_holiday_assignment(frm, values) {
    const list_result = await frappe.db.get_value(
        "Holiday List",
        values.holiday_list,
        ["from_date", "to_date"]
    );
    const holiday_list = list_result.message;
    if (!holiday_list || !holiday_list.from_date || !holiday_list.to_date) {
        throw new Error(__("The selected Holiday List must have start and end dates."));
    }

    if (
        holiday_list.from_date > frm.doc.start_date ||
        holiday_list.to_date < frm.doc.end_date
    ) {
        throw new Error(
            __(
                "The selected Holiday List must cover the entire payroll period ({0} to {1}).",
                [frm.doc.start_date, frm.doc.end_date]
            )
        );
    }

    const assigned_to =
        values.applicable_for === "Company" ? frm.doc.company : values.employee;
    const existing = await frappe.db.get_list("Holiday List Assignment", {
        filters: {
            assigned_to,
            from_date: holiday_list.from_date,
            docstatus: ["<", 2]
        },
        fields: ["name", "holiday_list", "docstatus"],
        limit: 1
    });

    if (existing.length) {
        if (existing[0].holiday_list !== values.holiday_list) {
            throw new Error(
                __(
                    "{0} already has a Holiday List Assignment from {1}: {2}. Review that record with your HR Manager; this helper will not replace it.",
                    [assigned_to, holiday_list.from_date, existing[0].name]
                )
            );
        }

        frappe.set_route(
            "Form",
            "Holiday List Assignment",
            existing[0].name
        );
        return "opened";
    }

    await frappe.new_doc("Holiday List Assignment", {
        applicable_for: values.applicable_for,
        assigned_to,
        holiday_list: values.holiday_list,
        from_date: holiday_list.from_date
    });

    const assignment_frm = cur_frm;
    if (
        !assignment_frm ||
        assignment_frm.doctype !== "Holiday List Assignment" ||
        !assignment_frm.is_new()
    ) {
        throw new Error(__("Could not open a new Holiday List Assignment."));
    }

    frappe.show_alert({
        message: __(
            "Review and submit this Holiday List Assignment. Then return to the Payroll Entry, refresh it, and retry. The assignment will apply from {0}.",
            [holiday_list.from_date]
        ),
        indicator: "blue"
    });
    return "opened";
}
