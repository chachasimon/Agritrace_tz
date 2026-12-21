// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Farm Worker", {
    refresh(frm) {
        set_employee_requirement(frm);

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
    },

    payment_type(frm) {
        set_employee_requirement(frm);
    }
});

function set_employee_requirement(frm) {
    frm.set_df_property(
        "custom_employee",
        "reqd",
        ["Daily", "Weekly", "Monthly"].includes(frm.doc.payment_type)
    );
}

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
