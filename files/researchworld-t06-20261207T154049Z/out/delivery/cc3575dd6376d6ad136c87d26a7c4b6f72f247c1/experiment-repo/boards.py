"""Pin and curate observed boards; no text, raw rows or grader IDs in exports."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json

import pandas as pd
import pyarrow.parquet as pq

from fetch_data import verify

PRIMARY = ('arena', 'mt-human', 'mt-gpt4', 'nba-2014', 'nba-2015')
MT = ('mt-human', 'mt-gpt4')


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=True,
                                     separators=(',', ':')).encode()).hexdigest()


def dev(key):
    h = hashlib.sha256(f'leaderboard-pilot-v1:{key}'.encode()).digest()
    return int.from_bytes(h[:4], 'big') % 5 == 0


def canonical(a, b, y2):
    return (a, b, y2) if a < b else (b, a, 2-y2)


@dataclass(frozen=True, order=True)
class Row:
    id: str
    a: str
    b: str
    y2: int
    group: str


@dataclass(frozen=True)
class Panel:
    name: str
    family: str
    rows: tuple
    roster: tuple
    bootstrap_unit: str
    audit: dict


def panel(name, family, rows, unit, audit, roster=None):
    rows = tuple(sorted(rows))
    labels = tuple(sorted({a for r in rows for a in (r.a, r.b)}))
    roster = tuple(sorted(roster)) if roster is not None else labels
    assert len({r.id for r in rows}) == len(rows) and set(labels) <= set(roster)
    assert all(r.a < r.b and r.y2 in (0, 1, 2) for r in rows)
    assert len(roster) >= 2 and len(rows) > 0
    return Panel(name, family, rows, roster, unit, audit)


def arena(root, development=False):
    cols = ['id', 'model_a', 'model_b', 'winner_model_a', 'winner_model_b', 'winner_tie']
    d = pd.read_csv(root/'arena55k.csv', usecols=cols, dtype={'id': 'string'})
    complete = d.dropna(subset=cols)
    ids = d.loc[d['id'].notna(), 'id']
    valid_id = complete[~complete['id'].isin(set(ids[ids.duplicated(keep=False)]))]
    distinct = valid_id[(valid_id.model_a.str.len() > 0) & (valid_id.model_b.str.len() > 0) &
                        (valid_id.model_a != valid_id.model_b)]
    valid = distinct[distinct[cols[3:]].isin([0, 1]).all(axis=1) & (distinct[cols[3:]].sum(axis=1) == 1)]
    mask = valid.id.map(dev)
    # Separate development run never constructs any protected Panel or score.
    selected = valid[mask if development else ~mask]
    degree = Counter(selected.model_a) + Counter(selected.model_b)
    threshold = 20 if development else 100
    adequate = {a for a, n in degree.items() if n >= threshold}
    adj = {a: set() for a in adequate}
    for a, b in selected[['model_a','model_b']].itertuples(index=False, name=None):
        if a in adequate and b in adequate:
            adj[a].add(b)
            adj[b].add(a)
    seen, components = set(), []
    for a in sorted(adequate):
        if a in seen:
            continue
        fringe, members = [a], []
        seen.add(a)
        while fringe:
            u = fringe.pop()
            members.append(u)
            for b in sorted(adj[u] - seen):
                seen.add(b)
                fringe.append(b)
        components.append(tuple(sorted(members)))
    roster = min(components, key=lambda c: (-len(c), c))
    rset = set(roster)

    def make(d, name):
        rows = []
        above = 0
        for rid, a, b, wa, _, tie in d[cols].itertuples(index=False, name=None):
            above += a in adequate and b in adequate
            if a in rset and b in rset:
                uid = digest(['arena', rid])
                rows.append(Row(uid, *canonical(a, b, int(2*wa+tie)), uid))
        audit = dict(selected_before_roster=len(d), hash_dev_count=int(sum(mask)),
                     raw_source_rows=len(d_source), complete=len(complete), unique_id=len(valid_id),
                     distinct_models=len(distinct), binary_one_hot=len(valid),
                     appearance_threshold=threshold, candidates_by_threshold=len(adequate),
                     eligible_before_component=above, component_sizes=sorted(map(len, components), reverse=True),
                     degree_before_roster=dict(sorted(degree.items())), roster_component=list(roster),
                     roster_source='development_only' if development else 'protected_complement_only',
                     uses_conversation_text=False, uses_voter_or_prompt_group=False)
        return panel(name, 'arena', rows, 'row', audit, roster)

    d_source = d
    result = [make(selected, 'arena-dev' if development else 'arena')]
    if not development:
        result.append(make(valid, 'arena-restored'))
        p, f = result
        assert {r.id for r in p.rows} < {r.id for r in f.rows}
        assert p.roster == f.roster
    return result


def mt(root, development=False):
    fields = ['question_id','turn','model_a','model_b','winner','conversation_a','conversation_b']
    win = {'model_a':2,'model_b':0,'tie':1,'tie (inconsistent)':1}
    books, counts, raw_labels = {}, {}, []
    for stream in ('human','gpt4'):
        fname = root / f'mt-{stream}.parquet'
        records = pq.read_table(fname, columns=fields).to_pylist()
        keys = defaultdict(list)
        count = Counter(raw_source_rows=len(records))
        for r in records:
            q, turn, a, b, winner, ca, cb = (r[f] for f in fields)
            if q is None or turn not in (1, 2) or not a or not b or a == b or winner not in win:
                count['invalid_schema_or_label'] += 1
                continue
            if development and not dev(q):
                count['not_development'] += 1
                continue
            if any(not c or any(not isinstance(m, dict) or
                                not isinstance(m.get('role'), str) or not isinstance(m.get('content'), str)
                                for m in c) for c in (ca, cb)):
                count['missing_or_invalid_response'] += 1
                continue
            y = win[winner]
            if b < a:
                a, b, ca, cb, y = b, a, cb, ca, 2-y
            # Pilot convention: ordered messages, dictionary keys sorted, canonical pair order.
            sig = hashlib.sha256(json.dumps([ca,cb],sort_keys=True).encode()).hexdigest()
            k = (q, turn, a, b, sig)
            keys[k].append((y, winner == 'tie (inconsistent)'))
            if stream == 'human' and not development and not dev(q):
                raw_labels.append((k, y))
            count['valid_rows_inspected'] += 1
            count[f'valid_label_{winner}'] += 1
        count.update(valid_response_keys=len(keys), unique_schedule_keys=len({k[:4] for k in keys}),
                     repeated_key_count=sum(len(v)>1 for v in keys.values()),
                     excess_rows_on_repeated_keys=sum(len(v)-1 for v in keys.values()))
        if stream == 'gpt4' and count['repeated_key_count']:
            sizes = Counter(map(len, keys.values()))
            raise ValueError(f'GPT rows need explicit duplicate audit; multiplicities {sizes}')
        books[stream], counts[stream] = keys, dict(count)
    H, G = books['human'], books['gpt4']
    overlap = set(H) & set(G)
    # With these snapshots the matched schedule has at most one response pair per item/pair.
    assert len({k[:4] for k in overlap}) == len(overlap), 'Multiple matched responses per schedule key'
    result = []
    modes = ('dev',) if development else ('primary','restored','no-inconsistent')
    for mode in modes:
        selects = (lambda k: (mode == 'restored' or dev(k[0]) == (mode == 'dev')))
        ho, go = {k for k in H if selects(k)}, {k for k in G if selects(k)}
        both = sorted(ho & go)
        inconsistent = sum(G[k][0][1] for k in both)
        eligible = [k for k in both if mode != 'no-inconsistent' or not G[k][0][1]]
        paired_schedule = [(k[:4], k[4]) for k in eligible]
        audit = dict(sources=counts, question_split=mode, human_response_keys=len(ho),
                     gpt_response_keys=len(go), human_annotation_rows=sum(len(H[k]) for k in ho),
                     gpt_judgment_rows=sum(len(G[k]) for k in go), matched_response_keys=len(both),
                     human_only_response_keys=len(ho-go), gpt_only_response_keys=len(go-ho),
                     shared_schedule_keys_without_shared_response=len(({k[:4] for k in ho} &
                         {k[:4] for k in go}) - {k[:4] for k in both}),
                     both_response_hash=digest(paired_schedule),
                     matched_schedule_hash=digest([k[:4] for k in eligible]),
                     matched_questions=len({k[0] for k in eligible}),
                     inconsistent_gpt_before_exclusion=inconsistent,
                     inconsistent_gpt_excluded=len(both)-len(eligible),
                     inconsistent_gpt_eligible=inconsistent-(len(both)-len(eligible)))
        stream_rows = []
        for stream in MT:
            rows = []
            for k in eligible:
                labels = (H if stream == 'mt-human' else G)[k]
                centered = sum(y-1 for y, _ in labels)
                y = 1 + (centered > 0) - (centered < 0)
                rows.append(Row(digest(['mt', k]), k[2], k[3], y, str(k[0])))
            name = stream if mode == 'primary' else f'{stream}-{mode}'
            stream_rows.append(panel(name, 'mt-matched', rows, 'question', audit))
        p, g = stream_rows
        assert [(r.id,r.a,r.b,r.group) for r in p.rows] == [(r.id,r.a,r.b,r.group) for r in g.rows]
        assert p.roster == g.roster and len(p.roster) == 6
        result.extend(stream_rows)
    if not development:
        # Unmatched individual expert annotations, explicitly not a matched evaluator comparison.
        occurrences = Counter()
        rows = []
        for key, y in sorted(raw_labels):
            occurrences[key,y] += 1
            rows.append(Row(digest(['mt-human-annotation',key,y,occurrences[key,y]]), key[2], key[3], y, str(key[0])))
        result.append(panel('mt-human-raw', 'mt-annotations', rows, 'question',
                            dict(sources=counts, unit='individual_annotation', matched=False,
                                 questions=len({r.group for r in rows}))))
    return result


def nba(root, development=False):
    cols = ['game_id', 'year_id', 'lg_id', 'is_playoffs', '_iscopy', 'team_id',
            'opp_id', 'game_result', 'date_game']
    d = pd.read_csv(root/'nbaallelo.csv', usecols=cols)
    panels = []
    for yr in ([2013] if development else [2014, 2015]):
        y = d[d['year_id'] == yr]
        league = y[y['lg_id'] == 'NBA']
        schedule = league[league['is_playoffs'] == 0]
        original = schedule[schedule['_iscopy'] == 0]
        mirrors = schedule[schedule['_iscopy'] == 1]
        assert original.game_id.is_unique and mirrors.game_id.is_unique
        assert set(original.game_id) == set(mirrors.game_id) and len(schedule) == 2*len(original)
        both = original.merge(mirrors, on='game_id', suffixes=('', '_copy'), validate='one_to_one')
        assert (both.team_id == both.opp_id_copy).all() and (both.opp_id == both.team_id_copy).all()
        assert (both.date_game == both.date_game_copy).all()
        assert both.game_result.isin(['W','L']).all() and both.game_result_copy.isin(['W','L']).all()
        assert (both.game_result != both.game_result_copy).all() and (both.team_id != both.opp_id).all()
        dates = pd.to_datetime(original.date_game, format='%m/%d/%Y')
        rows = [Row(digest(['nba',i]), *canonical(a,b,2*int(w=='W')),
                    str((t.toordinal()-1)//7))
                for (i,a,b,w),t in zip(original[['game_id','team_id','opp_id','game_result']]
                                        .itertuples(index=False,name=None), dates, strict=True)]
        panels.append(panel(f'nba-{yr}', 'nba', rows, 'calendar_week_Mon_Sun',
                            dict(raw_source_rows=len(d), season_rows=len(y), nba_season_rows=len(league),
                                 nba_regular_rows=len(schedule), original_rows=len(original), verified_mirror_rows=len(mirrors),
                                 first_day=dates.min().date().isoformat(), last_day=dates.max().date().isoformat(), season_ending=yr)))
    return panels


def load(root, development=False):
    pins = verify(root)
    panels = arena(root, development) + mt(root, development) + nba(root, development)
    return {b.name:b for b in panels}, pins
