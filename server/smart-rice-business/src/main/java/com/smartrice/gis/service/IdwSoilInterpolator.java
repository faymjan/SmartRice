package com.smartrice.gis.service;

import com.smartrice.gis.models.vo.SoilSampleValueVO;
import com.smartrice.gis.models.vo.SoilVariableEligibilityVO;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/** Deterministic, replaceable preprocessing utility; not a cultivation formula. */
public final class IdwSoilInterpolator {
    private IdwSoilInterpolator() { }

    public static SoilVariableEligibilityVO evaluate(String variable, List<SoilSampleValueVO> raw,
                                                      int minSamples, int maxNeighbors,
                                                      double maxDistanceM, double power,
                                                      String datasetHash) {
        List<SoilSampleValueVO> valid = raw == null ? new ArrayList<>() : raw.stream()
                .filter(Objects::nonNull)
                .filter(s -> s.getSampleId()!=null && s.getValue()!=null && Double.isFinite(s.getValue()) && s.getValue()>0)
                .filter(s -> s.getDistanceM()!=null && Double.isFinite(s.getDistanceM()) && s.getDistanceM()>=0 && s.getDistanceM()<=maxDistanceM)
                .filter(s -> s.getLongitude()!=null && s.getLatitude()!=null
                        && Double.isFinite(s.getLongitude()) && Double.isFinite(s.getLatitude()))
                .sorted(Comparator.comparing(SoilSampleValueVO::getInsideField, Comparator.nullsLast(Comparator.reverseOrder()))
                        .thenComparing(SoilSampleValueVO::getDistanceM).thenComparing(SoilSampleValueVO::getSampleId))
                .toList();
        if (valid.isEmpty()) return blocked(variable, "MISSING", datasetHash);
        String unit = valid.get(0).getUnit();
        if (unit == null || valid.stream().anyMatch(s -> !Objects.equals(unit, s.getUnit()))) {
            return blocked(variable, "UNIT_MISMATCH", datasetHash);
        }

        Optional<SoilSampleValueVO> measured = valid.stream().filter(s -> Boolean.TRUE.equals(s.getInsideField())).findFirst();
        if (measured.isPresent()) {
            SoilSampleValueVO s = measured.get();
            return new SoilVariableEligibilityVO(variable,unit,"MEASURED",s.getValue(),s.getSampleId(),null,
                    Map.of(),List.of(s.getSampleId()),1,s.getDistanceM(),s.getDistanceM(),datasetHash,null);
        }

        List<SoilSampleValueVO> filtered = excludeCatastrophicOutliers(valid);
        // Same coordinate is one independent observation; retain the lowest id deterministically.
        LinkedHashMap<String,SoilSampleValueVO> unique = new LinkedHashMap<>();
        for (SoilSampleValueVO s : filtered) {
            unique.putIfAbsent(s.getLongitude()+":"+s.getLatitude(),s);
        }
        List<SoilSampleValueVO> used = unique.values().stream().limit(maxNeighbors).toList();
        if (used.size()<minSamples) return blocked(variable,"INSUFFICIENT_SAMPLES",datasetHash);
        SoilSampleValueVO exact = used.stream().filter(s -> s.getDistanceM()<=1e-6).findFirst().orElse(null);
        if (exact!=null) {
            return new SoilVariableEligibilityVO(variable,unit,"INTERPOLATED",exact.getValue(),null,"IDW_V1",
                    params(minSamples,maxNeighbors,maxDistanceM,power),List.of(exact.getSampleId()),1,0d,0d,datasetHash,null);
        }
        double numerator=0,denominator=0;
        for (SoilSampleValueVO s:used) {
            double weight=1d/Math.pow(s.getDistanceM(),power);
            numerator+=weight*s.getValue(); denominator+=weight;
        }
        if (!Double.isFinite(numerator/denominator)) return blocked(variable,"NUMERIC_FAILURE",datasetHash);
        return new SoilVariableEligibilityVO(variable,unit,"INTERPOLATED",numerator/denominator,null,"IDW_V1",
                params(minSamples,maxNeighbors,maxDistanceM,power),used.stream().map(SoilSampleValueVO::getSampleId).toList(),
                used.size(),used.get(0).getDistanceM(),used.stream().mapToDouble(SoilSampleValueVO::getDistanceM).max().orElse(0),
                datasetHash,null);
    }

    private static List<SoilSampleValueVO> excludeCatastrophicOutliers(List<SoilSampleValueVO> values) {
        if (values.size()<4) return values;
        double[] x=values.stream().mapToDouble(SoilSampleValueVO::getValue).sorted().toArray();
        double q1=x[(int)Math.floor((x.length-1)*.25)], q3=x[(int)Math.floor((x.length-1)*.75)];
        double iqr=q3-q1, low=q1-3*iqr, high=q3+3*iqr;
        return values.stream().filter(s -> s.getValue()>=low && s.getValue()<=high).toList();
    }

    private static Map<String,Object> params(int min,int max,double distance,double power) {
        return Map.of("minSamples",min,"maxNeighbors",max,"maxDistanceM",distance,"power",power,
                "outlierRule","3xIQR","duplicateRule","same-coordinate-lowest-id");
    }

    private static SoilVariableEligibilityVO blocked(String variable,String reason,String hash) {
        return new SoilVariableEligibilityVO(variable,null,"BLOCKED",null,null,null,Map.of(),List.of(),0,null,null,hash,reason);
    }
}
