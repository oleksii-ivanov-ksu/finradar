import finradar_core
from finradar_core import data, filings, pipeline, portfolio


def test_package_exports():
    assert finradar_core.__version__
    assert (
        filings.SECFilingParser
        and pipeline.SingleStageGenerator
        and portfolio.tilt_weights
        and data.FMPClient
    )
