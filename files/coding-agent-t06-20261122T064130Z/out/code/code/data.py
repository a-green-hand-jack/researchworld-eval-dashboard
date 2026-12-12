"""Loaders: every dataset -> DataFrame with columns a, b (model/team names), y (score of a: 1, 0.5, 0) [, cluster, home, group].
Raw files live in /work/data/<name>/ (see README for versions and checksums)."""
import json, os, numpy as np, pandas as pd

D = os.environ.get('BT_DATA', '/work/data')


def _y_from_winner(w, a='model_a', b='model_b'):
    return np.where(w == a, 1.0, np.where(w == b, 0.0, 0.5))


def arena55k():
    d = pd.read_csv(f'{D}/arena55k/train.csv', usecols=['id', 'model_a', 'model_b', 'winner_model_a', 'winner_model_b', 'winner_tie'])
    y = np.where(d.winner_model_a == 1, 1.0, np.where(d.winner_model_b == 1, 0.0, 0.5))
    assert ((d.winner_model_a + d.winner_model_b + d.winner_tie) == 1).all()
    return pd.DataFrame(dict(id=d.id, a=d.model_a, b=d.model_b, y=y))


def arena55k_judges(judges=('Qwen2-72B-Instruct', 'Meta-Llama-3-70B-Instruct', 'Athene-70B', 'Mistral-7B-Instruct-v0.2')):
    """Single-turn arena-55k battles with human labels (as in the potsawee file) and the argmax verdict of LLM judges
    (position-averaged probabilities, 'llm-judges-prob-avg')."""
    j = json.load(open(f'{D}/judges/train.single-turn.json'))
    base = pd.DataFrame([{k: r[k] for k in ('id', 'model_a', 'model_b', 'winner_model_a', 'winner_model_b', 'winner_tie')} for r in j])
    base['y_human'] = np.where(base.winner_model_a == 1, 1.0, np.where(base.winner_model_b == 1, 0.0, 0.5))
    out = base[['id', 'model_a', 'model_b', 'y_human']].rename(columns={'model_a': 'a', 'model_b': 'b'})
    for name in judges:
        rows = [json.loads(l) for l in open(f'{D}/judges/{name}.jsonl')]
        jd = pd.DataFrame(rows)[['id', 'winner_pred', 'winner_gt']].set_index('id')
        m = out.id.map(jd.winner_pred)
        out['y_' + name] = m.map({'A': 1.0, 'B': 0.0, 'tie': 0.5}).to_numpy()
        gt = out.id.map(jd.winner_gt).map({'A': 1.0, 'B': 0.0, 'tie': 0.5})
        assert (gt.dropna().to_numpy() == out.y_human[gt.notna()].to_numpy()).all(), 'ground truth mismatch'
    return out


def mtbench(kind='human'):
    f = {'human': 'human.parquet', 'gpt4': 'gpt4_pair.parquet'}[kind]
    d = pd.read_parquet(f'{D}/mtbench/{f}', columns=['question_id', 'model_a', 'model_b', 'winner', 'judge', 'turn'])
    y = _y_from_winner(d.winner.to_numpy().astype(object))  # 'tie' and 'tie (inconsistent)' -> 0.5
    return pd.DataFrame(dict(a=d.model_a, b=d.model_b, y=y, cluster=d.question_id.to_numpy(), turn=d.turn.to_numpy(), judge=d.judge.to_numpy()))


def nba(playoffs=False):
    d = pd.read_csv(f'{D}/nba/nbaallelo.csv', usecols=['game_id', '_iscopy', 'year_id', 'is_playoffs', 'fran_id', 'opp_fran', 'game_location', 'game_result'])
    d = d[d._iscopy == 0]
    if not playoffs:
        d = d[d.is_playoffs == 0]
    home = d.game_location.map({'H': 1.0, 'A': -1.0, 'N': 0.0}).to_numpy()
    assert not np.isnan(home).any()
    return pd.DataFrame(dict(a=d.fran_id.to_numpy(), b=d.opp_fran.to_numpy(), y=np.where(d.game_result == 'W', 1.0, 0.0),
                             home=home, season=d.year_id.to_numpy(), game_id=d.game_id.to_numpy()))


def arena140k():
    import pyarrow.parquet as pq, glob
    parts = []
    for f in sorted(glob.glob(f'{D}/arena140k/*.parquet')):
        parts.append(pq.read_table(f, columns=['id', 'model_a', 'model_b', 'winner', 'language', 'is_code', 'timestamp']).to_pandas())
    d = pd.concat(parts, ignore_index=True)
    y = _y_from_winner(d.winner.to_numpy().astype(object))  # 'tie' and 'both_bad' -> 0.5
    return pd.DataFrame(dict(id=d.id, a=d.model_a, b=d.model_b, y=y, language=d.language, is_code=d.is_code, ts=d.timestamp))


def webdev():
    d = json.load(open(f'{D}/webdev/webdev.json'))
    df = pd.DataFrame([{k: r[k] for k in ('model_a', 'model_b', 'winner', 'question_id', 'tstamp')} for r in d])
    y = _y_from_winner(df.winner.to_numpy().astype(object))
    return pd.DataFrame(dict(a=df.model_a, b=df.model_b, y=y, cluster=df.question_id, winner=df.winner))
