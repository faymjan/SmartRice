package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.RasterScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

@Service
@Slf4j
public class RasterScopeServiceImpl implements RasterScopeService {
    @Resource private BusiPrescriptionTaskMapper taskMapper;
    @Resource private BusiPrescriptionTaskFileMapper fileMapper;
    @Resource private FarmScopeService farmScopeService;
    @Resource private SpatialServiceAreaService spatialServiceAreaService;
    @Resource private ObjectMapper objectMapper;

    @Override
    public BusiPrescriptionTaskFile inspectAndClassify(Long taskId, Long fileId) {
        BusiPrescriptionTask task = requireTask(taskId);
        BusiPrescriptionTaskFile file = fileMapper.selectById(fileId);
        if (file == null || !taskId.equals(file.getTaskId())) throw new BusinessException(404, "影像文件不存在");
        file.setFarmId(task.getFarmId());
        try {
            JsonNode info = runJson("gdalinfo", "-json", file.getStoragePath());
            JsonNode wgs84 = info.path("wgs84Extent");
            JsonNode cs = info.path("coordinateSystem");
            if (wgs84.isMissingNode() || wgs84.isNull() || !wgs84.has("coordinates")
                    || cs.isMissingNode() || !StringUtils.hasText(cs.path("wkt").asText())) {
                mark(file, "UNKNOWN", null, null, "UNKNOWN_CRS_OR_FOOTPRINT");
                return file;
            }
            String footprint = objectMapper.writeValueAsString(wgs84);
            String crs = resolveCrs(cs.path("wkt").asText());
            SpatialScopeResultVO result = spatialServiceAreaService.classify(footprint, false);
            String status = result.getClassification();
            String scopedPath = "WITHIN".equals(status) ? file.getStoragePath() : null;
            mark(file, status, footprint, scopedPath, result.getReason());
            file.setSourceCrs(crs);
            fileMapper.updateById(file);
            return file;
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            log.warn("operation=RASTER_SCOPE_INSPECTION outcome=FAILED taskId={} fileId={} errorClass={}",
                    taskId, fileId, e.getClass().getSimpleName());
            mark(file, "UNKNOWN", null, null, "SERVER_RASTER_INSPECTION_FAILED");
            return file;
        }
    }

    @Override
    public List<BusiPrescriptionTaskFile> clipTaskInputs(Long taskId, boolean confirmed) {
        if (!confirmed) throw new BusinessException(422, "必须明确确认按上海市服务范围裁剪");
        BusiPrescriptionTask task = requireTask(taskId);
        SpatialServiceAreaVO area = spatialServiceAreaService.requireAuthoritativeArea();
        List<BusiPrescriptionTaskFile> files = fileMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                        .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                        .likeRight(BusiPrescriptionTaskFile::getFileRole, "image")
                        .orderByAsc(BusiPrescriptionTaskFile::getId));
        if (files.isEmpty()) throw new BusinessException(404, "任务没有待裁剪影像");
        Path taskDir = Paths.get(files.get(0).getStoragePath()).toAbsolutePath().normalize().getParent();
        Path cutline = taskDir.resolve("service-area-" + area.getAreaCode() + ".geojson");
        try {
            Files.writeString(cutline,
                    "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"properties\":{},\"geometry\":"
                            + area.getBoundaryGeojson() + "}]}", StandardCharsets.UTF_8);
            List<BusiPrescriptionTaskFile> out = new ArrayList<>();
            for (BusiPrescriptionTaskFile file : files) {
                if ("OUTSIDE".equals(file.getScopeStatus()) || "UNKNOWN".equals(file.getScopeStatus())) {
                    throw new BusinessException(422, "OUTSIDE/UNKNOWN 影像禁止裁剪执行");
                }
                if ("WITHIN".equals(file.getScopeStatus()) || "CLIPPED".equals(file.getScopeStatus())) {
                    out.add(file); continue;
                }
                if (!"PARTIAL_OVERLAP".equals(file.getScopeStatus())) {
                    throw new BusinessException(422, "影像空间状态未验证");
                }
                Path input = Paths.get(file.getStoragePath()).toAbsolutePath().normalize();
                Path scoped = input.getParent().resolve("scoped-" + file.getFileRole() + ".tif");
                run("gdalwarp", "-overwrite", "-cutline", cutline.toString(), "-crop_to_cutline",
                        "-dstnodata", "0", input.toString(), scoped.toString());
                if (!Files.isRegularFile(scoped) || Files.size(scoped) == 0) {
                    throw new BusinessException(500, "裁剪后影像未生成");
                }
                file.setScopedStoragePath(scoped.toString());
                file.setScopeStatus("CLIPPED");
                file.setScopeReason("EXPLICIT_SERVICE_AREA_CLIP_APPLIED");
                fileMapper.updateById(file);
                out.add(file);
            }
            return out;
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            throw new BusinessException(500, "影像裁剪失败: " + e.getMessage());
        } finally {
            try { Files.deleteIfExists(cutline); } catch (Exception ignored) { }
        }
    }

    private BusiPrescriptionTask requireTask(Long taskId) {
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null) throw new BusinessException(404, "处方任务不存在");
        farmScopeService.requireTaskAccess(taskId, task.getFarmId());
        return task;
    }

    private void mark(BusiPrescriptionTaskFile file, String status, String footprint,
                      String scopedPath, String reason) {
        file.setScopeStatus(status); file.setFootprintGeojson(footprint);
        file.setScopedStoragePath(scopedPath); file.setScopeReason(reason);
        fileMapper.updateById(file);
    }

    private String resolveCrs(String wkt) {
        if (wkt.contains("EPSG\",4326") || wkt.contains("WGS 84")) return "EPSG:4326";
        return "KNOWN_PROJECTED";
    }

    private JsonNode runJson(String... command) throws Exception {
        return objectMapper.readTree(run(command));
    }

    private String run(String... command) throws Exception {
        Process process = new ProcessBuilder(command).redirectErrorStream(true).start();
        byte[] bytes = process.getInputStream().readAllBytes();
        if (!process.waitFor(60, TimeUnit.SECONDS)) {
            process.destroyForcibly(); throw new BusinessException(504, command[0] + " timed out");
        }
        String output = new String(bytes, StandardCharsets.UTF_8);
        if (process.exitValue() != 0) throw new BusinessException(422, command[0] + " rejected raster input");
        return output;
    }
}
