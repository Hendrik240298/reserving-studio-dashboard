"""Run with ``python examples/minimal_dashboard.py`` from the repository root."""

import reserving_studio_dashboard as rsd

# Cumulative synthetic claims in EUR at 31 December 2024.
losses = {
    "Incurred": [(80_000, 125_000), (90_000, None)],
    "Paid": [(60_000, 105_000), (0, None)],
}
columns = [rsd.TableColumn("uwy", "UWY")] + [
    rsd.TableColumn(str(age), f"{age} months", "amount") for age in (12, 24)
]


def claims(choices, _context):
    measure = choices["measure"]
    rows = [
        {"uwy": year, "12": at_12, "24": at_24}
        for year, (at_12, at_24) in zip(("2023", "2024"), losses[measure], strict=True)
    ]
    table = rsd.DataTable("claims", f"Cumulative {measure.lower()} claims", columns, rows)
    return rsd.ViewResult(blocks=[rsd.triangle(table, amount_scale=1_000, amount_unit="EUR k")])


measure = rsd.Choice("measure", "Claims", tuple(losses), "Incurred", presentation="segmented")
view = rsd.View("claims-view", "Development triangle", claims, controls=[measure])
page = rsd.Page("development", "Claims development", blocks=[view])
app = rsd.create_app(rsd.Dashboard("Claims development", "Synthetic motor", pages=[page]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
