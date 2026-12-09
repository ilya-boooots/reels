"""Scenario arithmetic, independent of graphic code. All projections are conditional."""
DAYS_PER_YEAR = 365
ANNUAL_RATE = .12


def contribution(day):
    if day < 1:
        raise ValueError('Days are numbered from 1')
    return 500 + 2 * (day - 1)


def own_total(day):
    return day * (day + 499)


def projection(years):
    balance = 0.0
    result = [0.0]
    for day in range(1, int(years * DAYS_PER_YEAR) + 1):
        balance = (balance + contribution(day)) * (1 + ANNUAL_RATE / DAYS_PER_YEAR)
        result.append(balance)
    return result


def scenario_data():
    series = projection(10)
    return {
        'data_status': 'scenario_illustration',
        'annual_rate': ANNUAL_RATE,
        'days_per_year': DAYS_PER_YEAR,
        'capitalization': 'daily, nominal annual rate / 365',
        'deposit_timing': 'start_of_day',
        'taxes_and_fees': 'excluded',
        'rate_assumption': 'constant for the entire horizon; not guaranteed',
        'five_year_balance_rub': round(series[1825], 2),
        'ten_year_balance_rub': round(series[3650], 2),
        'five_year_own_contributions_rub': own_total(1825),
        'ten_year_own_contributions_rub': own_total(3650),
        'fifth_year_first_30_days_rub': sum(contribution(i) for i in range(1461,1491)),
        'day_one_capital_rub': 500,
        'illustrative_daily_interest_rub': 500 * ANNUAL_RATE / DAYS_PER_YEAR,
        'remaining_to_goal_rub': 1000000 - 500,
    }
