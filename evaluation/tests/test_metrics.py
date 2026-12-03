from evaluation.metrics.retrieval_metrics import retrieval_metrics
from evaluation.metrics.core import results_equal, set_scores, percentile


def test_retrieval():
    m=retrieval_metrics(['artist','track','employee','album','invoice_line'],['artist','track','album','invoice_line'],5)
    assert m['precision']==.8 and m['recall']==1 and m['rr']==1 and m['complete']==1
    assert .95 < m['ndcg'] < .96


def test_duplicates():
    assert retrieval_metrics(['a','a','b'],['a','b'],2)['recall']==1
    assert not results_equal([[1],[1]],[[1]],['numeric'])


def test_results():
    assert results_equal([['1.00'],[2]],[[2],[1]],['numeric'])
    assert not results_equal([[1],[2]],[[2],[1]],['numeric'],True)
    assert not results_equal([[None]],[['None']],['text'])
    assert not results_equal([['001']],[['1']],['text'])
    assert set_scores([],[])['exact']==1
    assert percentile([1,2,3,4],95)==4
