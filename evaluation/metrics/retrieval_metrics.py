import math


def ranked_unique(items):
    return list(dict.fromkeys(items))


def retrieval_metrics(retrieved, relevant, k=5, grades=None):
    if k <= 0:
        raise ValueError('k must be positive')
    relevant = set(relevant)
    top = ranked_unique(retrieved)[:k]
    hits = len(set(top) & relevant)
    precision = hits / k
    recall = hits / len(relevant) if relevant else None
    grades = grades if grades is not None else {x: 1 for x in relevant}
    dcg = sum((2 ** grades.get(x, 0) - 1) / math.log2(i + 2) for i, x in enumerate(top))
    ideal = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(sorted(grades.values(), reverse=True)[:k]))
    return {'precision': precision, 'recall': recall,
            'f1': 2 * precision * recall / (precision + recall) if recall is not None and precision + recall else (0.0 if recall is not None else None),
            'hit': int(hits > 0), 'rr': next((1 / i for i, x in enumerate(top, 1) if x in relevant), 0.0),
            'ndcg': dcg / ideal if ideal else None,
            'complete': int(relevant <= set(top)) if relevant else None}
