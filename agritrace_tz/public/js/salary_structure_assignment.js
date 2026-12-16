// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Salary Structure Assignment", {
    refresh(frm) {
        if (frm.doc.docstatus !== 1) {
            return;
        }

        frm.remove_custom_button(__("Payroll Entry"), __("Create"));
        set_assignment_payroll_action(frm);
    }
});

async function set_assignment_payroll_action(frm) {
    const assignment_name = frm.doc.name;
    const structure_name = frm.doc.salary_structure;

    try {
        if (!structure_name) {
            add_standard_payroll_action(frm);
            return;
        }

        const result = await frappe.db.get_value(
            "Salary Structure",
            structure_name,
            ["company", "payroll_frequency", "is_active", "docstatus", "currency"]
        );
        const structure = result.message;

        if (!is_current_assignment(frm, assignment_name, structure_name)) {
            return;
        }

        if (
            !structure ||
            structure.docstatus !== 1 ||
            structure.is_active !== "Yes" ||
            !["Daily", "Weekly", "Monthly"].includes(structure.payroll_frequency)
        ) {
            add_standard_payroll_action(frm);
            return;
        }
        if (structure.company !== frm.doc.company) {
            frappe.msgprint({
                title: __("Company Does Not Match"),
                message: __(
                    "The Salary Structure and Salary Structure Assignment must use the same Company."
                ),
                indicator: "red"
            });
            return;
        }

        const farm_worker_result = await frappe.db.get_value(
            "Farm Worker",
            { custom_employee: frm.doc.employee },
            ["name", "payment_type"]
        );
        const farm_worker = farm_worker_result.message;

        if (!is_current_assignment(frm, assignment_name, structure_name)) {
            return;
        }
        const period = get_assignment_payroll_period(
            structure.payroll_frequency,
            frm.doc.from_date,
            frappe.datetime.get_today()
        );
        const current_assignment = await get_assignment_for_period(
            frm.doc.employee,
            period.start_date
        );

        if (!is_current_assignment(frm, assignment_name, structure_name)) {
            return;
        }
        if (!current_assignment || current_assignment.name !== assignment_name) {
            frappe.msgprint({
                title: __("Use the Current Salary Assignment"),
                message: __(
                    "A different Salary Structure Assignment is effective for the suggested payroll period. Open that assignment to start payroll."
                ),
                indicator: "orange"
            });
            return;
        }

        if (
            farm_worker &&
            farm_worker.payment_type !== structure.payroll_frequency
        ) {
            frappe.msgprint({
                title: __("Payroll Frequency Does Not Match"),
                message: __(
                    "This Farm Worker's pay type is {0}, but the Salary Structure is {1}. Correct the assignment before creating payroll.",
                    [farm_worker.payment_type, structure.payroll_frequency]
                ),
                indicator: "red"
            });
            return;
        }

        frm.add_custom_button(
            __("Payroll Entry"),
            () => create_payroll_entry_from_assignment(frm, structure, period),
            __("Create")
        );
        frm.page.set_inner_btn_group_as_primary(__("Create"));
    } catch (error) {
        add_standard_payroll_action(frm);
        frappe.msgprint({
            title: __("Could Not Prepare Payroll Action"),
            message: error.message || __("Unable to check the Salary Structure."),
            indicator: "red"
        });
    }
}

function is_current_assignment(frm, assignment_name, structure_name) {
    return (
        !frm.is_new() &&
        frm.doc.docstatus === 1 &&
        frm.doc.name === assignment_name &&
        frm.doc.salary_structure === structure_name
    );
}

function add_standard_payroll_action(frm) {
    if (frm.doc.docstatus !== 1) {
        return;
    }

    frm.add_custom_button(
        __("Payroll Entry"),
        () => {
            frappe.model.with_doctype("Payroll Entry", () => {
                const doc = frappe.model.get_new_doc("Payroll Entry");
                frappe.set_route("Form", "Payroll Entry", doc.name);
            });
        },
        __("Create")
    );
    frm.page.set_inner_btn_group_as_primary(__("Create"));
}

async function get_assignment_for_period(employee, period_start) {
    const assignments = await frappe.db.get_list(
        "Salary Structure Assignment",
        {
            filters: {
                employee,
                docstatus: 1,
                from_date: ["<=", period_start]
            },
            fields: ["name"],
            order_by: "from_date desc",
            limit: 1
        }
    );
    return assignments[0];
}

async function create_payroll_entry_from_assignment(frm, structure, period) {
    const assignment = frm.doc;
    if (
        assignment.docstatus !== 1 ||
        !assignment.employee ||
        !assignment.company ||
        !assignment.from_date
    ) {
        frappe.msgprint(
            __("The submitted Salary Structure Assignment must include an Employee, Company, and effective date.")
        );
        return;
    }

    try {
        const [company_result, employee_result] = await Promise.all([
            frappe.db.get_value(
                "Company",
                assignment.company,
                [
                    "default_currency",
                    "default_payroll_payable_account",
                    "cost_center"
                ]
            ),
            frappe.db.get_value(
                "Employee",
                assignment.employee,
                ["company", "department", "payroll_cost_center"]
            )
        ]);
        const company = company_result.message || {};
        const employee = employee_result.message || {};

        if (employee.company !== assignment.company) {
            throw new Error(
                __(
                    "The Employee and Salary Structure Assignment must use the same Company."
                )
            );
        }

        const department_result = employee.department
            ? await frappe.db.get_value(
                  "Department",
                  employee.department,
                  "payroll_cost_center"
              )
            : null;
        const current_assignment = await get_assignment_for_period(
            assignment.employee,
            period.start_date
        );
        if (!current_assignment || current_assignment.name !== assignment.name) {
            throw new Error(
                __(
                    "A different Salary Structure Assignment is effective for the suggested payroll period. Open that assignment to start payroll."
                )
            );
        }
        const cost_center =
            (assignment.payroll_cost_centers || []).find(
                (row) => row.cost_center
            )?.cost_center ||
            employee.payroll_cost_center ||
            (department_result &&
                department_result.message &&
                department_result.message.payroll_cost_center) ||
            company.cost_center;
        const payroll_payable_account =
            assignment.payroll_payable_account ||
            company.default_payroll_payable_account;
        const currency =
            assignment.currency || structure.currency || company.default_currency;
        const missing = [];

        if (!currency) {
            missing.push(__("currency"));
        }
        if (!payroll_payable_account) {
            missing.push(__("payroll payable account"));
        }
        if (!cost_center) {
            missing.push(__("cost center"));
        }
        if (missing.length) {
            throw new Error(
                __(
                    "Complete the Salary Structure Assignment or Company defaults first. Missing: {0}.",
                    [missing.join(", ")]
                )
            );
        }

        await frappe.new_doc("Payroll Entry", {
            company: assignment.company,
            currency,
            payroll_payable_account,
            cost_center,
            payroll_frequency: structure.payroll_frequency,
            salary_slip_based_on_timesheet: 0,
            posting_date: frappe.datetime.get_today(),
            start_date: period.start_date,
            end_date: period.end_date
        });

        const payroll_frm = cur_frm;
        if (
            !payroll_frm ||
            payroll_frm.doctype !== "Payroll Entry" ||
            !payroll_frm.is_new()
        ) {
            frappe.throw(__("Could not open a new Payroll Entry."));
        }

        const employee_row = payroll_frm.add_child("employees");
        await frappe.model.set_value(
            employee_row.doctype,
            employee_row.name,
            "employee",
            assignment.employee
        );
        payroll_frm.refresh_field("employees");

        frappe.msgprint({
            title: __("Payroll Entry Prepared"),
            message: __(
                "Employee, company, currency, payable account, cost center, pay frequency, and period were copied from this assignment and its linked records. Review them before saving. Do not click Get Employees; this entry is prepared for this Employee only."
            ),
            indicator: "blue"
        });
    } catch (error) {
        frappe.msgprint({
            title: __("Could Not Create Payroll Entry"),
            message: error.message || __("An unexpected error occurred."),
            indicator: "red"
        });
    }
}

function get_assignment_payroll_period(frequency, assignment_from_date, today) {
    const effective_date = new Date(`${assignment_from_date}T00:00:00Z`);
    const current_date = new Date(`${today}T00:00:00Z`);

    if (frequency === "Daily") {
        const work_date = current_date < effective_date
            ? effective_date
            : current_date;
        const date = work_date.toISOString().slice(0, 10);
        return { start_date: date, end_date: date };
    }

    if (frequency === "Monthly") {
        let year = current_date.getUTCFullYear();
        let month = current_date.getUTCMonth();
        let start = new Date(Date.UTC(year, month, 1));

        if (start < effective_date) {
            month += 1;
            start = new Date(Date.UTC(year, month, 1));
        }

        const end = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0));
        return {
            start_date: start.toISOString().slice(0, 10),
            end_date: end.toISOString().slice(0, 10)
        };
    }

    const days_since_monday = (current_date.getUTCDay() + 6) % 7;
    current_date.setUTCDate(current_date.getUTCDate() - days_since_monday);

    if (current_date < effective_date) {
        current_date.setUTCDate(current_date.getUTCDate() + 7);
    }

    const start_date = current_date.toISOString().slice(0, 10);
    current_date.setUTCDate(current_date.getUTCDate() + 6);
    return {
        start_date,
        end_date: current_date.toISOString().slice(0, 10)
    };
}
