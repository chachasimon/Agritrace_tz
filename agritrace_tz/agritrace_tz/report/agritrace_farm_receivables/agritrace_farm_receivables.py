from agritrace_tz.agritrace_tz.report.farm_party_balances import execute as execute_balance


def execute(filters=None):
    return execute_balance(filters, "Receivable")
