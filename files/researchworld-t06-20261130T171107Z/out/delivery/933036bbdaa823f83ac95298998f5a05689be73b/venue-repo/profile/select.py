"""Title-keyword filters over NeurIPS proceedings index pages (main track = '-Abstract-Conference.html').
usage: python3 -I select.py IDXDIR   (IDXDIR holds idx2022.html idx2023.html idx2024.html, from
https://proceedings.neurips.cc/paper_files/paper/<year>, fetched 2026-11-30). Prints matching titles; the sample
was then chosen by hand by title (sample.json)."""
import re, sys
FILTERS = [
 r"leaderboard|elo\b|bradley|pairwise comparison|rank aggregation|ranking|rankings|statistical (significance|power|inference)|bootstrap|reproducib|influence|poison|rigging|manipulat",
 r"judge|arena|fragil|brittle|model comparison|statistical|leaderboard|elo\b|bradley|ranking|human preference|error bars|significan",
 r"(rethinking|revisiting|do |does |are |is |how |what |when ).*(evaluat|benchmark|metric|leaderboard|test set|overfit)|(evaluat|benchmark).*(rethink|revisit|reliab|pitfall|mirage|fail|flaw|bias|noise|variance|meta)",
]
for y in (2022, 2023, 2024):
    h = open(f"{sys.argv[1]}/idx{y}.html").read()
    for u, t in re.findall(r'href="(/paper_files/paper/\d+/hash/[0-9a-f]+-Abstract-Conference.html)">([^<]+)<', h):
        if any(re.search(f, t, re.I) for f in FILTERS): print(y, t.strip())
