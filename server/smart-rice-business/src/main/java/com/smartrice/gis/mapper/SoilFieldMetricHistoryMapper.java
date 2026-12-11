package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbSoilFieldMetricHistory;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

public interface SoilFieldMetricHistoryMapper extends BaseMapper<TbSoilFieldMetricHistory> {

    @Select("""
            <script>
            SELECT TO_CHAR(obs_date, 'YYYY-MM-DD') AS date,
                   metric_value AS value,
                   metric_code AS metricCode,
                   CASE metric_code
                       WHEN 'leaf_age' THEN 'leaf'
                       ELSE 'dimensionless'
                   END AS unit,
                   profile_id AS profileId,
                   'manual' AS source,
                   profile_id::text AS sourceRefId
            FROM tb_soil_field_metric_history
            WHERE field_id = #{fieldId}
              AND metric_code = #{metricCode}
              <if test="fromDate != null and fromDate != ''">
              AND obs_date &gt;= CAST(#{fromDate} AS date)
              </if>
              <if test="toDate != null and toDate != ''">
              AND obs_date &lt;= CAST(#{toDate} AS date)
              </if>
            ORDER BY obs_date ASC
            </script>
            """)
    List<FieldMetricHistoryPointVO> selectHistoryPoints(@Param("fieldId") Long fieldId,
                                                        @Param("metricCode") String metricCode,
                                                        @Param("fromDate") String fromDate,
                                                        @Param("toDate") String toDate);
}
