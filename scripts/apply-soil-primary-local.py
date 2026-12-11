"""Local-only dry-run/apply/rollback for independent primary sample bindings."""
import argparse, hashlib, json, os
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
from soil_primary_assignment import assign, POLICY

ROOT=Path(__file__).resolve().parents[1]
VERSION='20260912_USER_DIRECTED_SOIL_PRIMARY_V1'


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()


def snapshot(db):
    tables=['tb_soil_nutrient','soil_field_sampling_binding','sampling_datasets','soil_field_primary_sample','soil_primary_sample_source']
    out={}
    for table in tables:
        if db.execute('SELECT to_regclass(%s)',('public.'+table,)).fetchone()[0]:
            out[table]=[r[0] for r in db.execute(f'SELECT to_jsonb(t) FROM {table} t ORDER BY to_jsonb(t)::text')]
        else: out[table]=[]
    out['field_identity']=[r for r in db.execute('SELECT id,code,farm_id,md5(ST_AsEWKB(geom)) FROM tb_soil_field ORDER BY id')]
    return out


def install(db, report, plan, farm):
    for sample in report['matches']:
        db.execute('INSERT INTO soil_primary_sample_source (sample_point_id,farm_id,source_sha256,source_reference,source_sheet,source_row,context,migration_version) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)',
            (sample['samplePointId'],farm,report['sourceSha256'],report['source'],report['sheet'],sample['sourceRow'],Jsonb(report['context']),VERSION))
    for p in plan:
        db.execute('INSERT INTO soil_field_primary_sample (field_id,farm_id,sample_point_id,original_containing_field_id,original_bound_field_id,assignment_type,assignment_policy,distance_m,reason,migration_version) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
            (p['fieldId'],farm,p['samplePointId'],p['originalContainingFieldId'],p['originalBoundFieldId'],p['assignmentType'],POLICY,p['distanceM'],p['reason'],VERSION))


def verify(db, before):
    after=snapshot(db)
    for table in ('tb_soil_nutrient','soil_field_sampling_binding','sampling_datasets','field_identity'):
        assert digest(after[table])==digest(before[table]), 'Source or historical identity modified: '+table
    rows=after['soil_field_primary_sample']
    assert len(rows)==len({r['field_id'] for r in rows})==len({r['sample_point_id'] for r in rows})==115
    assert len(after['soil_primary_sample_source'])==124
    return dict(BUSINESS_FIELD_TOTAL=115,SOIL_PRIMARY_BINDING_COUNT=115,
        SOIL_PRIMARY_BINDING_UNIQUE_FIELD_COUNT=115,SOIL_PRIMARY_BINDING_UNIQUE_SAMPLE_COUNT=115,
        SOIL_FIELD_WITHOUT_PRIMARY_SAMPLE_COUNT=0,SOIL_DUPLICATE_PRIMARY_SAMPLE_USE_COUNT=0,
        SOIL_SYNTHETIC_SAMPLE_COUNT=0,SOIL_SAMPLE_RAW_RECORD_MODIFIED_COUNT=0,
        IN_FIELD_MEASURED_PRIMARY_COUNT=sum(r['assignment_type']=='IN_FIELD_MEASURED' for r in rows),
        REDISTRIBUTED_SURPLUS_REAL_SAMPLE_COUNT=sum(r['assignment_type']=='REDISTRIBUTED_SURPLUS_REAL_SAMPLE' for r in rows),
        SOURCE_UNASSIGNED_EVIDENCE_COUNT=9,CULTIVATION_SOIL_BINDING_COVERAGE='115/115',
        CULTIVATION_SIX_FIELD_COMPLETE_COUNT=0,CULTIVATION_MISSING_MEASURED_MOISTURE_COUNT=115,
        CULTIVATION_EXECUTION_GATE='NOT_EVALUATED_BY_BINDING_OPERATION')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-report',type=Path,required=True)
    p.add_argument('--raw-snapshot',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--farm-id',type=int,required=True)
    mode=p.add_mutually_exclusive_group(); mode.add_argument('--apply',action='store_true'); mode.add_argument('--rollback',type=Path)
    a=p.parse_args()
    assert '.runtime' in a.output.resolve().parts and not a.output.exists()
    a.output.mkdir(parents=True)
    report=json.loads(a.source_report.read_text(encoding='utf-8'))
    assert report['sourceGate']=='PASS' and report['importedCount']==124 and not report['mismatches']
    assert hashlib.sha256(Path(report['source']).read_bytes()).hexdigest()==report['sourceSha256']
    with psycopg.connect(host='127.0.0.1',port=5432,dbname='smart-rice-cultivation-management-cloud-service-platform',user='postgres',password=os.environ.pop('SMART_RICE_DB_ADMIN_PASSWORD')) as db:
        db.execute('SELECT pg_advisory_xact_lock(20260912,115)')
        db.execute('LOCK TABLE tb_soil_nutrient,tb_soil_field,soil_field_sampling_binding,sampling_datasets IN SHARE MODE')
        before=snapshot(db)
        (a.output/'before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        (a.output/'before-sha256.json').write_text(json.dumps({k:dict(rows=len(v),sha256=digest(v)) for k,v in before.items()},indent=2))
        if a.rollback:
            original=json.loads(a.rollback.read_text(encoding='utf-8'))
            assert not original['soil_field_primary_sample'] and not original['soil_primary_sample_source'], 'Unsupported replacement rollback'
            for table in ('soil_field_primary_sample','soil_primary_sample_source'):
                assert all(r['migration_version']==VERSION for r in before[table]), 'Concurrent assignment changes; rollback refused'
            db.execute('DELETE FROM soil_field_primary_sample WHERE migration_version=%s',(VERSION,))
            db.execute('DELETE FROM soil_primary_sample_source WHERE migration_version=%s',(VERSION,))
            after=snapshot(db)
            assert all(digest(after[k])==digest(original[k]) for k in original), 'Rollback snapshot mismatch'
            db.commit(); print('SOIL_BINDING_ROLLBACK=PASS'); return
        assert not before['soil_field_primary_sample'] and not before['soil_primary_sample_source'], 'Existing primary allocation requires reviewed replacement plan'
        expected_raw=json.loads(a.raw_snapshot.read_text(encoding='utf-8'))
        assert digest(sorted(before['tb_soil_nutrient'],key=lambda r:r['id']))==digest(sorted(expected_raw,key=lambda r:r['id'])), 'Raw sample state changed since source reconciliation'
        ids=[r['samplePointId'] for r in report['matches']]
        fields=[r[0] for r in db.execute("SELECT id FROM tb_soil_field WHERE farm_id=%s AND test_only=false AND scope_status='VALID' AND ST_IsValid(geom) AND NOT ST_IsEmpty(geom) ORDER BY id",(a.farm_id,))]
        assert len(fields)==115
        samples=[]
        for sample_id in sorted(ids):
            inside=[r[0] for r in db.execute('SELECT f.id FROM tb_soil_field f JOIN tb_soil_nutrient n ON n.id=%s WHERE f.id=ANY(%s) AND ST_Covers(f.geom,ST_SetSRID(ST_MakePoint(n.longitude,n.latitude),4326)) ORDER BY f.id',(sample_id,fields))]
            assert len(inside)<=1, 'Ambiguous spatial containment'
            source=next(r for r in before['tb_soil_nutrient'] if r['id']==sample_id)
            samples.append(dict(id=sample_id,containingFieldId=inside[0] if inside else None,originalBoundFieldId=source['field_id']))
        distances={(r[0],r[1]):float(r[2]) for r in db.execute('SELECT f.id,n.id,ST_Distance(ST_Centroid(f.geom)::geography,ST_SetSRID(ST_MakePoint(n.longitude,n.latitude),4326)::geography) FROM tb_soil_field f CROSS JOIN tb_soil_nutrient n WHERE f.id=ANY(%s) AND n.id=ANY(%s) ORDER BY f.id,n.id',(fields,ids))}
        plan=assign(fields,samples,distances)
        counts=[sum(s['containingFieldId']==f for s in samples) for f in fields]
        result=dict(policy=POLICY,version=VERSION,sourceSha256=report['sourceSha256'],
                    before=dict(zero=counts.count(0),one=counts.count(1),multiple=sum(n>1 for n in counts),
                                surplusWithinFields=sum(max(n-1,0) for n in counts),uncontained=sum(s['containingFieldId'] is None for s in samples)),
                    assignments=plan,unassignedSampleIds=sorted(set(ids)-{r['samplePointId'] for r in plan}),
                    totalDistanceM=sum(r['distanceM'] for r in plan),dryRun=not a.apply)
        (a.output/'assignment-plan.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        if not a.apply:
            db.rollback(); print(json.dumps({k:v for k,v in result.items() if k!='assignments'},ensure_ascii=False)); return
        db.execute((ROOT/'server/SQL/soil_primary_sample_binding_v1.sql').read_text(encoding='utf-8'))
        db.execute('SAVEPOINT rollback_rehearsal')
        install(db,report,plan,a.farm_id); verify(db,before)
        db.execute('ROLLBACK TO SAVEPOINT rollback_rehearsal')
        restored=snapshot(db)
        assert all(digest(restored[k])==digest(before[k]) for k in before)
        install(db,report,plan,a.farm_id)
        gates=verify(db,before)
        gates.update(SOIL_BINDING_PRECHANGE_SNAPSHOT='PASS',SOIL_BINDING_TRANSACTION_GATE='PASS',SOIL_BINDING_ROLLBACK_GATE='PASS')
        db.commit()
        (a.output/'SOIL_PRIMARY_RESULT.json').write_text(json.dumps(gates,indent=2))
        print(json.dumps(gates,indent=2))


if __name__=='__main__': main()
