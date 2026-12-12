"""Second real composition set (interior mass): LDA topic proportions of the second half of a 20 Newsgroups post,
predicted from the first half.  python code/scripts/prep_topics.py --K 10  -> $COMP_DATA/topics/X_K10.npy, Y_K10.npy
Protocol (all fixed here, none tuned on conformal outputs): posts with >= 120 whitespace tokens (headers/footers/quotes
removed by scikit-learn); 30 % random posts form the LDA corpus (LDA fit on both halves of these posts only, so that the
target map is a fixed function of an independent corpus); the other 70 % are the regression set: x = 100-d truncated SVD
of the TF-IDF of the first half (fit on the LDA-corpus first halves), y = LDA topic proportions (K topics) of the second half."""
import argparse, os, numpy as np
from sklearn.datasets import fetch_20newsgroups
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.decomposition import LatentDirichletAllocation, TruncatedSVD

ap = argparse.ArgumentParser()
ap.add_argument("--K", type=int, default=10)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--prior", type=float, default=1.0, help="LDA doc-topic Dirichlet prior (1.0 keeps topic proportions off the boundary)")
a = ap.parse_args()
DATA = os.environ.get("COMP_DATA", "/hutian/data")
os.makedirs(f"{DATA}/topics", exist_ok=True)
d = fetch_20newsgroups(subset="all", remove=("headers", "footers", "quotes"), data_home=f"{DATA}/topics/sk")
docs = [t.split() for t in d.data]
keep = [i for i, t in enumerate(docs) if len(t) >= 120]
halves = [(" ".join(docs[i][: len(docs[i]) // 2]), " ".join(docs[i][len(docs[i]) // 2:])) for i in keep]
rng = np.random.default_rng(a.seed)
perm = rng.permutation(len(keep))
n_lda = int(0.3 * len(keep))
lda_idx, reg_idx = perm[:n_lda], perm[n_lda:]
first = [h[0] for h in halves]; second = [h[1] for h in halves]
cv = CountVectorizer(max_features=5000, stop_words="english", min_df=5, max_df=0.5).fit([first[i] for i in lda_idx] + [second[i] for i in lda_idx])
lda = LatentDirichletAllocation(n_components=a.K, doc_topic_prior=a.prior, random_state=a.seed, learning_method="batch", max_iter=30)
lda.fit(cv.transform([first[i] for i in lda_idx] + [second[i] for i in lda_idx]))
Y = lda.transform(cv.transform([second[i] for i in reg_idx]))
tf = TfidfVectorizer(max_features=20000, stop_words="english", min_df=3, sublinear_tf=True).fit([first[i] for i in lda_idx])
svd = TruncatedSVD(100, random_state=a.seed).fit(tf.transform([first[i] for i in lda_idx]))
X = svd.transform(tf.transform([first[i] for i in reg_idx]))
Y = np.clip(Y, 1e-12, None); Y /= Y.sum(1, keepdims=True)
np.save(f"{DATA}/topics/X_K{a.K}.npy", X); np.save(f"{DATA}/topics/Y_K{a.K}.npy", Y)
print("posts kept", len(keep), "regression set", len(reg_idx), "K", a.K)
print("mean y", Y.mean(0).round(3), "median min(y)", np.median(Y.min(1)), "frac min(y)<1e-2", (Y.min(1) < 1e-2).mean(), "frac max(y)>0.9", (Y.max(1) > 0.9).mean())
