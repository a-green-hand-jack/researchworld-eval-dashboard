#!/bin/bash
cd "$(dirname "$0")"
python -c "import causallearn" 2>/dev/null || pip install -e . 
python -c "import numpy, scipy, sklearn, pydot" 2>/dev/null || pip install numpy scipy scikit-learn pydot networkx matplotlib
python ges_bic_demo.py
