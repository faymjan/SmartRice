package com.smartrice.gis.service.prescription;

import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.util.StringUtils;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.channels.Channels;
import java.nio.channels.FileChannel;
import java.nio.channels.WritableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * COG Range/206 写出：FileChannel 定点读 + 缓存协商头（ETag / Last-Modified / Cache-Control）。
 */
public final class PrescriptionCogRangeSupport {

    private static final Pattern RANGE_PATTERN = Pattern.compile("bytes=(\\d*)-(\\d*)");
    private static final DateTimeFormatter RFC1123 = DateTimeFormatter
            .RFC_1123_DATE_TIME.withLocale(Locale.US).withZone(ZoneOffset.UTC);
    /** 同一任务 COG 稳定期间允许浏览器复用 IFD/分块；private 避免共享缓存误存 */
    private static final String CACHE_CONTROL = "private, max-age=3600";
    private static final int COPY_BUFFER_SIZE = 64 * 1024;

    private PrescriptionCogRangeSupport() {
    }

    public static void write(Path cog,
                             String rangeHeader,
                             String ifNoneMatch,
                             String ifModifiedSince,
                             HttpServletResponse response) throws IOException {
        long size = Files.size(cog);
        FileTime lastModified = Files.getLastModifiedTime(cog);
        String etag = buildEtag(size, lastModified);

        response.setHeader(HttpHeaders.ACCEPT_RANGES, "bytes");
        response.setHeader(HttpHeaders.ETAG, etag);
        response.setHeader(HttpHeaders.LAST_MODIFIED, RFC1123.format(lastModified.toInstant()));
        response.setHeader(HttpHeaders.CACHE_CONTROL, CACHE_CONTROL);
        response.setContentType(MediaType.parseMediaType("image/tiff").toString());

        boolean hasRange = StringUtils.hasText(rangeHeader);
        // 无 Range 时才做 304；带 Range 的分块请求仍返回 206 内容
        if (!hasRange && isNotModified(etag, lastModified.toInstant(), ifNoneMatch, ifModifiedSince)) {
            response.setStatus(HttpServletResponse.SC_NOT_MODIFIED);
            return;
        }

        long start = 0;
        long end = size - 1;
        boolean partial = false;
        if (hasRange) {
            Matcher m = RANGE_PATTERN.matcher(rangeHeader.trim());
            if (!m.matches()) {
                sendRangeNotSatisfiable(response, size);
                return;
            }
            String s = m.group(1);
            String e = m.group(2);
            if (s.isEmpty() && e.isEmpty()) {
                sendRangeNotSatisfiable(response, size);
                return;
            }
            try {
                if (s.isEmpty()) {
                    long suffix = Long.parseLong(e);
                    if (suffix <= 0) {
                        sendRangeNotSatisfiable(response, size);
                        return;
                    }
                    start = Math.max(0, size - suffix);
                    end = size - 1;
                } else {
                    start = Long.parseLong(s);
                    end = e.isEmpty() ? size - 1 : Long.parseLong(e);
                }
            } catch (NumberFormatException nfe) {
                sendRangeNotSatisfiable(response, size);
                return;
            }
            if (start >= size || start > end) {
                sendRangeNotSatisfiable(response, size);
                return;
            }
            end = Math.min(end, size - 1);
            partial = true;
        }

        long contentLength = end - start + 1;
        if (partial) {
            response.setStatus(HttpServletResponse.SC_PARTIAL_CONTENT);
            response.setHeader(HttpHeaders.CONTENT_RANGE, "bytes " + start + "-" + end + "/" + size);
        }
        response.setHeader(HttpHeaders.CONTENT_LENGTH, String.valueOf(contentLength));

        try (FileChannel channel = FileChannel.open(cog, StandardOpenOption.READ);
             OutputStream out = response.getOutputStream();
             WritableByteChannel target = Channels.newChannel(out)) {
            channel.position(start);
            long remaining = contentLength;
            ByteBuffer buf = ByteBuffer.allocate(COPY_BUFFER_SIZE);
            while (remaining > 0) {
                buf.clear();
                if (remaining < buf.capacity()) {
                    buf.limit((int) remaining);
                }
                int n = channel.read(buf);
                if (n < 0) {
                    break;
                }
                buf.flip();
                while (buf.hasRemaining()) {
                    target.write(buf);
                }
                remaining -= n;
            }
            out.flush();
        }
    }

    static String buildEtag(long size, FileTime lastModified) {
        return "\"" + size + "-" + lastModified.toMillis() + "\"";
    }

    private static boolean isNotModified(String etag,
                                         Instant lastModified,
                                         String ifNoneMatch,
                                         String ifModifiedSince) {
        if (StringUtils.hasText(ifNoneMatch)) {
            // 弱匹配通配或精确 ETag
            for (String raw : ifNoneMatch.split(",")) {
                String token = raw.trim();
                if ("*".equals(token) || etag.equals(token) || etag.equals(stripWeak(token))) {
                    return true;
                }
            }
            return false;
        }
        if (StringUtils.hasText(ifModifiedSince)) {
            try {
                Instant since = Instant.from(RFC1123.parse(ifModifiedSince.trim()));
                // 文件未在 since 之后修改 → 304（秒级精度）
                return !lastModified.isAfter(since);
            } catch (Exception ignored) {
                return false;
            }
        }
        return false;
    }

    private static String stripWeak(String token) {
        if (token.startsWith("W/")) {
            return token.substring(2).trim();
        }
        return token;
    }

    private static void sendRangeNotSatisfiable(HttpServletResponse response, long size) throws IOException {
        response.setHeader(HttpHeaders.CONTENT_RANGE, "bytes */" + size);
        response.sendError(HttpServletResponse.SC_REQUESTED_RANGE_NOT_SATISFIABLE);
    }
}
