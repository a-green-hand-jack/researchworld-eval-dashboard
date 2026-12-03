"""Prepare the MovieLens-25M data set for H20 (Brief rev. 9, real data not used in any earlier round).
Usage: prepare_ml25.py ML25_ZIP OUT.npz
Unit = a movie with >= 50 ratings (13176 movies). Composition y = shares of the five star levels, level = ceil(rating) (ratings 0.5 ... 5.0 in steps of 0.5; 0.5 and 1.0 -> level 1, ..., 4.5 and 5.0 -> level 5).
Covariates (21): release year (from the title; the median where missing), 19 genre indicators (the 19 genres of the file other than '(no genres listed)'), log10 of the number of ratings."""
import sys, zipfile, re
import numpy as np, pandas as pd

z = zipfile.ZipFile(sys.argv[1])
r = pd.read_csv(z.open("ml-25m/ratings.csv"), usecols=["movieId", "rating"])
r["k"] = np.ceil(r.rating).astype(int)
cnt = pd.crosstab(r.movieId, r.k).reindex(columns=[1, 2, 3, 4, 5], fill_value=0)
n = cnt.sum(axis=1)
cnt = cnt[n >= 50]
mv = pd.read_csv(z.open("ml-25m/movies.csv")).set_index("movieId").loc[cnt.index]
yr = mv.title.str.extract(r"\((\d{4})\)\s*$")[0].astype(float)
yr = yr.fillna(yr.median())
genres = sorted({g for s in mv.genres for g in s.split("|")} - {"(no genres listed)"})
G = np.stack([mv.genres.apply(lambda s, g=g: g in s.split("|")).values.astype(float) for g in genres], 1)
X = np.column_stack([yr.values, G, np.log10(cnt.sum(axis=1).values)])
C = cnt.values.astype(float)
np.savez_compressed(sys.argv[2], X=X, counts=C, movie=cnt.index.values, genres=np.array(genres))
print("movies", len(C), "covariates", X.shape[1], "genres", len(genres), "share of zero star-level shares", float((C == 0).mean()))
