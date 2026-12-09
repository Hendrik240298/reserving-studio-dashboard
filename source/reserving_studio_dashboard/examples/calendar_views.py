"""Tables and reference curves for the bundled synthetic data."""

from ..blocks import DataTable, Metric, MetricGrid, TableColumn


def prepare_results(data):
    return [
        MetricGrid(
            [
                Metric("Incurred · EUR", data.incurred, "amount"),
                Metric("Selected ultimate · EUR", data.ultimate, "amount"),
                Metric("IBNR · EUR", data.ibnr, "amount"),
                Metric("Selected LR · ultimate GWP basis", data.loss_ratio, "percent"),
            ]
        ),
        DataTable(
            "reserving-results",
            "Reserving results · EUR",
            [
                TableColumn("uwy", "UWY"),
                TableColumn("incurred", "Incurred", "amount"),
                TableColumn("gwp", "GWP at cutoff", "amount"),
                TableColumn("ultimate_gwp", "Ultimate GWP", "amount"),
                TableColumn("ultimate", "Selected loss ultimate", "amount"),
                TableColumn("loss_ratio", "Selected LR", "percent"),
                TableColumn("ibnr", "IBNR", "amount"),
            ],
            data.rows,
        ),
    ]


def _relative(data, measure, index):
    base = data.rows[index][
        "ultimate" if measure == "incurred" else "ultimate_" + measure
    ]
    return tuple(
        None if v is None else v / base
        for v in data.histories[measure].cumulative[index]
    )


def _pooled_reference(data, measure):
    result = []
    for j in range(len(data.development_months)):
        known = [i for i in range(len(data.uwys)) if data.observed_mask[i][j]]
        denominator = sum(
            data.rows[i]["ultimate" if measure == "incurred" else "ultimate_" + measure]
            for i in known
        )
        result.append(
            sum(data.histories[measure].cumulative[i][j] for i in known) / denominator
            if denominator
            else None
        )
    return result


def prepare_triangle_tables(data):
    """Six views over the identical raw-EUR history and observation calendar."""
    columns = [
        TableColumn("uwy", "UWY"),
        *[TableColumn(str(m), str(m), "amount") for m in data.development_months],
    ]
    return {
        (measure, view): DataTable(
            f"{measure.lower()}-{view.lower()}",
            f"{view} {measure} · EUR m",
            columns,
            [
                dict(
                    uwy=year,
                    **{
                        str(m): value
                        for m, value in zip(
                            data.development_months, values, strict=True
                        )
                    },
                )
                for year, values in zip(
                    data.uwys,
                    getattr(data.histories[measure.lower()], view.lower()),
                    strict=True,
                )
            ],
        )
        for measure in ("Incurred", "GWP", "GEP")
        for view in ("Incremental", "Cumulative")
    }
