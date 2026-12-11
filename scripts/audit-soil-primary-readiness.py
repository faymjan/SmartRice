"""Read-only audit: binding validity and execution completeness are separate gates."""
import argparse, hashlib, json, os
from pathlib import Path
import psycopg


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--before',type=Path,required=True,help='Transaction pre-change snapshot')
    a=p.parse_args()
    assert '.runtime' in a.output.resolve().parts and not a.output.exists()
    a.output.mkdir(parents=True)
    with psycopg.connect(host='127.0.0.1',port=5432,
            dbname='smart-rice-cultivation-management-cloud-service-platform',user='postgres',
            password=os.environ.pop('SMART_RICE_DB_ADMIN_PASSWORD'),
            options='-c default_transaction_read_only=on') as db:
        assert db.execute('SHOW transaction_read_only').fetchone()[0]=='on'
        raw=[r[0] for r in db.execute('SELECT to_jsonb(n) FROM tb_soil_nutrient n ORDER BY id')]
        baseline=json.loads(a.before.read_text(encoding='utf-8'))
        original={r['id']:r for r in baseline['tb_soil_nutrient']}
        raw_by_id={r['id']:r for r in raw}
        modified=sum(original.get(k)!=raw_by_id.get(k) for k in original.keys() | raw_by_id.keys())
        assert modified==0, 'Raw sample values, coordinates or identities changed since pre-change snapshot'
        sources=[r[0] for r in db.execute('SELECT to_jsonb(s) FROM soil_primary_sample_source s ORDER BY sample_point_id')]
        bindings=[r[0] for r in db.execute('SELECT to_jsonb(b) FROM soil_field_primary_sample b ORDER BY field_id')]
        for source in sources:
            assert hashlib.sha256(Path(source['source_reference']).read_bytes()).hexdigest()==source['source_sha256']
        raw_ids={r['id'] for r in raw}
        assert len(raw_ids)==len(raw)
        assert all(s['sample_point_id'] in raw_ids for s in sources)
        fields=db.execute('SELECT count(*) FROM tb_soil_field WHERE test_only=false').fetchone()[0]
        complete_six=0
        missing_moisture=len(bindings)
        # No moisture column exists in this source contract; do not infer it.
        assert not db.execute("SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='tb_soil_nutrient' AND column_name IN ('moisture_g_per_kg','water_content')").fetchall(), 'New moisture schema requires explicit execution-contract review'
        report=dict(BINDING_VALIDITY_IS_SEPARATE_FROM_EXECUTION_READINESS=True,
            BUSINESS_FIELD_TOTAL=fields,SOIL_RAW_ROW_TOTAL=len(raw),
            SOIL_REAL_SAMPLE_TOTAL=len(sources),SOIL_VALID_SAMPLE_TOTAL=len(sources),
            SOIL_UNVERIFIED_OTHER_RECORD_COUNT=len(raw)-len(sources),
            SOIL_PRIMARY_BINDING_COUNT=len(bindings),
            SOIL_PRIMARY_BINDING_UNIQUE_FIELD_COUNT=len({b['field_id'] for b in bindings}),
            SOIL_PRIMARY_BINDING_UNIQUE_SAMPLE_COUNT=len({b['sample_point_id'] for b in bindings}),
            SOIL_FIELD_WITHOUT_PRIMARY_SAMPLE_COUNT=fields-len({b['field_id'] for b in bindings}),
            SOIL_DUPLICATE_PRIMARY_SAMPLE_USE_COUNT=len(bindings)-len({b['sample_point_id'] for b in bindings}),
            IN_FIELD_MEASURED_PRIMARY_COUNT=sum(b['assignment_type']=='IN_FIELD_MEASURED' for b in bindings),
            REDISTRIBUTED_SURPLUS_REAL_SAMPLE_COUNT=sum(b['assignment_type']=='REDISTRIBUTED_SURPLUS_REAL_SAMPLE' for b in bindings),
            SOIL_SYNTHETIC_SAMPLE_COUNT=len(raw_ids-original.keys()),SOIL_SAMPLE_RAW_RECORD_MODIFIED_COUNT=modified,
            CULTIVATION_SOIL_BINDING_COVERAGE=f'{len(bindings)}/{fields}',
            CULTIVATION_SIX_FIELD_COMPLETE_COUNT=complete_six,
            CULTIVATION_MISSING_MEASURED_MOISTURE_COUNT=missing_moisture,
            CULTIVATION_MOISTURE_REQUIRED=False,
            CULTIVATION_EXECUTION_GATE='NOT_EVALUATED_BY_BINDING_AUDIT',
            DB_READ_ONLY=True)
        (a.output/'SOIL_READINESS_AUDIT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
