"""Deterministic primary selection and global minimum-distance surplus assignment."""
from scipy.optimize import linear_sum_assignment

POLICY='USER_DIRECTED_SOIL_SAMPLE_REALLOCATION_V1'


def assign(field_ids, samples, distances, existing=None):
    fields=sorted(field_ids)
    samples=sorted(samples,key=lambda s:s['id'])
    assert len(fields)==len(set(fields)) and len(samples)==len({s['id'] for s in samples})
    assert len(samples)>=len(fields), 'Insufficient authentic samples'
    existing=existing or {}
    selected={}; used=set()
    for field in fields:
        inside=[s for s in samples if s.get('containingFieldId')==field]
        if inside:
            current=next((s for s in inside if s['id']==existing.get(field)),None)
            sample=current or inside[0]
            assert sample['id'] not in used
            selected[field]=sample; used.add(sample['id'])
    missing=[f for f in fields if f not in selected]
    surplus=[s for s in samples if s['id'] not in used]
    if missing:
        matrix=[[distances[f,s['id']] for s in surplus] for f in missing]
        row_idx,col_idx=linear_sum_assignment(matrix)
        assert len(row_idx)==len(missing)
        for i,j in zip(row_idx,col_idx): selected[missing[int(i)]]=surplus[int(j)]
    assert len(selected)==len(fields) and len({s['id'] for s in selected.values()})==len(fields)
    return [dict(fieldId=f,samplePointId=selected[f]['id'],
        originalContainingFieldId=selected[f].get('containingFieldId'),
        originalBoundFieldId=selected[f].get('originalBoundFieldId'),
        assignmentType='IN_FIELD_MEASURED' if selected[f].get('containingFieldId')==f else 'REDISTRIBUTED_SURPLUS_REAL_SAMPLE',
        assignmentPolicy=POLICY,distanceM=distances[f,selected[f]['id']],
        reason='Preserve in-field measured sample; stable sample identity order' if selected[f].get('containingFieldId')==f else 'User-directed global minimum-distance allocation of an unused authentic source sample; not measured inside target field') for f in fields]
