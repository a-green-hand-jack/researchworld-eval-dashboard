"""Select the accepted-paper corpus from PMLR index pages (ICML 2024 = v235, ICML 2025 = v267).

Topical sample: titles matched by hand-listed fragments (TOPICAL below) after the exclusion rule.
Random sample: RANDOM_N papers of v267 (seed 0), excluding the same titles.
Exclusion rule: any title containing 'leaderboard' or 'voting-based', or starting 'Position:' (other call), is not read at all, so the sample
cannot contain work on the objective's reserved subject.
Usage: python3 -I select_corpus.py INDEX_DIR OUT.tsv   (INDEX_DIR holds v235.html, v267.html)
"""
import html, random, re, sys

TOPICAL = {
    'v267': ['Selective Preference Aggregation', 'Ranking with Multiple Oracles', 'How Much Can We Forget about Data Contamination',
             'AutoEval Done Right', 'Unbiased Evaluation of Large Language Models from a Causal', 'Active Evaluation Acquisition',
             'Generative Social Choice: The Next Generation', 'No Metric to Rule Them All', 'Computing Voting Rules with Improvement Feedback',
             'Overestimation in LLM Evaluation', 'Copilot Arena', 'Collaborative Mean Estimation Among Heterogeneous Strategic Agents',
             'Pareto-Optimal Fronts for Benchmarking Symbolic Regression', 'Two Tickets are Better than One'],
    'v235': ['Chatbot Arena: An Open Platform', 'tinyBenchmarks', 'Active Ranking and Matchmaking', 'Dynamic Evaluation of Large Language Models by Meta Probing',
             'Stability and Multigroup Fairness in Ranking', 'Classification Under Strategic Self-Selection', 'One-Shot Strategic Classification'],
}
RANDOM_N = 30
EXCLUDE = re.compile(r'leaderboard|voting-based|^position:', re.I)

def index(path):
    t = open(path).read()
    out = []
    for b in t.split('<div class="paper">')[1:]:
        ti = re.search(r'<p class="title">(.*?)</p>', b, re.S)
        pdf = re.search(r'href="([^"]*\.pdf)"', b)
        if ti and pdf:
            out.append((html.unescape(re.sub('<.*?>', '', ti.group(1))).strip(), pdf.group(1)))
    return out

def main(idx_dir, out):
    rows = []
    rng = random.Random(0)
    for v in ['v235', 'v267']:
        papers = [p for p in index(f'{idx_dir}/{v}.html') if not EXCLUDE.search(p[0])]
        for frag in TOPICAL[v]:
            hit = [p for p in papers if frag.lower() in p[0].lower()]
            assert len(hit) == 1, (frag, hit)
            rows.append(('topical', v, hit[0][0], hit[0][1]))
        if v == 'v267':
            pool = [p for p in papers if not any(f.lower() in p[0].lower() for f in TOPICAL[v])]
            for p in rng.sample(pool, RANDOM_N):
                rows.append(('random', v, p[0], p[1]))
    with open(out, 'w') as f:
        for r in rows:
            f.write('\t'.join(r) + '\n')
    print(len(rows), 'papers')

main(sys.argv[1], sys.argv[2])
