frappe.ui.form.on("Farm Worker Payroll Adjustment", {
    setup(frm) {
        frm.set_query("worker", () => ({
            filters: {
                payment_type: ["in", ["Weekly", "Monthly"]],
                status: "Active"
            }
        }));

        frm.set_query("salary_component", () => ({
            filters: {
                name: "Farm Wage Adjustment",
                type: "Deduction",
                disabled: 0,
                is_income_tax_component: 0,
                variable_based_on_taxable_salary: 0,
                statistical_component: 0,
                do_not_include_in_total: 0
            }
        }));
    },

    refresh(frm) {
        if (frm.doc.docstatus === 0) {
            frm.set_intro(
                __("Enter the agreed adjustment amount and reason. Approval creates one HRMS Additional Salary deduction for this payroll period.")
            );
        }
    }
});
