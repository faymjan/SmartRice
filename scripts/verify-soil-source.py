"""Read original XLSX and reconcile imported records without altering either source."""
import argparse
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import openpyxl

FIELDS = ['raw_no','admin_code_no','longitude','latitude','ph','organic_matter_g_kg',
          'alkali_n_mg_kg','available_k_mg_kg','available_p_mg_kg','total_n_g_kg',
          'total_k_g_kg','total_p_g_kg','tx','ty']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--snapshot',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    assert 'assigned_sampling_points_unique' not in a.source.name
    assert '.runtime' in a.output.resolve().parts and not a.output.exists()
    w=openpyxl.load_workbook(a.source,read_only=True,data_only=True)
    assert len(w.worksheets)==1
    rows=list(w.active.values)
    source=[dict(zip(FIELDS,r[:14]),sourceRow=i+2) for i,r in enumerate(rows[1:]) if r[0] is not None]
    imported=[r for r in json.loads(a.snapshot.read_text(encoding='utf-8')) if r.get('remark')=='UT_CSV_IMPORT']
    assert len(source)==len(imported)==124
    assert len({r['raw_no'] for r in source})==124
    assert len({r['id'] for r in imported})==124
    assert len({r['raw_no'] for r in imported})==124
    assert len({(r['longitude'],r['latitude']) for r in source})==124
    by_id={r['raw_no']:r for r in source}
    mismatches=[]; matches=[]; maximum={}
    for sample in imported:
        original=by_id[sample['raw_no']]
        differences={}
        for field in FIELDS:
            x,y=original[field],sample[field]
            if field in ('raw_no','admin_code_no','tx','ty'):
                if str(x)!=str(y): mismatches.append([sample['id'],field,x,y])
            else:
                delta=abs(Decimal(str(x))-Decimal(str(y)))
                # Existing CSV import has 3/4 decimal nutrient precision. Require
                # exact equality to a rounded original, not a broad error tolerance.
                scales=[7] if field in ('longitude','latitude') else [2] if field=='ph' else [3,4]
                matching_scales=[scale for scale in scales if Decimal(str(x)).quantize(Decimal(10)**-scale,rounding=ROUND_HALF_UP)==Decimal(str(y))]
                maximum[field]=max(maximum.get(field,Decimal(0)),delta)
                differences[field]=dict(absoluteDifference=str(delta),matchingImportDecimalPlaces=matching_scales)
                if not matching_scales: mismatches.append([sample['id'],field,x,y,str(delta)])
        matches.append(dict(samplePointId=sample['id'],rawNo=sample['raw_no'],sourceRow=original['sourceRow'],differences=differences))
    report=dict(source=str(a.source.resolve()),sourceSha256=hashlib.sha256(a.source.read_bytes()).hexdigest(),
        sheet=w.active.title,range='A2:N125',sourceHeader=rows[0],sourceCount=len(source),
        importedCount=len(imported),uniqueSourceIdentities=124,uniqueCoordinates=124,
        maximumAbsoluteDifferences={k:str(v) for k,v in maximum.items()},
        mismatches=mismatches,matches=matches,
        sourceGate='PASS' if not mismatches else 'BLOCKED_VALUE_MISMATCH',
        context=dict(farm='User-authorized current business farm; original folder names retained in source path',
                     season=None,batch=None,samplingDate=None,measuredMoisture=None,
                     originalBindingAuthority=False),
        excludedNonMatchingDatabaseRowCount=5,rawRecordsModified=0)
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('matches','mismatches')},ensure_ascii=False,indent=2))
    print('MISMATCH_COUNT',len(mismatches))


if __name__=='__main__': main()
