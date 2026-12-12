"""Locations. CODE = the directory holding `calppi/`; RESULTS = $CALPPI_RESULTS, else <CODE>/results if it exists, else <CODE>/../../results
(the delivered layout has code/analysis/ next to results/ two levels up)."""
import os

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.environ.get("CALPPI_RESULTS") or (os.path.join(CODE, "results") if os.path.isdir(os.path.join(CODE, "results"))
                                                 else os.path.normpath(os.path.join(CODE, "..", "..", "results")))
DATA_ROOT = os.environ.get("CALPPI_DATA_ROOT") or os.path.join(CODE, "data")  # downloads and cached frozen predictors
