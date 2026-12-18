package com.banking.payments.observability;

import java.io.IOException;
import java.util.Set;
import java.util.UUID;

/**
 * Enforces structured log-to-metric correlation boundaries for banking APIs.
 * High-cardinality identifiers (trace_id, user_id) are attached only to SLF4J MDC
 * for log correlation, while Prometheus/Micrometer metric tags are restricted to
 * bounded low-cardinality dimensions (service, endpoint, status_class, region).
 */
public final class StructuredMetricFilter {

    public static final Set<String> ALLOWED_METRIC_TAGS = Set.of(
        "service",
        "endpoint",
        "status_class",
        "region"
    );

    public static final Set<String> MDC_ONLY_KEYS = Set.of(
        "trace_id",
        "user_id",
        "account_number",
        "request_id"
    );

    private final String serviceName;
    private final String region;

    public StructuredMetricFilter(String serviceName, String region) {
        this.serviceName = serviceName;
        this.region = region;
    }

    public String normalizeEndpoint(String rawPath) {
        if (rawPath == null || rawPath.isBlank()) {
            return "/unknown";
        }
        return rawPath.replaceAll("/[0-9a-fA-F\\-]{8,}", "/{id}")
                      .replaceAll("/\\d+", "/{id}");
    }

    public String statusClass(int httpStatus) {
        if (httpStatus >= 500) {
            return "5xx";
        }
        if (httpStatus >= 400) {
            return "4xx";
        }
        if (httpStatus >= 300) {
            return "3xx";
        }
        return "2xx";
    }

    public String resolveTraceId(String incomingHeader) {
        if (incomingHeader != null && !incomingHeader.isBlank()) {
            return incomingHeader.trim();
        }
        return UUID.randomUUID().toString();
    }

    public void validateMetricTagKey(String tagKey) throws IOException {
        if (MDC_ONLY_KEYS.contains(tagKey) || !ALLOWED_METRIC_TAGS.contains(tagKey)) {
            throw new IOException(
                "Forbidden high-cardinality metric tag: " + tagKey
                + " (route to SLF4J MDC instead)"
            );
        }
    }

    public String getServiceName() {
        return serviceName;
    }

    public String getRegion() {
        return region;
    }
}
