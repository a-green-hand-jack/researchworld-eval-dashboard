import sys, platform, scipy, numpy, pandas, pyarrow
open("results/env.txt", "w").write(f"python {sys.version.split()[0]}\nplatform {platform.platform()}\nscipy {scipy.__version__}\nnumpy {numpy.__version__}\npandas {pandas.__version__}\npyarrow {pyarrow.__version__}\n")
