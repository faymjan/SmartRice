import unittest
from soil_primary_assignment import assign


class PrimaryAssignmentTest(unittest.TestCase):
    def test_global_assignment_beats_greedy(self):
        samples=[dict(id=10),dict(id=11)]
        distances={(1,10):1,(1,11):2,(2,10):2,(2,11):100}
        result=assign([1,2],samples,distances)
        self.assertEqual([(r['fieldId'],r['samplePointId']) for r in result],[(1,11),(2,10)])
        self.assertEqual(sum(r['distanceM'] for r in result),4)

    def test_in_field_current_primary_is_preserved(self):
        samples=[dict(id=10,containingFieldId=1),dict(id=11,containingFieldId=1),dict(id=12)]
        distances={(f,s['id']):s['id'] for f in [1,2] for s in samples}
        result=assign([2,1],list(reversed(samples)),distances,{1:11})
        self.assertEqual(result[0]['samplePointId'],11)
        self.assertEqual(result[0]['assignmentType'],'IN_FIELD_MEASURED')
        self.assertEqual(result[1]['assignmentType'],'REDISTRIBUTED_SURPLUS_REAL_SAMPLE')
        self.assertEqual(result[1]['originalContainingFieldId'],1)

    def test_reproducible_and_no_duplicate_use(self):
        samples=[dict(id=i) for i in range(5)]
        distances={(f,s['id']):1 for f in [1,2,3] for s in samples}
        a=assign([1,2,3],samples,distances)
        self.assertEqual(a,assign([3,1,2],list(reversed(samples)),distances))
        self.assertEqual(len({r['samplePointId'] for r in a}),3)

    def test_insufficient_or_duplicate_samples_rejected(self):
        with self.assertRaises(AssertionError): assign([1,2],[dict(id=1)],{})
        with self.assertRaises(AssertionError): assign([1,2],[dict(id=1),dict(id=1)],{})


if __name__=='__main__': unittest.main()
